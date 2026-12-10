#!/bin/sh
# Production entry point: apply migrations, create the first admin (if
# DJANGO_SUPERUSER_* are set), then start the web server.
set -e
python manage.py migrate --noinput
python manage.py ensure_superuser


exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-3}" \
    --timeout 60 \
    --access-logfile -
