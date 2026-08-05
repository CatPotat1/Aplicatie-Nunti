from django.core.management.base import BaseCommand

from weddings.face_engine import get_face_app


class Command(BaseCommand):
    help = (
        "Pre-downloads and loads the InsightFace model pack once at startup, so "
        "concurrent Celery workers never race to download it on the first photo."
    )

    def handle(self, *args, **options):
        self.stdout.write("Warming up InsightFace model...")
        get_face_app()
        self.stdout.write(self.style.SUCCESS("InsightFace model ready."))
