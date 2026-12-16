# Imagem de produção do catalogo-mup.
# A base pode ser trocada com --build-arg BASE_IMAGE=... (útil em ambientes sem acesso ao Docker Hub).
ARG BASE_IMAGE=python:3.12-slim-bookworm
FROM ${BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Usuário sem privilégios para executar a aplicação.
RUN groupadd --system app && useradd --system --gid app --home /app app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# collectstatic roda no build e não acessa o banco. A SECRET_KEY é descartada logo em seguida.
RUN DEBUG=0 SECRET_KEY=build-only-descartada python manage.py collectstatic --noinput \
    && mkdir -p /app/media \
    && chown -R app:app /app/media

USER app

EXPOSE 8000

ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-", "--control-socket", "/tmp/gunicorn.ctl"]
