from django.db import migrations


def create_highlights_folders(apps, schema_editor):
    """Back-fills the Highlights folder for galleries created before it existed,
    so every wedding has the landing tab the public page expects."""
    Wedding = apps.get_model("weddings", "Wedding")
    Folder = apps.get_model("weddings", "Folder")

    for wedding in Wedding.objects.all():
        if Folder.objects.filter(wedding=wedding, kind="highlights").exists():
            continue
        Folder.objects.create(
            wedding=wedding, title="Highlights", kind="highlights", order=0
        )


def remove_empty_highlights_folders(apps, schema_editor):
    Folder = apps.get_model("weddings", "Folder")
    Folder.objects.filter(kind="highlights", folder_photos__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("weddings", "0008_alter_folder_options_folder_kind_wedding_landing_tab"),
    ]

    operations = [
        migrations.RunPython(create_highlights_folders, remove_empty_highlights_folders),
    ]
