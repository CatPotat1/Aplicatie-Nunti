from django.conf import settings
from django.core.management.base import BaseCommand

from accounts.models import AdminUser


class Command(BaseCommand):
    help = "Seeds the initial admin account from ADMIN_EMAIL / ADMIN_INITIAL_PASSWORD env vars."

    def handle(self, *args, **options):
        email = settings.ADMIN_EMAIL
        password = settings.ADMIN_INITIAL_PASSWORD

        if not email or not password:
            self.stdout.write(self.style.WARNING(
                "ADMIN_EMAIL / ADMIN_INITIAL_PASSWORD not set — skipping admin seed."
            ))
            return

        if AdminUser.objects.filter(email=email).exists():
            self.stdout.write(f"Admin '{email}' already exists — skipping.")
            return

        AdminUser.objects.create_superuser(email=email, password=password)
        self.stdout.write(self.style.SUCCESS(f"Created admin account: {email}"))
