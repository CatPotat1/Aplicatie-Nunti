"""Thin wrapper around InsightFace (RetinaFace detection + ArcFace embeddings)
plus the per-face quality signals used to decide what deserves a public
"person" tile.

The `buffalo_l` model pack is downloaded once (on first use) into
INSIGHTFACE_HOME and cached there — see the `insightface_models` volume in
docker-compose.yml.

Only the `detection` and `recognition` sub-models are loaded. The pack also
ships `landmark_3d_68`, `landmark_2d_106` and `genderage`, which InsightFace
would otherwise run for *every* face; nothing in this project reads their
output, so skipping them is a large, free speedup. Note that dropping
landmark_3d_68 also drops `face.pose`, which is why frontality below is
derived from the 5 detection keypoints instead.
"""

import contextlib
import logging
import threading

import cv2
import numpy as np
import onnxruntime as ort
from django.conf import settings
from insightface.app import FaceAnalysis
from insightface.app.common import Face as InsightFaceResult

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_app = None

# Face crops are measured for sharpness at (at most) this size. Larger crops
# are downscaled to it so the metric means the same thing for a 1000px face
# and a 200px one; smaller crops are left alone rather than upscaled, since
# upscaling would invent detail the photo never had.
SHARPNESS_REFERENCE_PX = 160


def _providers():
    """ONNX Runtime execution providers, in priority order.

    GPU is opt-in via INSIGHTFACE_USE_GPU: if it's requested but CUDA isn't
    actually available in the container, onnxruntime silently falls back to
    CPU, so listing both keeps the app working either way.
    """
    if settings.INSIGHTFACE_USE_GPU:
        return ["CUDAExecutionProvider", "CPUExecutionProvider"]
    return ["CPUExecutionProvider"]


def _limited_options(threads):
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    return options


@contextlib.contextmanager
def _thread_limited_sessions(threads):
    """Caps the thread pool of every ONNX Runtime session created inside.

    Thread counts can only be set when a session is constructed, and
    InsightFace builds its sessions internally without exposing SessionOptions,
    so we briefly swap in subclasses that supply them.

    Patching `onnxruntime.InferenceSession` alone is not enough: InsightFace
    wraps it in `PickableInferenceSession`, which captures the base class at
    import time and would therefore keep using the unpatched original — which
    is exactly what happened, leaving every worker with a pool sized to the
    whole machine and 16 of them fighting over the same cores.
    """
    patched = []

    original_session = ort.InferenceSession

    class ThreadLimitedSession(original_session):
        def __init__(self, *args, **kwargs):
            if kwargs.get("sess_options") is None:
                kwargs["sess_options"] = _limited_options(threads)
            super().__init__(*args, **kwargs)

    ort.InferenceSession = ThreadLimitedSession
    patched.append((ort, "InferenceSession", original_session))

    try:
        from insightface.model_zoo import model_zoo as insight_model_zoo

        original_pickable = insight_model_zoo.PickableInferenceSession

        class ThreadLimitedPickableSession(original_pickable):
            def __init__(self, model_path, **kwargs):
                if kwargs.get("sess_options") is None:
                    kwargs["sess_options"] = _limited_options(threads)
                super().__init__(model_path, **kwargs)

        insight_model_zoo.PickableInferenceSession = ThreadLimitedPickableSession
        patched.append((insight_model_zoo, "PickableInferenceSession", original_pickable))
    except (ImportError, AttributeError):  # pragma: no cover - upstream layout change
        logger.warning("Could not patch PickableInferenceSession; ORT thread limit may not apply")

    try:
        yield
    finally:
        for module, attribute, original in patched:
            setattr(module, attribute, original)


def get_face_app():
    global _app
    if _app is None:
        with _lock:
            if _app is None:
                threads = settings.FACE_ENGINE_THREADS
                cv2.setNumThreads(threads)

                with _thread_limited_sessions(threads):
                    app = FaceAnalysis(
                        name=settings.INSIGHTFACE_MODEL_PACK,
                        root=settings.INSIGHTFACE_HOME,
                        providers=_providers(),
                        allowed_modules=["detection", "recognition"],
                    )
                    app.prepare(
                        ctx_id=0 if settings.INSIGHTFACE_USE_GPU else -1,
                        det_size=(640, 640),
                    )
                _app = app
                logger.info(
                    "InsightFace ready (modules=%s, providers=%s, threads=%s)",
                    list(app.models.keys()),
                    _providers(),
                    threads,
                )
    return _app


