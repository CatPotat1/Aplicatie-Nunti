"""Incremental face-to-person clustering.

Each wedding is clustered independently. For every newly detected face we
compare its embedding against the running centroid of every Person already
known in that wedding (cosine similarity — embeddings are L2-normalized, so
this is a plain dot product) and either fold it into the closest match or
start a new Person.

Two rules keep the public "Persoane" gallery clean:

1. A face may only *seed a new person* if it clears hard floors on sharpness,
   frontality, truncation and size. A blurry background face, a profile, or a
   head clipped by the frame edge makes a poor tile *and* a poor embedding —
   but it can still be absorbed into an existing person later, because that
   only adds a photo rather than creating a tile.
2. Nothing is ever discarded. Faces below the bar stay in the database with
   `person = NULL`, and people that turn out weak are flagged `auto_hidden`
   rather than deleted, so thresholds can be re-tuned and replayed with
   `manage.py recluster_wedding <id>` without re-uploading a single photo.
"""

import numpy as np
from django.conf import settings
from django.db.models import Count

from .models import Face, Person, PersonPhoto


def _face_size_px(face):
    bbox = face.bbox
    return min(bbox["x2"] - bbox["x1"], bbox["y2"] - bbox["y1"])


def clears_new_person_bar(face):
    """Whether a face is good enough to become a brand-new person tile."""
    return (
        face.detection_score >= settings.FACE_NEW_PERSON_MIN_SCORE
        and face.sharpness >= settings.FACE_NEW_PERSON_MIN_SHARPNESS
        and face.frontality >= settings.FACE_NEW_PERSON_MIN_FRONTALITY
        and face.truncation <= settings.FACE_NEW_PERSON_MAX_TRUNCATION
        and face.relative_size >= settings.FACE_NEW_PERSON_MIN_RELATIVE_SIZE
        and _face_size_px(face) >= settings.FACE_NEW_PERSON_MIN_SIZE_PX
    )


class WeddingClusterer:
    """Clusters a batch of faces for one wedding.

    Holds every person's centroid in a single (n, 512) matrix so each face
    costs one `matmul` instead of re-reading and re-parsing every Person row
    from the database. At a few thousand photos the old per-face query loop
    was the dominant cost, not the arithmetic.

    Not safe to run concurrently for the same wedding — callers hold the
    wedding row lock (see tasks.cluster_pending_faces).
    """

    def __init__(self, wedding_id):
        self.wedding_id = wedding_id
        self._person_ids = []
        self._face_counts = []
        self._people = {}  # id -> Person, so assign() never re-queries
        self._centroids = np.zeros((0, 512), dtype=np.float32)
        self._dirty = set()  # indices whose centroid changed since the last flush
        self._considered = []  # every face passed to assign(), matched or not
        self._next_order = Person.objects.filter(wedding_id=wedding_id).count()
        self._load_existing()

    def _load_existing(self):
        people = list(
            Person.objects.filter(wedding_id=self.wedding_id, centroid_embedding__isnull=False)
        )
        self._person_ids = [p.id for p in people]
        self._face_counts = [p.face_count for p in people]
        self._people = {p.id: p for p in people}
        self._centroids = (
            np.asarray([p.centroid_embedding for p in people], dtype=np.float32)
            if people
            else np.zeros((0, 512), dtype=np.float32)
        )

    def _best_match(self, embedding):
        if not len(self._person_ids):
            return None, -1.0
        scores = self._centroids @ embedding
        index = int(np.argmax(scores))
        return index, float(scores[index])

    def assign(self, face):
        """Attaches `face` to a person, creating one if warranted.

        Centroid updates stay in memory and are written by `flush()`. Saving
        them per face meant rewriting a 512-float Postgres array on every
        single detection, which dominated the clustering pass.

        Returns the Person, or None when the face matched nobody and wasn't
        good enough to start a new tile.
        """
        embedding = np.asarray(face.embedding, dtype=np.float32)
        face.clustered = True
        self._considered.append(face)

        index, score = self._best_match(embedding)

        if index is not None and score >= settings.FACE_MATCH_COSINE_THRESHOLD:
            person_id = self._person_ids[index]
            count = self._face_counts[index]

            merged = (self._centroids[index] * count + embedding) / (count + 1)
            norm = np.linalg.norm(merged)
            if norm > 0:
                merged = merged / norm

            self._centroids[index] = merged
            self._face_counts[index] = count + 1
            self._dirty.add(index)

            face.person_id = person_id
            return self._people[person_id]

        if not clears_new_person_bar(face):
            return None

        person = Person.objects.create(
            wedding_id=self.wedding_id,
            representative_face=face,
            centroid_embedding=embedding.tolist(),
            face_count=1,
            quality_score=face.quality_score,
            order=self._next_order,
            # A brand-new person starts with a single photo, which is below the
            # public minimum; refresh_people_visibility() promotes it as soon as
            # more photos of the same face arrive.
            auto_hidden=True,
        )
        self._next_order += 1
        self._people[person.id] = person

        self._person_ids.append(person.id)
        self._face_counts.append(1)
        self._centroids = np.vstack([self._centroids, embedding[None, :]])

        face.person_id = person.id
        return person

    def flush(self):
        """Writes everything `assign()` accumulated, in a handful of queries."""
        if self._considered:
            Face.objects.bulk_update(
                self._considered, ["person", "clustered"], batch_size=500
            )
            PersonPhoto.objects.bulk_create(
                [
                    PersonPhoto(person_id=face.person_id, photo_id=face.photo_id)
                    for face in self._considered
                    if face.person_id is not None
                ],
                ignore_conflicts=True,
                batch_size=500,
            )
            self._considered = []

        if self._dirty:
            updated = []
            for index in self._dirty:
                person = self._people[self._person_ids[index]]
                person.centroid_embedding = self._centroids[index].tolist()
                person.face_count = self._face_counts[index]
                updated.append(person)
            Person.objects.bulk_update(
                updated, ["centroid_embedding", "face_count"], batch_size=200
            )
            self._dirty = set()


