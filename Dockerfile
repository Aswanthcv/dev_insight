# DevInsight web/worker image (production-style services via docker-compose).
FROM python:3.12-slim

# git is required for GitHub repository ingestion; build tools cover the
# wheels that chromadb/torch may need to compile on exotic platforms.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git build-essential \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN python manage.py collectstatic --noinput --clear

# The web process runs migrations on start so `docker compose up` is enough
# for a first run; migrations are idempotent.
CMD ["sh", "-c", "python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 120"]
