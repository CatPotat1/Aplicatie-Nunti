import logging
from io import BytesIO

import cv2
import numpy as np
import redis
from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError, transaction
from PIL import Image, ImageOps

from .clustering import WeddingClusterer, refresh_people_visibility
from .face_engine import detect_faces, measure_face, square_crop
from .models import Face, PersonPhoto, Photo, Wedding, ZipImportJob
from .utils import Archive

logger = logging.getLogger(__name__)

THUMBNAIL_MAX_SIDE = 1600
CROP_SIZE = 320
ZIP_PROGRESS_SAVE_EVERY = 20
MAX_ARCHIVE_IMAGES = 20000
CLUSTER_BATCH_SIZE = 500

# EXIF orientation values that swap width and height.
_EXIF_ORIENTATION_TAG = 0x0112
_EXIF_SWAPPED_ORIENTATIONS = {5, 6, 7, 8}


class _LockBusy(Exception):
    """Another worker is already clustering this wedding."""


_redis_client = None


def _redis():
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.Redis.from_url(settings.CELERY_BROKER_URL)
    return _redis_client


def schedule_clustering(wedding_id, delay=5):
    """Queues one clustering pass for a wedding, at most.

    Clustering is sequential per wedding, so firing a task per processed photo
    just produces a queue full of tasks that immediately bounce off the lock —
    with a 1400-photo import that storm starved the pool that was supposed to
    be detecting faces. A short-lived Redis flag collapses them into a single
    scheduled pass, which picks up every face pending at the time it runs.
    """
    try:
        acquired = _redis().set(f"cluster-scheduled:{wedding_id}", "1", nx=True, ex=600)
    except redis.RedisError:
        acquired = True  # never lose clustering because the flag store hiccuped
    if acquired:
        cluster_pending_faces.apply_async((wedding_id,), countdown=delay)


def _clear_clustering_flag(wedding_id):
    try:
        _redis().delete(f"cluster-scheduled:{wedding_id}")
    except redis.RedisError:
        pass


def _original_dimensions(path):
    """True pixel size of the file, read from the header only.

    PIL is lazy about decoding, so opening and reading `.size` costs nothing;
    we just have to apply EXIF orientation ourselves rather than calling
    `exif_transpose`, which would decode the whole image.
    """
    with Image.open(path) as img:
        width, height = img.size
        try:
            orientation = img.getexif().get(_EXIF_ORIENTATION_TAG)
        except Exception:
            orientation = None
    if orientation in _EXIF_SWAPPED_ORIENTATIONS:
        return height, width
    return width, height


def _load_working_image(path, max_side):
    """Decodes the photo down to a working size, cheaply.

    Originals off a modern camera are ~21 MP, but detection runs at 640×640
    and the stored crops are 320px, so decoding every pixel is wasted work.
    `Image.draft()` lets libjpeg decimate in the DCT domain while decoding —
    several times faster and a fraction of the memory.

    The requested draft size has to keep the image's aspect ratio: PIL only
    applies a reduction if *both* dimensions stay at or above what was asked
    for, so passing a square target silently does nothing on a landscape
    photo (5229x3922 would need height >= 2560 to allow the 1/2 scale).
    """
    with Image.open(path) as img:
        width, height = img.size
        scale = max_side / max(width, height, 1)
        if scale < 1:
            try:
                img.draft("RGB", (max(int(width * scale), 1), max(int(height * scale), 1)))
            except Exception:
                pass  # draft is a JPEG-only optimisation; other formats decode normally

        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")

        # draft lands on a power-of-two reduction, so the result is usually a
        # little above the target. Only pay for a resample when it's far over —
        # detection rescales to 640 internally anyway, and this size only needs
        # to be good enough for the stored face crops.
        if max(img.size) > max_side * 1.2:
            img.thumbnail((max_side, max_side), Image.BILINEAR)
        return img


def _encode_jpeg_rgb(rgb_array, quality=88):
    buf = BytesIO()
    Image.fromarray(rgb_array).save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


