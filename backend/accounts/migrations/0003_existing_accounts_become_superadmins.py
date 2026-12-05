from django.db import migrations


def promote_existing_accounts(apps, schema_editor):
    """Accounts that existed before roles were introduced had unrestricted
    access, so they become owners rather than silently losing every gallery
    they could previously see."""
    AdminUser = apps.get_model("accounts", "AdminUser")
    AdminUser.objects.all().update(role="superadmin")


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_alter_adminuser_options_adminuser_full_name_and_more"),
    ]

    operations = [
        migrations.RunPython(promote_existing_accounts, noop),
    ]
