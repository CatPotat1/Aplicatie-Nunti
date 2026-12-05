import cv2
import numpy as np
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from weddings.clustering import WeddingClusterer, refresh_people_visibility
from weddings.face_engine import composite_quality, frontality_score
from weddings.models import Face, Person, Wedding


def _remeasure_from_crop(face):
    """Recomputes quality signals for a face detected before those fields existed.

    Only the stored 320px crop is available here, not the original photo, so
    sharpness is measured on it and the geometric signals are derived from the
    stored bbox. Frontality can't be recovered without the keypoints, so it
    stays neutral — the sharpness/size/truncation floors are what filter out
    the bad tiles anyway, and a fresh upload gets the full set.
    """
    try:
        with face.crop_image.open("rb") as fh:
            data = np.frombuffer(fh.read(), dtype=np.uint8)
    except (FileNotFoundError, ValueError):
        return False

    crop_bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if crop_bgr is None:
        return False

    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var()) / (float(gray.var()) + 1e-6)

    bbox = face.bbox
    box_w = bbox["x2"] - bbox["x1"]
    box_h = bbox["y2"] - bbox["y1"]
    photo = face.photo
    if photo.width and photo.height:
        relative_size = float(np.sqrt(max(box_w * box_h, 0.0)) / np.sqrt(photo.width * photo.height))
        inside_w = min(bbox["x2"], photo.width) - max(bbox["x1"], 0)
        inside_h = min(bbox["y2"], photo.height) - max(bbox["y1"], 0)
        inside = max(inside_w, 0) * max(inside_h, 0)
        truncation = float(max(0.0, 1.0 - inside / max(box_w * box_h, 1e-6)))
    else:
        relative_size, truncation = 0.0, 0.0

    face.sharpness = sharpness
    face.relative_size = relative_size
    face.truncation = truncation
    face.frontality = face.frontality or 1.0
    face.quality_score = composite_quality(
        face.detection_score, sharpness, face.frontality, truncation, relative_size
    )
    face.save(
        update_fields=["sharpness", "relative_size", "truncation", "frontality", "quality_score"]
    )
    return True


class Command(BaseCommand):
    help = (
        "Re-derives all auto-detected people for a wedding from its existing face "
        "detections, honouring the current FACE_* thresholds. Use after tuning those "
        "settings — no re-upload needed. Manually added people are left untouched."
    )

    def add_arguments(self, parser):
        parser.add_argument("wedding_id", type=int)
        parser.add_argument(
            "--skip-remeasure",
            action="store_true",
            help="Don't recompute quality signals from stored crops (faster if already done).",
        )

    def handle(self, *args, **options):
        wedding_id = options["wedding_id"]
        try:
            wedding = Wedding.objects.get(id=wedding_id)
        except Wedding.DoesNotExist:
            raise CommandError(f"Nu există nuntă cu id={wedding_id}")

        if not options["skip_remeasure"]:
            stale = Face.objects.filter(wedding=wedding, quality_score=0.0).select_related("photo")
            remeasured = sum(1 for face in stale.iterator() if _remeasure_from_crop(face))
            if remeasured:
                self.stdout.write(f"Recalculat semnalele de calitate pentru {remeasured} fețe.")

        with transaction.atomic():
            manual_count = wedding.people.filter(is_manual=True).count()
            # Cascades PersonPhoto and nulls Face.person (SET_NULL).
            wedding.people.filter(is_manual=False).delete()
            # Every face goes back through the clusterer with the current thresholds.
            Face.objects.filter(wedding=wedding, person__isnull=True).update(clustered=False)

            clusterer = WeddingClusterer(wedding_id)
            faces = Face.objects.filter(wedding=wedding, clustered=False).order_by("id")
            total = 0
            for face in faces.iterator():
                total += 1
                clusterer.assign(face)
            clusterer.flush()

            refresh_people_visibility(wedding_id)

        visible = wedding.people.filter(Person.public_filter()).count()
        hidden = wedding.people.filter(auto_hidden=True).count()
        self.stdout.write(self.style.SUCCESS(
            f"Recluster terminat pentru „{wedding.title}”: {visible} persoane vizibile, "
            f"{hidden} ascunse automat ({manual_count} manuale păstrate), din {total} fețe."
        ))
