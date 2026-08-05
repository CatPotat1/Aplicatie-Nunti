import logging
import zipfile
from io import BytesIO

import cv2
import numpy as np
from celery import shared_task
from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps

from .clustering import assign_face_to_person
from .face_engine import detect_faces, square_crop
from .models import Face, PersonPhoto, Photo, Wedding, ZipImportJob
from .utils import is_image_filename

logger = logging.getLogger(__name__)

THUMBNAIL_MAX_SIDE = 1600
CROP_SIZE = 320
ZIP_PROGRESS_SAVE_EVERY = 20
MAX_ZIP_EXTRACT_IMAGES = 5000  # safety net against pathological/zip-bomb archives


def _load_normalized_rgb(path):
    """Opens the image, applies EXIF orientation, returns a plain RGB PIL image.

    Both the thumbnail and the face-detection array are derived from this
    same normalized image so bounding boxes/crops stay consistent with what
    gets displayed.
    """
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")


def _encode_jpeg_rgb(rgb_array, quality=88):
    buf = BytesIO()
    Image.fromarray(rgb_array).save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _blur_score(crop_bgr):
    """Laplacian variance of the crop — low values mean a blurry/out-of-focus
    face, used to avoid seeding a new Person from a low-quality detection."""
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


@shared_task(bind=True, max_retries=3, default_retry_delay=15)
def process_photo(self, photo_id):
    try:
        photo = Photo.objects.select_related("wedding").get(id=photo_id)
    except Photo.DoesNotExist:
        return

    try:
        rgb_image = _load_normalized_rgb(photo.image.path)
        photo.width, photo.height = rgb_image.size

        thumb = rgb_image.copy()
        thumb.thumbnail((THUMBNAIL_MAX_SIDE, THUMBNAIL_MAX_SIDE))
        photo.thumbnail.save(
            "thumb.jpg", ContentFile(_encode_jpeg_rgb(np.array(thumb))), save=False
        )
        photo.save(update_fields=["thumbnail", "width", "height"])

        rgb_array = np.array(rgb_image)
        bgr_array = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2BGR)

        faces = detect_faces(bgr_array)
        for f in faces:
            crop_bgr = square_crop(bgr_array, f.bbox, target_size=CROP_SIZE)
            crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)

            face = Face(
                photo=photo,
                wedding=photo.wedding,
                bbox={
                    "x1": float(f.bbox[0]),
                    "y1": float(f.bbox[1]),
                    "x2": float(f.bbox[2]),
                    "y2": float(f.bbox[3]),
                },
                embedding=f.normed_embedding.tolist(),
                detection_score=float(f.det_score),
                blur_score=_blur_score(crop_bgr),
            )
            face.crop_image.save("crop.jpg", ContentFile(_encode_jpeg_rgb(crop_rgb)), save=False)
            face.save()

            with transaction.atomic():
                # Serialize cluster assignment per wedding; other weddings
                # keep processing in parallel on other workers.
                Wedding.objects.select_for_update().get(id=photo.wedding_id)
                person = assign_face_to_person(face, photo.wedding_id)
                # A low-quality detection that doesn't match anyone existing
                # (blurry / tiny / low-confidence) is left unassigned rather
                # than spawning a new Person tile — see clustering.py.
                if person is not None:
                    PersonPhoto.objects.get_or_create(person=person, photo=photo)

        photo.processing_status = Photo.STATUS_DONE
        photo.processing_error = ""
        photo.save(update_fields=["processing_status", "processing_error"])
    except Exception as exc:
        logger.exception("Failed to process photo %s (attempt %s)", photo_id, self.request.retries)
        if self.request.retries < self.max_retries:
            # Transient failures (e.g. the InsightFace model still downloading on
            # a cold start) get a few retries with backoff before giving up.
            raise self.retry(exc=exc)
        Photo.objects.filter(id=photo_id).update(
            processing_status=Photo.STATUS_FAILED, processing_error=str(exc)[:2000]
        )


@shared_task(bind=True, max_retries=1)
def import_zip_job(self, job_id):
    """Extracts a .zip archive into Photo rows, one entry at a time (memory
    stays flat regardless of archive size — this is the path used for
    hundreds/thousands of photos), queuing process_photo for each as it goes
    so face detection starts well before extraction finishes."""
    try:
        job = ZipImportJob.objects.select_related("wedding").get(id=job_id)
    except ZipImportJob.DoesNotExist:
        return

    job.status = ZipImportJob.STATUS_PROCESSING
    job.save(update_fields=["status"])

    try:
        wedding = job.wedding
        with zipfile.ZipFile(job.zip_file.path) as zf:
            valid_entries = [
                info
                for info in zf.infolist()
                if not info.is_dir() and info.file_size > 0 and is_image_filename(info.filename.rsplit("/", 1)[-1])
            ][:MAX_ZIP_EXTRACT_IMAGES]
            job.total_images = len(valid_entries)
            job.save(update_fields=["total_images"])

            for i, info in enumerate(valid_entries, start=1):
                filename = info.filename.rsplit("/", 1)[-1]
                photo = Photo.objects.create(
                    wedding=wedding, image=ContentFile(zf.read(info), name=filename)
                )
                if not wedding.cover_photo_id:
                    wedding.cover_photo = photo
                    wedding.save(update_fields=["cover_photo"])
                process_photo.delay(photo.id)

                if i % ZIP_PROGRESS_SAVE_EVERY == 0 or i == len(valid_entries):
                    ZipImportJob.objects.filter(id=job.id).update(processed_images=i)

        job.status = ZipImportJob.STATUS_DONE
        job.save(update_fields=["status"])
    except Exception as exc:
        logger.exception("Failed to import zip job %s", job_id)
        ZipImportJob.objects.filter(id=job_id).update(
            status=ZipImportJob.STATUS_FAILED, error=str(exc)[:2000]
        )
    finally:
        if job.zip_file:
            job.zip_file.storage.delete(job.zip_file.name)
