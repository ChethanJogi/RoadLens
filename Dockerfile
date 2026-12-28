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

COPY . .

RUN useradd --create-home --uid 10001 roadlens \
    && mkdir -p /data/uploads \
    && chown -R roadlens:roadlens /data /app
USER roadlens

EXPOSE 8000
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
