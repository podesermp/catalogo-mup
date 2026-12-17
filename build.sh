#!/usr/bin/env bash
# Script de build do Render (plano gratuito, sem acesso ao Shell).
# Executado a cada deploy.
set -o errexit

pip install -r requirements.txt

# collectstatic não precisa do segredo real; o valor temporário só evita a falha de configuração no build.
SECRET_KEY="${SECRET_KEY:-build-only-descartada}" python manage.py collectstatic --noinput

python manage.py migrate

# Cria o superusuário a partir de DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL e DJANGO_SUPERUSER_PASSWORD.
# Se as variáveis não existirem ou o usuário já existir, o build continua normalmente.
python manage.py createsuperuser --noinput || echo "Superusuário não criado (já existe ou variáveis ausentes)."
