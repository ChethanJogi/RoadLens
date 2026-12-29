# RoadLens backend + static site
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ROADLENS_ENV=production \
    ROADLENS_DEMO_MODE=0 \
    ROADLENS_DB_PATH=/data/roadlens.db \
    ROADLENS_UPLOADS_DIR=/data/uploads \
    ROADLENS_STATIC_DIR=/app/files/roadlens-site \
    ROADLENS_COOKIE_SECURE=1

WORKDIR /app

COPY requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt

RUN useradd --create-home --uid 10001 roadlens \
    && mkdir -p /data/uploads \
    && chown -R roadlens:roadlens /data

COPY backend backend
COPY data_pipeline data_pipeline
COPY --chown=roadlens:roadlens data data
COPY --chown=roadlens:roadlens ml ml
COPY files files
COPY raw/geo/station_coords.json raw/geo/station_coords.json
COPY --chown=roadlens:roadlens docs/DATA_QUALITY_REPORT.md docs/DATA_QUALITY_REPORT.md
USER roadlens

EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/ready', timeout=3)" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-access-log"]