def assign_face_to_person(face, wedding_id):
    """Single-face convenience wrapper (used by recluster_wedding)."""
    return WeddingClusterer(wedding_id).assign(face)


def refresh_people_visibility(wedding_id, person_ids=None):
    """Recomputes each person's representative crop, quality and visibility.

    Two things get fixed here that can't be decided when a face first arrives:
    the representative crop (the seeding face is rarely the best one the person
    has) and whether the person is worth showing at all (which depends on how
    many photos they ended up in).
    """
    people = Person.objects.filter(wedding_id=wedding_id)
    if person_ids is not None:
        people = people.filter(id__in=list(person_ids))
    people = people.annotate(photo_total=Count("person_photos", distinct=True))

    for person in people:
        updates = {}

        if not person.is_manual:
            best = (
                Face.objects.filter(person=person)
                .order_by("-quality_score", "-detection_score", "id")
                .first()
            )
            if best is not None:
                # A hand-picked crop is never overwritten, but the person's
                # quality still tracks their best face — that's what visibility
                # is judged on, independently of which crop is on display.
                if not person.representative_locked and person.representative_face_id != best.id:
                    updates["representative_face"] = best
                if person.quality_score != best.quality_score:
                    updates["quality_score"] = best.quality_score

            quality = best.quality_score if best is not None else 0.0
            trusted = person.photo_total >= settings.FACE_PERSON_TRUSTED_PHOTOS
            min_quality = (
                settings.FACE_PERSON_MIN_QUALITY_TRUSTED
                if trusted
                else settings.FACE_PERSON_MIN_QUALITY
            )
            should_hide = (
                quality < min_quality
                or person.photo_total < settings.FACE_MIN_PHOTOS_FOR_PUBLIC
            )
            if person.auto_hidden != should_hide:
                updates["auto_hidden"] = should_hide

        if updates:
            for field, value in updates.items():
                setattr(person, field, value)
            person.save(update_fields=list(updates.keys()))
