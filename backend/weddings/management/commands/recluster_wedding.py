import cv2
import numpy as np
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from weddings.clustering import assign_face_to_person
from weddings.models import Face, PersonPhoto, Wedding


def _backfill_blur_score(face):
    """Faces detected before blur_score existed default to 0.0, which would
    fail the new-person quality bar for every single one of them. Recompute
    it from the already-stored crop image (cheap, no re-detection needed)."""
    with face.crop_image.open("rb") as fh:
        data = np.frombuffer(fh.read(), dtype=np.uint8)
    crop_bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if crop_bgr is None:
        return
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    face.blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    face.save(update_fields=["blur_score"])


class Command(BaseCommand):
    help = (
        "Wipes and re-derives all auto-detected Person tiles for a wedding from "
        "its existing Face detections, honoring the current FACE_* quality "
        "thresholds. Useful after tuning those settings on a wedding that was "
        "already uploaded/processed. Manually-added people are left untouched."
    )

    def add_arguments(self, parser):
        parser.add_argument("wedding_id", type=int)

    def handle(self, *args, **options):
        wedding_id = options["wedding_id"]
        try:
            wedding = Wedding.objects.get(id=wedding_id)
        except Wedding.DoesNotExist:
            raise CommandError(f"Nu există nuntă cu id={wedding_id}")

        backfilled = 0
        for face in Face.objects.filter(wedding=wedding, blur_score=0.0):
            _backfill_blur_score(face)
            backfilled += 1
        if backfilled:
            self.stdout.write(f"Recalculat blur_score pentru {backfilled} fețe mai vechi.")

        with transaction.atomic():
            manual_count = wedding.people.filter(is_manual=True).count()
            # Cascades PersonPhoto and sets Face.person back to null (SET_NULL).
            wedding.people.filter(is_manual=False).delete()

            faces = list(Face.objects.filter(wedding=wedding, person__isnull=True).order_by("id"))
            for face in faces:
                person = assign_face_to_person(face, wedding_id)
                if person is not None:
                    PersonPhoto.objects.get_or_create(person=person, photo_id=face.photo_id)

        people_count = wedding.people.count()
        self.stdout.write(self.style.SUCCESS(
            f"Recluster terminat pentru „{wedding.title}”: {people_count} persoane "
            f"({manual_count} manuale păstrate, restul re-derivate din {len(faces)} fețe detectate)."
        ))
