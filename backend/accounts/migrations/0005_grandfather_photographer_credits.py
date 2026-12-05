from django.db import migrations

# Accounts that already existed were created before galleries had to be paid
# for. Zeroing them out would lock working photographers out of their own
# workflow overnight, so they start with a few galleries in hand and the
# administrator tops them up from there.
GRANDFATHERED_CREDITS = 3


def grant_starting_credits(apps, schema_editor):
    AdminUser = apps.get_model("accounts", "AdminUser")
    AdminUser.objects.filter(role="photographer").update(
        wedding_credits=GRANDFATHERED_CREDITS
    )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0004_adminuser_wedding_credits_and_subscription"),
    ]

    operations = [
        migrations.RunPython(grant_starting_credits, noop),
    ]
