import uuid

from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.utils.crypto import get_random_string
from django.utils.text import slugify

EMBEDDING_SIZE = 512


class Wedding(models.Model):
    slug = models.SlugField(unique=True, max_length=90, blank=True)
    title = models.CharField(max_length=200)
    photographer_name = models.CharField(max_length=200)
    photographer_url = models.URLField(blank=True)
    wedding_date = models.DateField(null=True, blank=True)
    cover_photo = models.ForeignKey(
        "Photo", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:70] or "nunta"
            slug = base
            while Wedding.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{get_random_string(5).lower()}"
            self.slug = slug
        super().save(*args, **kwargs)


def photo_original_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "jpg"
    return f"weddings/{instance.wedding_id}/originals/{uuid.uuid4().hex}.{ext}"


def photo_thumbnail_path(instance, filename):
    return f"weddings/{instance.wedding_id}/thumbnails/{uuid.uuid4().hex}.jpg"


class Photo(models.Model):
    STATUS_PENDING = "pending"
    STATUS_DONE = "done"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_DONE, "Done"),
        (STATUS_FAILED, "Failed"),
    ]

    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=photo_original_path)
    thumbnail = models.ImageField(upload_to=photo_thumbnail_path, null=True, blank=True)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    processing_status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    processing_error = models.TextField(blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Photo {self.id} ({self.wedding_id})"


def face_crop_path(instance, filename):
    return f"weddings/{instance.wedding_id}/faces/{uuid.uuid4().hex}.jpg"


class Face(models.Model):
    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="faces")
    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="faces")
    person = models.ForeignKey(
        "Person", null=True, blank=True, on_delete=models.SET_NULL, related_name="faces"
    )
    bbox = models.JSONField()  # {x1, y1, x2, y2} in original-image pixel coordinates
    embedding = ArrayField(models.FloatField(), size=EMBEDDING_SIZE)
    crop_image = models.ImageField(upload_to=face_crop_path)
    detection_score = models.FloatField(default=0.0)
    blur_score = models.FloatField(default=0.0)  # Laplacian variance of the crop — low = blurry
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["wedding", "person"])]

    def __str__(self):
        return f"Face {self.id} (photo {self.photo_id})"


class Person(models.Model):
    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="people")
    representative_face = models.ForeignKey(
        Face, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Used for manually-added people that have no detected Face (admin-uploaded crop).
    representative_image = models.ImageField(upload_to=face_crop_path, null=True, blank=True)
    centroid_embedding = ArrayField(models.FloatField(), size=EMBEDDING_SIZE, null=True, blank=True)
    face_count = models.PositiveIntegerField(default=0)
    order = models.PositiveIntegerField(default=0)
    is_manual = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    photos = models.ManyToManyField(Photo, through="PersonPhoto", related_name="people")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"Person {self.id} ({self.wedding_id})"

    def cover_image_field(self):
        """Returns the ImageField to render for this person's round crop."""
        if self.representative_face_id:
            return self.representative_face.crop_image
        return self.representative_image


class PersonPhoto(models.Model):
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="person_photos")
    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="person_photos")
    added_manually = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("person", "photo")


class Folder(models.Model):
    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="folders")
    title = models.CharField(max_length=120)
    order = models.PositiveIntegerField(default=0)
    cover_photo = models.ForeignKey(
        Photo, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    photos = models.ManyToManyField(Photo, through="FolderPhoto", related_name="folders")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.title} ({self.wedding_id})"


class FolderPhoto(models.Model):
    folder = models.ForeignKey(Folder, on_delete=models.CASCADE, related_name="folder_photos")
    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="folder_photos")
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("folder", "photo")
        ordering = ["order", "created_at", "id"]


def zip_import_path(instance, filename):
    return f"weddings/{instance.wedding_id}/zip_imports/{uuid.uuid4().hex}.zip"


class ZipImportJob(models.Model):
    """Tracks a .zip upload being extracted asynchronously into Photo rows —
    lets the admin UI show real progress for archives with hundreds/thousands
    of images without blocking the upload request on the extraction itself."""

    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_DONE = "done"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_DONE, "Done"),
        (STATUS_FAILED, "Failed"),
    ]

    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="zip_imports")
    zip_file = models.FileField(upload_to=zip_import_path)
    original_filename = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default=STATUS_PENDING)
    total_images = models.PositiveIntegerField(null=True, blank=True)
    processed_images = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"ZipImportJob {self.id} ({self.status})"
