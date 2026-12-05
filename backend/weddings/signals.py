from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Face, Folder, Person, Photo, Wedding


def _delete_file_field(field_file):
    if field_file and field_file.name:
        try:
            field_file.storage.delete(field_file.name)
        except Exception:
            pass


@receiver(post_delete, sender=Photo)
def delete_photo_files(sender, instance, **kwargs):
    _delete_file_field(instance.image)
    _delete_file_field(instance.thumbnail)


@receiver(post_delete, sender=Face)
def delete_face_files(sender, instance, **kwargs):
    _delete_file_field(instance.crop_image)


@receiver(post_delete, sender=Person)
def delete_person_files(sender, instance, **kwargs):
    _delete_file_field(instance.representative_image)


@receiver(post_save, sender=Wedding)
def create_highlights_folder(sender, instance, created, **kwargs):
    """Every gallery gets its Highlights folder up front, so the photographer
    always has somewhere to drop the shots guests should see first and the
    public page has a landing tab from day one."""
    if not created:
        return
    Folder.objects.get_or_create(
        wedding=instance,
        kind=Folder.KIND_HIGHLIGHTS,
        defaults={"title": "Highlights", "order": 0},
    )
