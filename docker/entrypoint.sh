#!/bin/sh
# Bring the database up to date, then start the app (gunicorn by default).
set -e
python manage.py migrate --noinput
exec "$@"