def detect_faces(image_bgr):
    """Detected faces with embeddings, for a BGR numpy image.

    Deliberately not `FaceAnalysis.get()`: that computes an ArcFace embedding
    for *every* detection before we get a chance to reject any, and embedding
    is by far the most expensive step (~0.5s per face versus ~0.25s to detect
    a whole photo). Detections are filtered on confidence and size first, so
    we only pay for the faces we're actually going to keep — a crowd shot full
    of unusable background specks no longer costs more than the group in front
    of the camera.
    """
    app = get_face_app()
    detector = app.models["detection"]
    recognizer = app.models["recognition"]

    bboxes, keypoints = detector.detect(image_bgr, max_num=0, metric="default")
    if bboxes is None or not len(bboxes):
        return []

    faces = []
    for i in range(bboxes.shape[0]):
        score = float(bboxes[i, 4])
        if score < settings.FACE_DETECTION_MIN_SCORE:
            continue

        bbox = bboxes[i, 0:4]
        if min(bbox[2] - bbox[0], bbox[3] - bbox[1]) < settings.FACE_MIN_EMBED_SIZE_PX:
            # Too small for the embedding to mean anything — identity from a
            # face this size is guesswork, and it could never seed a tile.
            continue

        face = InsightFaceResult(
            bbox=bbox,
            kps=keypoints[i] if keypoints is not None else None,
            det_score=score,
        )
        recognizer.get(image_bgr, face)
        faces.append(face)

    return faces


# --- Quality signals -------------------------------------------------------


def sharpness_score(image_bgr, bbox):
    """Contrast-normalised variance of the Laplacian over the face region.

    Dividing by the region's own variance makes the number comparable across
    bright/flat and dark/contrasty photos — what we care about is how much
    high-frequency detail there is *relative* to the overall contrast, which
    is what separates an in-focus face from an out-of-focus one.

    Measured on the raw pixels, before the crop is padded and resized for
    storage: the stored 320px crop upsamples small faces, which smooths them
    and made the old metric report tiny faces as "sharp".
    """
    h, w = image_bgr.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in bbox)
    x1, y1 = max(x1, 0), max(y1, 0)
    x2, y2 = min(x2, w), min(y2, h)
    if x2 - x1 < 8 or y2 - y1 < 8:
        return 0.0

    region = image_bgr[y1:y2, x1:x2]
    longest = max(region.shape[0], region.shape[1])
    if longest > SHARPNESS_REFERENCE_PX:
        scale = SHARPNESS_REFERENCE_PX / longest
        region = cv2.resize(
            region,
            (max(int(region.shape[1] * scale), 1), max(int(region.shape[0] * scale), 1)),
            interpolation=cv2.INTER_AREA,
        )

    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    return lap_var / (float(gray.var()) + 1e-6)


def frontality_score(kps):
    """1.0 for a face looking at the camera, →0.0 for a full profile.

    Uses the asymmetry between the nose and each eye: on a frontal face the
    nose sits equidistant from both eyes, on a profile it collapses towards
    one of them. Taking a *ratio* of distances makes this invariant to head
    tilt and to how big the face is in the frame.
    """
    if kps is None or len(kps) < 3:
        return 1.0  # unknown — don't penalise

    kps = np.asarray(kps, dtype=np.float32)
    left_eye, right_eye, nose = kps[0], kps[1], kps[2]

    dist_left = float(np.linalg.norm(nose - left_eye))
    dist_right = float(np.linalg.norm(nose - right_eye))
    total = dist_left + dist_right
    if total <= 1e-6:
        return 0.0

    asymmetry = abs(dist_left - dist_right) / total
    # ~0.35 asymmetry is already a hard profile; clamp to that as the floor.
    return float(max(0.0, 1.0 - min(asymmetry / 0.35, 1.0)))


