import uuid
import zipfile
from io import BytesIO

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.exceptions import APIException
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.serializers import billing_payload

from .clustering import refresh_people_visibility
from .models import (
    Face,
    Folder,
    FolderPhoto,
    Person,
    PersonPhoto,
    Photo,
    Review,
    Wedding,
    ZipImportJob,
)
from .permissions import (
    get_folder_or_404,
    get_person_or_404,
    get_photo_or_404,
    get_wedding_or_404,
    visible_weddings,
)
from .serializers import (
    FolderSerializer,
    PersonSerializer,
    PhotoSerializer,
    ReviewSerializer,
    WeddingSerializer,
    ZipImportJobSerializer,
)
from .tasks import import_zip_job, process_photo
from .utils import is_zip_upload

MAX_ZIP_DOWNLOAD_PHOTOS = 150


class GoneError(APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "Această galerie a expirat și nu mai este disponibilă."
    default_code = "gone"


def _public_folders_qs(wedding):
    """Folders a guest should see as tabs.

    Empty ones are dropped: every gallery is created with a Highlights folder,
    and until the photographer curates it there's nothing behind that tab —
    showing it would just be a dead end.
    """
    return (
        wedding.folders.annotate(photo_total=Count("folder_photos", distinct=True))
        .filter(photo_total__gt=0)
        .order_by("kind", "order", "id")
    )


def _annotated_weddings():
    return Wedding.objects.annotate(
        photos_count=Count("photos", distinct=True),
        people_count=Count("people", distinct=True),
        # Restated because annotating clears Meta.ordering (see _people_qs).
    ).order_by("-created_at")


def _people_qs(wedding, public_only=False):
    """People with their photo counts annotated (avoids an N+1 per person).

    `public_only` drops the ones the pipeline auto-hid as low quality and the
    ones the photographer hid by hand — see weddings/clustering.py.
    """
    qs = wedding.people.all()
    if public_only:
        qs = qs.filter(Person.public_filter())
    return (
        qs.select_related("representative_face")
        .annotate(photo_total=Count("person_photos", distinct=True))
        # `annotate()` with an aggregate clears Meta.ordering, so the
        # photographer's drag-and-drop order has to be restated here — without
        # this the list silently falls back to insertion order and reordering
        # looks like it never saved.
        .order_by("order", "id")
    )


def _split_uploads(files):
    """Separates a mixed upload batch into plain image files (created as
    Photo rows immediately) and .zip archives (handed off to a background
    Celery task — see import_zip_job — so a request with a huge archive
    doesn't block on extracting it)."""
    files = files[: settings.MAX_UPLOAD_FILES_PER_REQUEST]
    images = [f for f in files if not is_zip_upload(f)]
    zips = [f for f in files if is_zip_upload(f)]
    return images, zips


def _create_photos_from_images(wedding, image_files):
    created = [Photo.objects.create(wedding=wedding, image=f) for f in image_files]
    if created and not wedding.cover_photo_id:
        wedding.cover_photo = created[0]
        wedding.save(update_fields=["cover_photo"])
    for photo in created:
        process_photo.delay(photo.id)
    return created


def _queue_zip_imports(wedding, zip_files):
    jobs = []
    for f in zip_files:
        job = ZipImportJob.objects.create(wedding=wedding, zip_file=f, original_filename=f.name or "")
        import_zip_job.delay(job.id)
        jobs.append(job)
    return jobs


def _handle_uploads(wedding, files, request):
    """Shared upload handling for both the wedding-create form and the
    photos endpoint — returns the JSON-able payload describing what got
    created/queued."""
    images, zips = _split_uploads(files)
    photos = _create_photos_from_images(wedding, images)
    jobs = _queue_zip_imports(wedding, zips)
    return {
        "photos": PhotoSerializer(photos, many=True, context={"request": request}).data,
        "zip_jobs": ZipImportJobSerializer(jobs, many=True, context={"request": request}).data,
    }


def _zip_response(photos, filename):
    photos = [p for p in photos if p.image][:MAX_ZIP_DOWNLOAD_PHOTOS]
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as zf:
        used_names = set()
        for i, photo in enumerate(photos, start=1):
            ext = photo.image.name.rsplit(".", 1)[-1] if "." in photo.image.name else "jpg"
            name = f"poza-{i:03d}.{ext}"
            while name in used_names:
                name = f"poza-{i:03d}-{uuid.uuid4().hex[:4]}.{ext}"
            used_names.add(name)
            with photo.image.open("rb") as fh:
                zf.writestr(name, fh.read())

    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _ordered_folder_photos_qs(folder, only_done=True):
    qs = FolderPhoto.objects.filter(folder=folder)
    if only_done:
        qs = qs.filter(photo__processing_status=Photo.STATUS_DONE)
    return qs.select_related("photo").order_by("order", "created_at", "id")


# --- Admin: weddings ---------------------------------------------------

class WeddingListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        weddings = visible_weddings(request.user, _annotated_weddings())
        return Response(WeddingSerializer(weddings, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = WeddingSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        # Creating a gallery is the one paid action. A subscription covers any
        # number of them; otherwise one credit is spent here. Both the check
        # and the spend sit inside the same transaction as the insert, so a
        # gallery that fails to save doesn't cost the photographer anything.
        with transaction.atomic():
            paid = request.user.consume_wedding_credit()
            if paid:
                # Whoever creates the gallery owns it, which is what makes it
                # visible to them and invisible to the other photographers.
                wedding = serializer.save(owner=request.user)

        if not paid:
            return Response(
                {
                    "detail": (
                        "Nu mai ai nicio nuntă disponibilă. Alege un abonament sau "
                        "plătește nunta ca să continui."
                    ),
                    "code": "payment_required",
                    "billing": billing_payload(request.user),
                },
                status=status.HTTP_402_PAYMENT_REQUIRED,
            )

        _handle_uploads(wedding, request.FILES.getlist("images"), request)

        wedding = _annotated_weddings().get(id=wedding.id)
        return Response(
            WeddingSerializer(wedding, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class WeddingDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id, _annotated_weddings())
        return Response(WeddingSerializer(wedding, context={"request": request}).data)

    def patch(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        serializer = WeddingSerializer(wedding, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        wedding = get_wedding_or_404(request.user, wedding_id, _annotated_weddings())
        return Response(WeddingSerializer(wedding, context={"request": request}).data)

    def delete(self, request, wedding_id):
        # Deleting takes the photos, faces and people with it and can't be
        # undone, so it stays with the studio owner rather than every
        # photographer who happens to hold the gallery.
        if not getattr(request.user, "is_superadmin", False):
            return Response(
                {"detail": "Doar administratorul poate șterge o galerie."},
                status=status.HTTP_403_FORBIDDEN,
            )
        wedding = get_wedding_or_404(request.user, wedding_id)
        wedding.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Admin: photos -------------------------------------------------------

class WeddingPhotosView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        photos = wedding.photos.prefetch_related("folders").order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)

    def post(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        files = request.FILES.getlist("images")
        if not files:
            return Response({"detail": "Nicio poză primită."}, status=status.HTTP_400_BAD_REQUEST)
        payload = _handle_uploads(wedding, files, request)
        return Response(payload, status=status.HTTP_201_CREATED)


class WeddingPhotoStatusView(APIView):
    """Lightweight aggregate counts — used for the admin's polling loop
    instead of re-fetching the full (potentially huge) photo list on every
    tick."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        counts = wedding.photos.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(processing_status=Photo.STATUS_PENDING)),
            done=Count("id", filter=Q(processing_status=Photo.STATUS_DONE)),
            failed=Count("id", filter=Q(processing_status=Photo.STATUS_FAILED)),
        )
        return Response(counts)


class WeddingZipImportsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        jobs = wedding.zip_imports.all()[:20]
        return Response(ZipImportJobSerializer(jobs, many=True, context={"request": request}).data)


# --- Admin: people ---------------------------------------------------

class WeddingPeopleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        # Admin sees everything, including auto-hidden people, so the
        # photographer can review and restore what the quality pass rejected.
        return Response(
            PersonSerializer(_people_qs(wedding), many=True, context={"request": request}).data
        )


class PeopleReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        order = request.data.get("order")
        if not isinstance(order, list) or not order:
            return Response({"detail": "Câmpul 'order' trebuie să fie o listă de id-uri."}, status=400)

        existing_ids = set(wedding.people.values_list("id", flat=True))
        if set(order) != existing_ids:
            return Response(
                {"detail": "Lista trebuie să conțină exact toate persoanele nunții."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, person_id in enumerate(order):
                Person.objects.filter(id=person_id, wedding=wedding).update(order=index)

        return Response(
            PersonSerializer(_people_qs(wedding), many=True, context={"request": request}).data
        )


class PersonManualCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        image = request.FILES.get("image")
        if not image:
            return Response({"detail": "Imagine lipsă."}, status=status.HTTP_400_BAD_REQUEST)
        next_order = wedding.people.count()
        person = Person.objects.create(
            wedding=wedding, is_manual=True, representative_image=image, order=next_order
        )
        return Response(
            PersonSerializer(person, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class PersonDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, person_id):
        person = get_person_or_404(
            request.user,
            person_id,
            Person.objects.select_related("representative_face").annotate(
                photo_total=Count("person_photos", distinct=True)
            ),
        )
        return Response(PersonSerializer(person, context={"request": request}).data)

    def patch(self, request, person_id):
        person = get_person_or_404(request.user, person_id)

        # `cover_photo` / `representative_locked` are handled here rather than by
        # the serializer: picking a cover means resolving the photo to this
        # person's face inside it, and clearing the lock has to hand the choice
        # back to the quality pass.
        cover_photo_id = request.data.get("cover_photo")
        lock_flag = request.data.get("representative_locked")
        fields = {
            key: value
            for key, value in request.data.items()
            if key not in ("cover_photo", "representative_locked")
        }

        serializer = PersonSerializer(
            person, data=fields, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        if cover_photo_id is not None:
            face = Face.objects.filter(person=person, photo_id=cover_photo_id).order_by(
                "-quality_score", "id"
            ).first()
            if face is None:
                return Response(
                    {"detail": "Poza nu conține o față detectată pentru această persoană."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            person.representative_face = face
            person.representative_locked = True
            person.save(update_fields=["representative_face", "representative_locked"])
        elif lock_flag is False or lock_flag == "false":
            person.representative_locked = False
            person.save(update_fields=["representative_locked"])
            refresh_people_visibility(person.wedding_id, person_ids=[person.id])

        person = Person.objects.select_related("representative_face").annotate(
            photo_total=Count("person_photos", distinct=True)
        ).get(id=person_id)
        return Response(PersonSerializer(person, context={"request": request}).data)

    def delete(self, request, person_id):
        person = get_person_or_404(request.user, person_id)
        person.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PersonPhotosView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, person_id):
        person = get_person_or_404(request.user, person_id)
        photos = Photo.objects.filter(person_photos__person=person).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)

    def patch(self, request, person_id):
        person = get_person_or_404(request.user, person_id)
        add_ids = request.data.get("add") or []
        remove_ids = request.data.get("remove") or []

        if add_ids:
            for photo in Photo.objects.filter(id__in=add_ids, wedding_id=person.wedding_id):
                PersonPhoto.objects.get_or_create(
                    person=person, photo=photo, defaults={"added_manually": True}
                )

        if remove_ids:
            PersonPhoto.objects.filter(person=person, photo_id__in=remove_ids).delete()

        photos = Photo.objects.filter(person_photos__person=person).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


# --- Admin: folders ---------------------------------------------------

class WeddingFoldersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        return Response(
            FolderSerializer(wedding.folders.all(), many=True, context={"request": request}).data
        )

    def post(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        title = (request.data.get("title") or "").strip()
        if not title:
            return Response({"detail": "Titlul folderului este obligatoriu."}, status=400)
        next_order = wedding.folders.count()
        folder = Folder.objects.create(wedding=wedding, title=title, order=next_order)
        return Response(
            FolderSerializer(folder, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class FolderDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, folder_id):
        folder = get_folder_or_404(request.user, folder_id)
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def patch(self, request, folder_id):
        folder = get_folder_or_404(request.user, folder_id)
        serializer = FolderSerializer(folder, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def delete(self, request, folder_id):
        folder = get_folder_or_404(request.user, folder_id)
        if folder.is_highlights:
            # The gallery's landing tab is part of every wedding's structure.
            # Emptying it hides it from guests, which is the intended way to
            # "remove" it.
            return Response(
                {"detail": "Folderul Highlights nu poate fi șters. Scoate pozele din el dacă nu vrei să apară."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        folder.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FoldersReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        order = request.data.get("order")
        if not isinstance(order, list) or not order:
            return Response({"detail": "Câmpul 'order' trebuie să fie o listă de id-uri."}, status=400)

        existing_ids = set(wedding.folders.values_list("id", flat=True))
        if set(order) != existing_ids:
            return Response(
                {"detail": "Lista trebuie să conțină exact toate folderele nunții."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, folder_id in enumerate(order):
                Folder.objects.filter(id=folder_id, wedding=wedding).update(order=index)

        return Response(
            FolderSerializer(wedding.folders.all(), many=True, context={"request": request}).data
        )


class FolderPhotosView(APIView):
    """Admin-facing listing of a single folder's photos, in their custom
    order — powers the folder detail page (drag & drop reordering)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, folder_id):
        folder = get_folder_or_404(request.user, folder_id)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder, only_done=False)]
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class FolderPhotosReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, folder_id):
        folder = get_folder_or_404(request.user, folder_id)
        order = request.data.get("order")
        if not isinstance(order, list) or not order:
            return Response({"detail": "Câmpul 'order' trebuie să fie o listă de id-uri."}, status=400)

        existing_ids = set(FolderPhoto.objects.filter(folder=folder).values_list("photo_id", flat=True))
        if set(order) != existing_ids:
            return Response(
                {"detail": "Lista trebuie să conțină exact toate pozele din folder."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, photo_id in enumerate(order):
                FolderPhoto.objects.filter(folder=folder, photo_id=photo_id).update(order=index)

        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder, only_done=False)]
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class FolderPhotoToggleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, folder_id, photo_id):
        folder = get_folder_or_404(request.user, folder_id)
        photo = get_photo_or_404(request.user, photo_id, wedding_id=folder.wedding_id)
        if not FolderPhoto.objects.filter(folder=folder, photo=photo).exists():
            next_order = FolderPhoto.objects.filter(folder=folder).count()
            FolderPhoto.objects.create(folder=folder, photo=photo, order=next_order)
        if not folder.cover_photo_id:
            folder.cover_photo = photo
            folder.save(update_fields=["cover_photo"])
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def delete(self, request, folder_id, photo_id):
        folder = get_folder_or_404(request.user, folder_id)
        FolderPhoto.objects.filter(folder=folder, photo_id=photo_id).delete()
        if folder.cover_photo_id == int(photo_id):
            next_fp = _ordered_folder_photos_qs(folder, only_done=False).first()
            folder.cover_photo = next_fp.photo if next_fp else None
            folder.save(update_fields=["cover_photo"])
        return Response(FolderSerializer(folder, context={"request": request}).data)


def get_public_wedding_or_404(slug):
    """A gallery as a guest may see it.

    Expiry is enforced here rather than in each view so no public endpoint can
    accidentally keep serving photos past the date the couple was promised —
    410 Gone rather than 404, because the gallery did exist and saying so is
    what lets the page explain what happened.
    """
    wedding = get_object_or_404(Wedding, slug=slug)
    if wedding.is_expired:
        raise GoneError()
    return wedding


# --- Public ---------------------------------------------------------------

class PublicWeddingDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        wedding = get_public_wedding_or_404(slug)
        wedding_annotated = _annotated_weddings().get(id=wedding.id)
        return Response({
            "wedding": WeddingSerializer(wedding_annotated, context={"request": request}).data,
            "folders": FolderSerializer(
                _public_folders_qs(wedding), many=True, context={"request": request}
            ).data,
            "people": PersonSerializer(
                _people_qs(wedding, public_only=True), many=True, context={"request": request}
            ).data,
        })


class PublicWeddingPhotosView(APIView):
    """The "Toate pozele" tab — every processed photo in the gallery. It isn't
    a Folder row, so it needs its own endpoint."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        wedding = get_public_wedding_or_404(slug)
        photos = wedding.photos.filter(processing_status=Photo.STATUS_DONE).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class PublicWeddingPhotosZipView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        wedding = get_public_wedding_or_404(slug)
        photos = wedding.photos.filter(processing_status=Photo.STATUS_DONE).order_by("id")
        return _zip_response(photos, f"{wedding.slug}.zip")


class PublicPersonPhotosView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, person_id):
        wedding = get_public_wedding_or_404(slug)
        person = get_object_or_404(
            Person.objects.filter(Person.public_filter()), id=person_id, wedding=wedding
        )
        photos = Photo.objects.filter(
            person_photos__person=person, processing_status=Photo.STATUS_DONE
        ).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class PublicPersonPhotosZipView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, person_id):
        wedding = get_public_wedding_or_404(slug)
        person = get_object_or_404(
            Person.objects.filter(Person.public_filter()), id=person_id, wedding=wedding
        )
        photos = Photo.objects.filter(
            person_photos__person=person, processing_status=Photo.STATUS_DONE
        ).order_by("id")
        return _zip_response(photos, f"{wedding.slug}-persoana-{person.id}.zip")


class PublicFolderPhotosView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, folder_id):
        wedding = get_public_wedding_or_404(slug)
        folder = get_object_or_404(Folder, id=folder_id, wedding=wedding)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder)]
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class PublicFolderPhotosZipView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, folder_id):
        wedding = get_public_wedding_or_404(slug)
        folder = get_object_or_404(Folder, id=folder_id, wedding=wedding)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder)]
        return _zip_response(photos, f"{wedding.slug}-{folder.title}.zip")


class PublicReviewCreateView(APIView):
    """Guests leaving a note for the photographer.

    Write-only on purpose: there's no GET here, so reviews never surface on the
    public page. Rate-limited per gallery so the open endpoint can't be used to
    flood the photographer's inbox.
    """

    permission_classes = [permissions.AllowAny]
    throttle_scope = "reviews"

    def post(self, request, slug):
        wedding = get_public_wedding_or_404(slug)
        serializer = ReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(wedding=wedding)
        return Response(
            {"detail": "Mulțumim! Recenzia a ajuns la fotograf."},
            status=status.HTTP_201_CREATED,
        )


class WeddingReviewsView(APIView):
    """The photographer reading what guests wrote."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_wedding_or_404(request.user, wedding_id)
        return Response(ReviewSerializer(wedding.reviews.all(), many=True).data)


class ReviewDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, review_id):
        allowed = visible_weddings(request.user).values("id")
        review = Review.objects.filter(id=review_id, wedding__in=allowed).first()
        if review is None:
            raise Http404
        review.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
