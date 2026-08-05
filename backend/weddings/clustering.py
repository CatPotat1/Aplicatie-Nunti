"""Incremental face-to-person clustering.

Each wedding is clustered independently. For every newly detected face we
compare its embedding against the running centroid of every Person already
known in that wedding (cosine similarity — embeddings are L2-normalized, so
this is a plain dot product) and either fold it into the closest match or
start a new Person.

`assign_face_to_person` must be called while holding a lock on the Wedding
row (see weddings/tasks.py) so that concurrent Celery workers processing
photos from the same wedding don't race and create duplicate Person rows for
the same face — different weddings still process fully in parallel.

A face that doesn't match anyone existing only gets to seed a *new* Person
tile if it clears a quality bar (confidence, size, sharpness) — otherwise
it's left unassigned (Face.person stays null). This keeps things like
blurry background faces, half-faces cut at the frame edge, or faces painted
on church icons from cluttering the public "Persoane" gallery with garbage
tiles, without discarding the detection itself (it can still later match a
real person's centroid, and admin can always review it manually).
"""

import numpy as np
from django.conf import settings

from .models import Person


def _face_size_px(face):
    bbox = face.bbox
    return min(bbox["x2"] - bbox["x1"], bbox["y2"] - bbox["y1"])


def _clears_new_person_quality_bar(face):
    return (
        face.detection_score >= settings.FACE_NEW_PERSON_MIN_SCORE
        and _face_size_px(face) >= settings.FACE_NEW_PERSON_MIN_SIZE_PX
        and face.blur_score >= settings.FACE_NEW_PERSON_MIN_BLUR
    )


def assign_face_to_person(face, wedding_id):
    embedding = np.array(face.embedding, dtype=np.float32)

    best_person = None
    best_score = -1.0
    for person in Person.objects.filter(wedding_id=wedding_id, centroid_embedding__isnull=False):
        centroid = np.array(person.centroid_embedding, dtype=np.float32)
        score = float(np.dot(embedding, centroid))
        if score > best_score:
            best_score = score
            best_person = person

    if best_person is not None and best_score >= settings.FACE_MATCH_COSINE_THRESHOLD:
        new_count = best_person.face_count + 1
        new_centroid = (
            np.array(best_person.centroid_embedding, dtype=np.float32) * best_person.face_count + embedding
        ) / new_count
        norm = np.linalg.norm(new_centroid)
        if norm > 0:
            new_centroid = new_centroid / norm
        best_person.centroid_embedding = new_centroid.tolist()
        best_person.face_count = new_count
        best_person.save(update_fields=["centroid_embedding", "face_count"])
        face.person = best_person
        face.save(update_fields=["person"])
        return best_person

    if not _clears_new_person_quality_bar(face):
        return None

    next_order = Person.objects.filter(wedding_id=wedding_id).count()
    person = Person.objects.create(
        wedding_id=wedding_id,
        representative_face=face,
        centroid_embedding=embedding.tolist(),
        face_count=1,
        order=next_order,
    )
    face.person = person
    face.save(update_fields=["person"])
    return person
