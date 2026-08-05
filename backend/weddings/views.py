import uuid
import zipfile
from io import BytesIO

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Folder, FolderPhoto, Person, PersonPhoto, Photo, Wedding, ZipImportJob
from .serializers import (
    FolderSerializer,
    PersonSerializer,
    PhotoSerializer,
    WeddingSerializer,
    ZipImportJobSerializer,
)
from .tasks import import_zip_job, process_photo
from .utils import is_zip_upload

MAX_ZIP_DOWNLOAD_PHOTOS = 150


def _annotated_weddings():
    return Wedding.objects.annotate(
        photos_count=Count("photos", distinct=True),
        people_count=Count("people", distinct=True),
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
        weddings = _annotated_weddings()
        return Response(WeddingSerializer(weddings, many=True, context={"request": request}).data)

    def post(self, request):
        serializer = WeddingSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        wedding = serializer.save()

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
        wedding = get_object_or_404(_annotated_weddings(), id=wedding_id)
        return Response(WeddingSerializer(wedding, context={"request": request}).data)

    def patch(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
        serializer = WeddingSerializer(wedding, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        wedding = get_object_or_404(_annotated_weddings(), id=wedding_id)
        return Response(WeddingSerializer(wedding, context={"request": request}).data)

    def delete(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
        wedding.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Admin: photos -------------------------------------------------------

class WeddingPhotosView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
        photos = wedding.photos.prefetch_related("folders").order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)

    def post(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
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
        wedding = get_object_or_404(Wedding, id=wedding_id)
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
        wedding = get_object_or_404(Wedding, id=wedding_id)
        jobs = wedding.zip_imports.all()[:20]
        return Response(ZipImportJobSerializer(jobs, many=True, context={"request": request}).data)


# --- Admin: people ---------------------------------------------------

class WeddingPeopleView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
        return Response(
            PersonSerializer(wedding.people.all(), many=True, context={"request": request}).data
        )


class PeopleReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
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
            PersonSerializer(wedding.people.all(), many=True, context={"request": request}).data
        )


class PersonManualCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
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

    def delete(self, request, person_id):
        person = get_object_or_404(Person, id=person_id)
        person.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PersonPhotosView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, person_id):
        person = get_object_or_404(Person, id=person_id)
        photos = Photo.objects.filter(person_photos__person=person).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)

    def patch(self, request, person_id):
        person = get_object_or_404(Person, id=person_id)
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
        wedding = get_object_or_404(Wedding, id=wedding_id)
        return Response(
            FolderSerializer(wedding.folders.all(), many=True, context={"request": request}).data
        )

    def post(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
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
        folder = get_object_or_404(Folder, id=folder_id)
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def patch(self, request, folder_id):
        folder = get_object_or_404(Folder, id=folder_id)
        serializer = FolderSerializer(folder, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def delete(self, request, folder_id):
        folder = get_object_or_404(Folder, id=folder_id)
        folder.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class FoldersReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, wedding_id):
        wedding = get_object_or_404(Wedding, id=wedding_id)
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
        folder = get_object_or_404(Folder, id=folder_id)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder, only_done=False)]
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class FolderPhotosReorderView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, folder_id):
        folder = get_object_or_404(Folder, id=folder_id)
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
        folder = get_object_or_404(Folder, id=folder_id)
        photo = get_object_or_404(Photo, id=photo_id, wedding_id=folder.wedding_id)
        if not FolderPhoto.objects.filter(folder=folder, photo=photo).exists():
            next_order = FolderPhoto.objects.filter(folder=folder).count()
            FolderPhoto.objects.create(folder=folder, photo=photo, order=next_order)
        if not folder.cover_photo_id:
            folder.cover_photo = photo
            folder.save(update_fields=["cover_photo"])
        return Response(FolderSerializer(folder, context={"request": request}).data)

    def delete(self, request, folder_id, photo_id):
        folder = get_object_or_404(Folder, id=folder_id)
        FolderPhoto.objects.filter(folder=folder, photo_id=photo_id).delete()
        if folder.cover_photo_id == int(photo_id):
            next_fp = _ordered_folder_photos_qs(folder, only_done=False).first()
            folder.cover_photo = next_fp.photo if next_fp else None
            folder.save(update_fields=["cover_photo"])
        return Response(FolderSerializer(folder, context={"request": request}).data)


# --- Public ---------------------------------------------------------------

class PublicWeddingDetailView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        wedding = get_object_or_404(Wedding, slug=slug)
        wedding_annotated = _annotated_weddings().get(id=wedding.id)
        return Response({
            "wedding": WeddingSerializer(wedding_annotated, context={"request": request}).data,
            "folders": FolderSerializer(
                wedding.folders.all(), many=True, context={"request": request}
            ).data,
            "people": PersonSerializer(
                wedding.people.all(), many=True, context={"request": request}
            ).data,
        })


class PublicPersonPhotosView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, person_id):
        wedding = get_object_or_404(Wedding, slug=slug)
        person = get_object_or_404(Person, id=person_id, wedding=wedding)
        photos = Photo.objects.filter(
            person_photos__person=person, processing_status=Photo.STATUS_DONE
        ).order_by("id")
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class PublicPersonPhotosZipView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, person_id):
        wedding = get_object_or_404(Wedding, slug=slug)
        person = get_object_or_404(Person, id=person_id, wedding=wedding)
        photos = Photo.objects.filter(
            person_photos__person=person, processing_status=Photo.STATUS_DONE
        ).order_by("id")
        return _zip_response(photos, f"{wedding.slug}-persoana-{person.id}.zip")


class PublicFolderPhotosView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, folder_id):
        wedding = get_object_or_404(Wedding, slug=slug)
        folder = get_object_or_404(Folder, id=folder_id, wedding=wedding)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder)]
        return Response(PhotoSerializer(photos, many=True, context={"request": request}).data)


class PublicFolderPhotosZipView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug, folder_id):
        wedding = get_object_or_404(Wedding, slug=slug)
        folder = get_object_or_404(Folder, id=folder_id, wedding=wedding)
        photos = [fp.photo for fp in _ordered_folder_photos_qs(folder)]
        return _zip_response(photos, f"{wedding.slug}-{folder.title}.zip")
