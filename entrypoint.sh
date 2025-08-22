#!/usr/bin/env bash
set -e

# Optional: wait for Postgres/Redis here if needed

python manage.py migrate --noinput
python manage.py collectstatic --noinput

# Start gunicorn
exec gunicorn transcriber.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers 2 \
  --timeout 120
