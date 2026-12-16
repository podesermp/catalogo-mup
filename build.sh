#!/usr/bin/env bash
# Script de build do Render. Executado a cada deploy.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate
