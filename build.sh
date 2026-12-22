#!/usr/bin/env bash
# Build script used by Render services (web, worker, cron)
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --no-input
