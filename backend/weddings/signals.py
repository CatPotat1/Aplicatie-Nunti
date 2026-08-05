from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Face, Person, Photo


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