def truncation_score(bbox, image_width, image_height):
    """Fraction of the face box that falls outside the frame (0 = fully
    visible, 1 = entirely out). Catches the half-faces clipped by the edge of
    the photo, which `square_crop` would otherwise silently black-pad."""
    x1, y1, x2, y2 = bbox
    total = max((x2 - x1) * (y2 - y1), 1e-6)
    ix1, iy1 = max(x1, 0), max(y1, 0)
    ix2, iy2 = min(x2, image_width), min(y2, image_height)
    inside = max(ix2 - ix1, 0) * max(iy2 - iy1, 0)
    return float(max(0.0, 1.0 - inside / total))


def relative_size_score(bbox, image_width, image_height):
    """Face size as a fraction of the image's linear scale.

    An absolute pixel threshold is meaningless on its own: 70px is a portrait
    on a 800px photo and a speck on a 5333px one.
    """
    x1, y1, x2, y2 = bbox
    face_scale = np.sqrt(max((x2 - x1) * (y2 - y1), 0.0))
    image_scale = np.sqrt(max(image_width * image_height, 1e-6))
    return float(face_scale / image_scale)


def composite_quality(detection_score, sharpness, frontality, truncation, relative_size):
    """Single 0..1 score used to rank faces — picks each person's
    representative crop and decides which people are good enough to show."""

    def clamp01(value):
        return float(min(max(value, 0.0), 1.0))

    detection_part = clamp01((detection_score - 0.5) / 0.5)
    sharpness_part = clamp01(sharpness / settings.FACE_QUALITY_SHARPNESS_TARGET)
    size_part = clamp01(relative_size / settings.FACE_QUALITY_SIZE_TARGET)

    return clamp01(
        0.30 * sharpness_part
        + 0.25 * clamp01(frontality)
        + 0.20 * size_part
        + 0.15 * detection_part
        + 0.10 * clamp01(1.0 - truncation)
    )


def measure_face(face, image_bgr):
    """All quality signals for one detected face, as a plain dict ready to be
    stored on the Face row."""
    height, width = image_bgr.shape[:2]
    bbox = face.bbox

    sharpness = sharpness_score(image_bgr, bbox)
    frontality = frontality_score(getattr(face, "kps", None))
    truncation = truncation_score(bbox, width, height)
    relative_size = relative_size_score(bbox, width, height)

    return {
        "sharpness": sharpness,
        "frontality": frontality,
        "truncation": truncation,
        "relative_size": relative_size,
        "quality_score": composite_quality(
            float(face.det_score), sharpness, frontality, truncation, relative_size
        ),
    }


def square_crop(image_bgr, bbox, margin=0.6, target_size=320):
    """Square crop centered on `bbox` with extra margin around the face,
    padded with black where the crop extends past the image edges (e.g. a
    face near the frame border), then resized to target_size x target_size.
    """
    h, w = image_bgr.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    cx, cy = x1 + bw / 2, y1 + bh / 2
    side = max(bw, bh) * (1 + margin)
    half = side / 2

    left = int(round(cx - half))
    top = int(round(cy - half))
    right = int(round(cx + half))
    bottom = int(round(cy + half))
    crop_w, crop_h = right - left, bottom - top

    canvas = np.zeros((max(crop_h, 1), max(crop_w, 1), 3), dtype=image_bgr.dtype)

    src_left, src_top = max(left, 0), max(top, 0)
    src_right, src_bottom = min(right, w), min(bottom, h)
    dst_left, dst_top = src_left - left, src_top - top
    dst_right = dst_left + max(src_right - src_left, 0)
    dst_bottom = dst_top + max(src_bottom - src_top, 0)

    if src_right > src_left and src_bottom > src_top:
        canvas[dst_top:dst_bottom, dst_left:dst_right] = image_bgr[src_top:src_bottom, src_left:src_right]

    return cv2.resize(canvas, (target_size, target_size), interpolation=cv2.INTER_AREA)