@shared_task(bind=True, max_retries=3, default_retry_delay=15)
def process_photo(self, photo_id):
    """Detects and embeds every face in one photo.

    Deliberately does *not* assign faces to people: that step has to be
    serialised per wedding, and doing it here would make every worker queue up
    behind the same row lock. Faces are stored unassigned and picked up by
    `cluster_pending_faces`, so detection scales with worker count.
    """
    try:
        photo = Photo.objects.select_related("wedding").get(id=photo_id)
    except Photo.DoesNotExist:
        return

    try:
        original_width, original_height = _original_dimensions(photo.image.path)
        working = _load_working_image(photo.image.path, settings.FACE_WORKING_MAX_SIDE)

        photo.width, photo.height = original_width, original_height

        thumb = working.copy()
        thumb.thumbnail((THUMBNAIL_MAX_SIDE, THUMBNAIL_MAX_SIDE))
        photo.thumbnail.save(
            "thumb.jpg", ContentFile(_encode_jpeg_rgb(np.array(thumb))), save=False
        )
        photo.save(update_fields=["thumbnail", "width", "height"])

        working_array = np.array(working)
        bgr_array = cv2.cvtColor(working_array, cv2.COLOR_RGB2BGR)
        del working, working_array

        # Bounding boxes are detected in working-image space but stored in
        # original-image coordinates, so downstream pixel thresholds and any
        # future overlay on the full-size photo stay meaningful.
        scale = original_width / bgr_array.shape[1] if bgr_array.shape[1] else 1.0

        faces = detect_faces(bgr_array)
        for detected in faces:
            metrics = measure_face(detected, bgr_array)
            crop_bgr = square_crop(bgr_array, detected.bbox, target_size=CROP_SIZE)
            crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)

            face = Face(
                photo=photo,
                wedding=photo.wedding,
                bbox={
                    "x1": float(detected.bbox[0]) * scale,
                    "y1": float(detected.bbox[1]) * scale,
                    "x2": float(detected.bbox[2]) * scale,
                    "y2": float(detected.bbox[3]) * scale,
                },
                embedding=detected.normed_embedding.tolist(),
                detection_score=float(detected.det_score),
                **metrics,
            )
            face.crop_image.save("crop.jpg", ContentFile(_encode_jpeg_rgb(crop_rgb)), save=False)
            face.save()

        photo.processing_status = Photo.STATUS_DONE
        photo.processing_error = ""
        photo.save(update_fields=["processing_status", "processing_error"])

        if faces:
            schedule_clustering(photo.wedding_id)
    except Exception as exc:
        logger.exception("Failed to process photo %s (attempt %s)", photo_id, self.request.retries)
        if self.request.retries < self.max_retries:
            # Transient failures (e.g. the InsightFace model still downloading on
            # a cold start) get a few retries with backoff before giving up.
            raise self.retry(exc=exc)
        Photo.objects.filter(id=photo_id).update(
            processing_status=Photo.STATUS_FAILED, processing_error=str(exc)[:2000]
        )


@shared_task(bind=True, max_retries=60, default_retry_delay=15)
def cluster_pending_faces(self, wedding_id):
    """Assigns detected faces to people, one wedding at a time.

    Clustering is inherently sequential — each face may create a person the
    next face then matches against — so it runs under the wedding row lock,
    away from the detection tasks, which stay fully parallel.

    Work is done in bounded batches so neither the lock nor the transaction is
    held for long, then rescheduled while anything is still pending.
    """
    _clear_clustering_flag(wedding_id)

    try:
        with transaction.atomic():
            try:
                Wedding.objects.select_for_update(nowait=True).get(id=wedding_id)
            except OperationalError:
                raise _LockBusy
            except Wedding.DoesNotExist:
                return

            pending = list(
                Face.objects.filter(wedding_id=wedding_id, clustered=False)
                .order_by("id")[:CLUSTER_BATCH_SIZE]
            )
            if not pending:
                return

            clusterer = WeddingClusterer(wedding_id)
            touched = set()
            for face in pending:
                person = clusterer.assign(face)
                if person is not None:
                    touched.add(person.id)
            clusterer.flush()

            refresh_people_visibility(wedding_id, touched)
    except _LockBusy:
        # Someone else is mid-pass. They re-check for pending faces before
        # finishing, so ours will be picked up; retrying is just a safety net.
        raise self.retry()

    if Face.objects.filter(wedding_id=wedding_id, clustered=False).exists():
        schedule_clustering(wedding_id, delay=1)


@shared_task(bind=True, max_retries=1)
def import_zip_job(self, job_id):
    """Extracts an uploaded archive into Photo rows.

    Entries are streamed one at a time so memory stays flat no matter how big
    the archive is, and each photo is queued for face detection as soon as it
    lands — extraction and processing overlap instead of running back to back.
    """
    try:
        job = ZipImportJob.objects.select_related("wedding").get(id=job_id)
    except ZipImportJob.DoesNotExist:
        return

    job.status = ZipImportJob.STATUS_PROCESSING
    job.save(update_fields=["status"])

    try:
        wedding = job.wedding
        with Archive(job.zip_file.path) as archive:
            entries = archive.image_entries(limit=MAX_ARCHIVE_IMAGES)
            job.total_images = len(entries)
            job.save(update_fields=["total_images"])

            queued = []
            for index, entry in enumerate(entries, start=1):
                with entry.open() as source:
                    photo = Photo.objects.create(
                        wedding=wedding,
                        image=SimpleUploadedFile(entry.name, source.read()),
                    )
                if not wedding.cover_photo_id:
                    wedding.cover_photo = photo
                    wedding.save(update_fields=["cover_photo"])

                queued.append(photo.id)
                if len(queued) >= ZIP_PROGRESS_SAVE_EVERY or index == len(entries):
                    for photo_id in queued:
                        process_photo.delay(photo_id)
                    queued = []
                    ZipImportJob.objects.filter(id=job.id).update(processed_images=index)

        job.status = ZipImportJob.STATUS_DONE
        job.save(update_fields=["status"])
    except Exception as exc:
        logger.exception("Failed to import archive job %s", job_id)
        ZipImportJob.objects.filter(id=job_id).update(
            status=ZipImportJob.STATUS_FAILED, error=str(exc)[:2000]
        )
    finally:
        if job.zip_file:
            job.zip_file.storage.delete(job.zip_file.name)
