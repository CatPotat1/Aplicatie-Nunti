import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() == "true"

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",") if h.strip()]

FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "corsheaders",
    "axes",
    "accounts",
    "weddings",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=os.environ.get(
            "DATABASE_URL",
            "postgres://postgres:postgres@db:5432/wedding_gallery",
        ),
        conn_max_age=600,
    )
}

AUTH_USER_MODEL = "accounts.AdminUser"

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

# Deliberately empty: accounts are created by the studio owner for a handful of
# known photographers, not opened to public sign-up, so the usual strength rules
# only got in the way of setting a password and handing it over. A password is
# still required and length-capped (see accounts/serializers.py), and repeated
# failed logins are still locked out by django-axes below.
AUTH_PASSWORD_VALIDATORS = []

# django-axes: lock out after repeated failed logins (brute-force protection).
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # hours
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False

LANGUAGE_CODE = "ro-ro"
TIME_ZONE = "Europe/Bucharest"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- CORS / CSRF: SPA on a different origin (Vite dev server) using cookie session auth ---
CORS_ALLOWED_ORIGINS = [FRONTEND_ORIGIN]
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = [FRONTEND_ORIGIN]

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
# Frontend JS must read this cookie to send it back as the X-CSRFToken header.
CSRF_COOKIE_HTTPONLY = False
CSRF_HEADER_NAME = "HTTP_X_CSRFTOKEN"

SECURE_CONTENT_TYPE_NOSNIFF = True

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ],
    "DEFAULT_PAGINATION_CLASS": None,
    # Only the public review form is throttled — it's the one unauthenticated
    # endpoint that writes, so it's the one worth rate-limiting.
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.ScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"reviews": "10/hour"},
}

# --- Celery ---
CELERY_BROKER_URL = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_RESULT_BACKEND = os.environ.get("REDIS_URL", "redis://redis:6379/0")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
# Acknowledge a task only once it has finished, and hand it back to the queue if
# the worker dies mid-flight. Without this, restarting the worker during a large
# import silently drops whatever was in progress and those photos sit at
# "pending" forever, with nothing left to retry them.
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
# Long tasks + acks_late means a crashed worker's photos would otherwise wait for
# the default hour-long visibility timeout before being redelivered.
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 900}
# Face detection holds a lot of memory; recycling workers keeps that bounded over
# an import of thousands of photos.
CELERY_WORKER_MAX_TASKS_PER_CHILD = 200
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_ALWAYS_EAGER = os.environ.get("CELERY_TASK_ALWAYS_EAGER", "false").lower() == "true"

# --- Admin seed (see weddings/management/commands/seed_admin.py) ---
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")
ADMIN_INITIAL_PASSWORD = os.environ.get("ADMIN_INITIAL_PASSWORD", "")

# --- Billing ---
# Shown to a photographer who has run out of galleries, so they know who to
# pay. Access itself is granted by hand from the admin panel; there is no
# payment provider in the loop. Left empty, the paywall page just says to get
# in touch with the administrator.
BILLING_CONTACT_EMAIL = os.environ.get("BILLING_CONTACT_EMAIL", "")

# --- Face recognition ---
INSIGHTFACE_MODEL_PACK = os.environ.get("INSIGHTFACE_MODEL_PACK", "buffalo_l")
INSIGHTFACE_HOME = os.environ.get("INSIGHTFACE_HOME", "/root/.insightface")
# Opt-in GPU (CUDAExecutionProvider). Falls back to CPU automatically if CUDA
# isn't available inside the container, so it's safe to leave on.
INSIGHTFACE_USE_GPU = os.environ.get("INSIGHTFACE_USE_GPU", "false").lower() == "true"
# Threads per worker *process* for OpenCV/ONNX Runtime. Kept low on purpose:
# parallelism comes from running many Celery workers, and letting each one grab
# every core just makes them fight over the CPU.
FACE_ENGINE_THREADS = int(os.environ.get("FACE_ENGINE_THREADS", "2"))

FACE_MATCH_COSINE_THRESHOLD = float(os.environ.get("FACE_MATCH_COSINE_THRESHOLD", "0.5"))
# Detections below this score aren't tracked at all (too likely to be noise).
FACE_DETECTION_MIN_SCORE = float(os.environ.get("FACE_DETECTION_MIN_SCORE", "0.65"))
# Faces smaller than this (in working-image pixels) never get an embedding
# computed. Below roughly this size ArcFace output is unreliable anyway, and
# skipping them is what keeps crowd shots cheap — embedding is ~0.5s per face.
FACE_MIN_EMBED_SIZE_PX = float(os.environ.get("FACE_MIN_EMBED_SIZE_PX", "32"))
# Photos are decoded down to this longest side for detection, thumbnails and
# face crops. Detection itself runs at 640px, and crops are stored at 320px, so
# decoding a full 21 MP frame is wasted work — but keep this comfortably above
# the crop size or crops of smaller faces start to look soft.
FACE_WORKING_MAX_SIDE = int(os.environ.get("FACE_WORKING_MAX_SIDE", "2560"))

