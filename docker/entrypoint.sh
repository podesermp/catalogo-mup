#!/bin/sh
# Aplica as migrações antes de iniciar o processo principal.
# Desligue com RUN_MIGRATIONS=0 quando as migrações forem executadas em outra etapa.
set -e

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
  echo "Aplicando migrações..."
  python manage.py migrate --noinput
fi

exec "$@"
