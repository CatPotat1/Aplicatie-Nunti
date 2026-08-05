#!/bin/sh
set -e

if [ "$RUN_MIGRATIONS" = "1" ]; then
  echo "Running migrations..."
  python manage.py migrate --noinput
  python manage.py seed_admin
fi

if [ "$WARMUP_FACE_MODEL" = "1" ]; then
  echo "Warming up face model..."
  python manage.py warmup_face_model
fi

exec "$@"
