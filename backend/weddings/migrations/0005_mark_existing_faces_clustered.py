from django.db import migrations


def mark_assigned_faces_clustered(apps, schema_editor):
    """Faces that already belong to a person have obviously been through the
    clusterer, so backfill the flag introduced in 0004.

    Without this they'd all look like pending work on the first run after
    upgrading, and re-clustering them would double-count face_count on people
    they're already part of.
    """
    Face = apps.get_model("weddings", "Face")
    Face.objects.filter(person__isnull=False).update(clustered=True)


class Migration(migrations.Migration):
    dependencies = [
        ("weddings", "0004_face_clustered_face_weddings_fa_wedding_adaa74_idx"),
    ]

    operations = [
        migrations.RunPython(mark_assigned_faces_clustered, migrations.RunPython.noop),
    ]