# --- Face quality ---------------------------------------------------------
# Every detected face is stored and can still match an existing person. These
# thresholds only decide two things: whether a face may *seed a brand-new
# person tile*, and whether the resulting person is good enough to show
# publicly. Nothing is discarded, so these can be re-tuned and replayed with
# `manage.py recluster_wedding <id>` without re-uploading anything.
#
# Normalisation targets — the value at which a signal earns full marks in the
# composite score (see weddings/face_engine.py:composite_quality).
#
# Measured over a real 1500-photo wedding, sharpness spans ~0.02 (unusable) to
# ~1.05 (tack sharp) with a median of 0.19. The target must sit inside that
# range or the term stops discriminating: at the previous value of 0.08 every
# face above the 12th percentile earned full marks, so a blurred guest scored
# the same on sharpness as a perfectly focused portrait — which is exactly how
# blurred faces kept earning public tiles.
FACE_QUALITY_SHARPNESS_TARGET = float(os.environ.get("FACE_QUALITY_SHARPNESS_TARGET", "0.45"))
FACE_QUALITY_SIZE_TARGET = float(os.environ.get("FACE_QUALITY_SIZE_TARGET", "0.10"))

# Hard floors a face must clear to seed a NEW person (an already-known person
# still absorbs weaker faces of the same individual — those are just extra
# photos, not new tiles).
FACE_NEW_PERSON_MIN_SCORE = float(os.environ.get("FACE_NEW_PERSON_MIN_SCORE", "0.8"))
FACE_NEW_PERSON_MIN_SHARPNESS = float(os.environ.get("FACE_NEW_PERSON_MIN_SHARPNESS", "0.03"))
FACE_NEW_PERSON_MIN_FRONTALITY = float(os.environ.get("FACE_NEW_PERSON_MIN_FRONTALITY", "0.45"))
FACE_NEW_PERSON_MAX_TRUNCATION = float(os.environ.get("FACE_NEW_PERSON_MAX_TRUNCATION", "0.08"))
FACE_NEW_PERSON_MIN_RELATIVE_SIZE = float(os.environ.get("FACE_NEW_PERSON_MIN_RELATIVE_SIZE", "0.025"))
FACE_NEW_PERSON_MIN_SIZE_PX = float(os.environ.get("FACE_NEW_PERSON_MIN_SIZE_PX", "70"))

# Visibility of the resulting person in the public gallery. A person whose best
# face is weak, or who only ever appears in a single photo, is auto-hidden —
# in practice one-photo "people" are almost always noise (a blurred guest in
# the background, a face on a painting). The photographer sees them in a
# review section in the admin panel and can unhide with one click.
# Tuned against a real 1500-photo wedding by eye: at 0.80 the tiles that
# survive are recognisable guests, while blurred, heavily side-on and
# hand-occluded crops fall below it. Note a *hard* floor on sharpness alone was
# tried and rejected — that metric responds to texture as much as to focus
# (smooth, softly-lit skin in a perfectly sharp portrait scores as low as a
# genuinely blurred face), so it only works as one weighted term among several.
FACE_PERSON_MIN_QUALITY = float(os.environ.get("FACE_PERSON_MIN_QUALITY", "0.80"))
FACE_MIN_PHOTOS_FOR_PUBLIC = int(os.environ.get("FACE_MIN_PHOTOS_FOR_PUBLIC", "2"))

# Appearing in many photos is strong evidence of being a real guest rather than
# a detection artefact, so those people are held to a lower bar: the quality
# score then only has to show the crop is usable, not that it's a portrait.
# Without this, guests photographed 30-60 times were hidden purely because they
# never happened to face the camera dead-on in a sharp frame.
FACE_PERSON_TRUSTED_PHOTOS = int(os.environ.get("FACE_PERSON_TRUSTED_PHOTOS", "5"))
FACE_PERSON_MIN_QUALITY_TRUSTED = float(os.environ.get("FACE_PERSON_MIN_QUALITY_TRUSTED", "0.68"))

DATA_UPLOAD_MAX_MEMORY_SIZE = 200 * 1024 * 1024  # allow multi-photo uploads
FILE_UPLOAD_MAX_MEMORY_SIZE = 200 * 1024 * 1024

MAX_UPLOAD_FILES_PER_REQUEST = 2000
