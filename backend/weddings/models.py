import uuid

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.utils.crypto import get_random_string
from django.utils.text import slugify

EMBEDDING_SIZE = 512


class Wedding(models.Model):
    slug = models.SlugField(unique=True, max_length=90, blank=True)
    title = models.CharField(max_length=200)
    # The account that owns this gallery. Photographers only ever see and edit
    # their own; the owner sees every gallery, including the ones left without
    # an owner (galleries created before accounts had roles).
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="weddings",
    )
    photographer_name = models.CharField(max_length=200)
    photographer_url = models.URLField(blank=True)
    wedding_date = models.DateField(null=True, blank=True)
    cover_photo = models.ForeignKey(
        "Photo", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Which tab a guest lands on. "highlights" shows the curated set; "all"
    # skips it and opens the full gallery, for photographers who'd rather not
    # curate. Falls back to "all" on its own when Highlights is still empty.
    LANDING_HIGHLIGHTS = "highlights"
    LANDING_ALL = "all"
    LANDING_CHOICES = [
        (LANDING_HIGHLIGHTS, "Highlights"),
        (LANDING_ALL, "Toate pozele"),
    ]
    landing_tab = models.CharField(
        max_length=10, choices=LANDING_CHOICES, default=LANDING_HIGHLIGHTS
    )
    # Galleries are usually promised to the couple for a fixed period. Shown to
    # guests as "Disponibilă până la …" so they know to download in time; past
    # it the public endpoints stop serving the gallery.
    expires_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_expired(self):
        from django.utils import timezone

        return self.expires_at is not None and timezone.localdate() > self.expires_at

    # Galleries are delivered with a year of access unless the owner says
    # otherwise, so nothing is left online — and consuming storage — forever
    # just because nobody remembered to set a date.
    DEFAULT_LIFETIME_DAYS = 365

    def save(self, *args, **kwargs):
        if self._state.adding and self.expires_at is None:
            from datetime import timedelta

            from django.utils import timezone

            self.expires_at = timezone.localdate() + timedelta(days=self.DEFAULT_LIFETIME_DAYS)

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
    blur_score = models.FloatField(default=0.0)  # legacy: raw Laplacian variance of the 320px crop

    # Quality signals — see weddings/face_engine.py for how each is measured.
    sharpness = models.FloatField(default=0.0)  # contrast-normalised, on native-resolution pixels
    frontality = models.FloatField(default=1.0)  # 1 = facing camera, 0 = full profile
    truncation = models.FloatField(default=0.0)  # fraction of the face box outside the frame
    relative_size = models.FloatField(default=0.0)  # face scale / image scale
    quality_score = models.FloatField(default=0.0)  # composite 0..1, used for ranking
    # Set once the clusterer has considered this face, whether or not it ended
    # up attached to someone. Without it, faces that legitimately match nobody
    # and are too weak to start a person would look like pending work forever.
    clustered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(fields=["wedding", "person"]),
            models.Index(fields=["person", "-quality_score"]),
            models.Index(fields=["wedding", "clustered"]),
        ]

    def __str__(self):
        return f"Face {self.id} (photo {self.photo_id})"


class Person(models.Model):
    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="people")
    name = models.CharField(max_length=120, blank=True)  # optional label: "Mireasa", "Nașii", "Ana"
    representative_face = models.ForeignKey(
        Face, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Set when the photographer picks the crop by hand. The quality pass then
    # leaves `representative_face` alone — it still recomputes everything else —
    # so a deliberate choice survives every re-clustering.
    representative_locked = models.BooleanField(default=False)
    # Used for manually-added people that have no detected Face (admin-uploaded crop).
    representative_image = models.ImageField(upload_to=face_crop_path, null=True, blank=True)
    centroid_embedding = ArrayField(models.FloatField(), size=EMBEDDING_SIZE, null=True, blank=True)
    face_count = models.PositiveIntegerField(default=0)
    order = models.PositiveIntegerField(default=0)
    is_manual = models.BooleanField(default=False)
    quality_score = models.FloatField(default=0.0)  # best face's composite score

    # Visibility is split in two so the photographer always has the last word:
    # `auto_hidden` is the pipeline's judgement and gets recomputed on every
    # quality pass, while `visibility` records an explicit human decision that
    # those passes must not overwrite.
    VISIBILITY_AUTO = "auto"
    VISIBILITY_SHOWN = "shown"
    VISIBILITY_HIDDEN = "hidden"
    VISIBILITY_CHOICES = [
        (VISIBILITY_AUTO, "Automat"),
        (VISIBILITY_SHOWN, "Afișată mereu"),
        (VISIBILITY_HIDDEN, "Ascunsă"),
    ]
    visibility = models.CharField(max_length=8, choices=VISIBILITY_CHOICES, default=VISIBILITY_AUTO)
    auto_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    photos = models.ManyToManyField(Photo, through="PersonPhoto", related_name="people")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.name or f"Person {self.id} ({self.wedding_id})"

    @staticmethod
    def public_filter():
        """Q object for the people a guest should see."""
        return Q(visibility=Person.VISIBILITY_SHOWN) | Q(
            visibility=Person.VISIBILITY_AUTO, auto_hidden=False
        )

    @property
    def is_public(self):
        if self.visibility == self.VISIBILITY_SHOWN:
            return True
        if self.visibility == self.VISIBILITY_HIDDEN:
            return False
        return not self.auto_hidden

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
    # Highlights is the curated set a guest lands on. It's a normal folder in
    # every respect — same ordering, cover and photo-membership machinery — so
    # it needs no parallel implementation; `kind` only marks it as the one the
    # gallery opens with and stops it being deleted like an ordinary folder.
    KIND_NORMAL = "normal"
    KIND_HIGHLIGHTS = "highlights"
    KIND_CHOICES = [(KIND_NORMAL, "Folder"), (KIND_HIGHLIGHTS, "Highlights")]

    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="folders")
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=KIND_NORMAL)
    order = models.PositiveIntegerField(default=0)
    cover_photo = models.ForeignKey(
        Photo, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    photos = models.ManyToManyField(Photo, through="FolderPhoto", related_name="folders")

    class Meta:
        # Highlights always leads, whatever order the other folders are in
        # ("highlights" sorts before "normal", so plain ascending does it).
        ordering = ["kind", "order", "id"]

    def __str__(self):
        return f"{self.title} ({self.wedding_id})"

    @property
    def is_highlights(self):
        return self.kind == self.KIND_HIGHLIGHTS


class FolderPhoto(models.Model):
    folder = models.ForeignKey(Folder, on_delete=models.CASCADE, related_name="folder_photos")
    photo = models.ForeignKey(Photo, on_delete=models.CASCADE, related_name="folder_photos")
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("folder", "photo")
        ordering = ["order", "created_at", "id"]


class Review(models.Model):
    """A note left by a guest from the public gallery.

    Stored unmoderated but never shown to other guests — this is feedback for
    the photographer, who reads it in the admin panel, so a review can't be
    used to put text in front of the couple's other guests.
    """

    wedding = models.ForeignKey(Wedding, on_delete=models.CASCADE, related_name="reviews")
    author_name = models.CharField(max_length=120)
    social_url = models.CharField(max_length=300, blank=True)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.author_name} — {self.wedding_id}"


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
