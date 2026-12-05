from django.core.management.base import BaseCommand, CommandError

from weddings.models import Face, Photo, Wedding
from weddings.tasks import process_photo


class Command(BaseCommand):
    help = (
        "Re-runs face detection from the original photos for a wedding, discarding "
        "existing detections. Use after a change to the detection pipeline itself — "
        "unlike recluster_wedding, which only re-groups the faces already stored, this "
        "recovers signals that were never recorded (e.g. keypoint-based frontality). "
        "Manually added people are kept."
    )

    def add_arguments(self, parser):
        parser.add_argument("wedding_id", type=int)
        parser.add_argument(
            "--yes", action="store_true", help="Skip the confirmation prompt."
        )

    def handle(self, *args, **options):
        wedding_id = options["wedding_id"]
        try:
            wedding = Wedding.objects.get(id=wedding_id)
        except Wedding.DoesNotExist:
            raise CommandError(f"Nu există nuntă cu id={wedding_id}")

        faces = Face.objects.filter(wedding=wedding).count()
        photos = Photo.objects.filter(wedding=wedding).count()

        if not options["yes"]:
            answer = input(
                f"Se șterg {faces} fețe și persoanele auto-detectate din „{wedding.title}”, "
                f"apoi se re-procesează {photos} poze. Continui? [y/N] "
            )
            if answer.strip().lower() not in ("y", "yes", "d", "da"):
                self.stdout.write("Anulat.")
                return

        wedding.people.filter(is_manual=False).delete()
        Face.objects.filter(wedding=wedding).delete()
        Photo.objects.filter(wedding=wedding).update(processing_status=Photo.STATUS_PENDING)

        for photo_id in Photo.objects.filter(wedding=wedding).values_list("id", flat=True):
            process_photo.delay(photo_id)

        self.stdout.write(self.style.SUCCESS(
            f"Am pus în coadă {photos} poze pentru re-procesare. "
            f"Urmărește progresul în panoul admin sau cu `docker compose logs -f worker`."
        ))
