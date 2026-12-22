#!/usr/bin/env bash
# exit on error
set -o errexit

# Apply database migrations
python manage.py migrate --no-input

# Collect static files
python manage.py collectstatic --no-input

# Start Celery worker in the background ONLY if explicitly requested via START_EMBEDDED_WORKER
# (In production render.yaml, Celery worker runs as its own separate background service)
if [ "${START_EMBEDDED_WORKER}" = "true" ] || [ "${START_EMBEDDED_WORKER}" = "True" ]; then
    echo "Starting embedded Celery worker..."
    celery -A config worker --loglevel=info --concurrency=1 --pool=solo &
fi

# Start Gunicorn in the foreground
# Render automatically injects the PORT environment variable
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120
