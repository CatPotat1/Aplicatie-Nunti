"""Thin wrapper around InsightFace (RetinaFace detection + ArcFace embeddings).

Runs fully locally on CPU. The `buffalo_l` model pack is downloaded once
(on first use) into INSIGHTFACE_HOME and cached there for subsequent runs —
see the `insightface_models` volume in docker-compose.yml.
"""

import threading

import cv2
import numpy as np
from django.conf import settings
from insightface.app import FaceAnalysis

_lock = threading.Lock()
_app = None


def get_face_app():
    global _app
    if _app is None:
        with _lock:
            if _app is None:
                app = FaceAnalysis(
                    name=settings.INSIGHTFACE_MODEL_PACK,
                    root=settings.INSIGHTFACE_HOME,
                    providers=["CPUExecutionProvider"],
                )
                app.prepare(ctx_id=-1, det_size=(640, 640))
                _app = app
    return _app


def detect_faces(image_bgr):
    """Returns InsightFace `Face` results (bbox, embedding, normed_embedding,
    det_score) for a BGR numpy image, filtered by FACE_DETECTION_MIN_SCORE."""
    app = get_face_app()
    faces = app.get(image_bgr)
    return [f for f in faces if f.det_score >= settings.FACE_DETECTION_MIN_SCORE]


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
