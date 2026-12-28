# RoadLens — Deployment and Operations

RoadLens has two run modes. Nothing here deploys publicly; that needs your approval and a host you choose.

## A. Local, no backend (offline demonstration)

```bash
cd files/roadlens-site
python -m http.server 3000
# open http://localhost:3000
```

Or unzip `files/roadlens-site.zip` and open `index.html` (map tiles need internet). Demo accounts: `user@roadlens.in / user123`, `admin@roadlens.in / admin123`, or continue as guest. Accounts live in the browser only.

Use this for a quick demo or a lab machine. Do not host these files publicly: demo auth is not secure.

## B. Local with backend (FastAPI, SQLite)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# development with demo accounts (local only)
ROADLENS_DEMO_MODE=1 python -m uvicorn backend.main:app --port 3000
# Windows PowerShell: $env:ROADLENS_DEMO_MODE="1"; python -m uvicorn backend.main:app --port 3000
```

Open <http://localhost:3000>. The backend serves the static site and replaces `/site-config.js` so the frontend uses server sign-in. API docs: <http://localhost:3000/api/docs>. Health: `/api/health`.

## C. Production checklist (single server)

1. Environment:
   ```
   ROADLENS_ENV=production
   ROADLENS_DEMO_MODE=0
   ROADLENS_COOKIE_SECURE=1
   ROADLENS_DB_PATH=/var/lib/roadlens/roadlens.db
   ROADLENS_UPLOADS_DIR=/var/lib/roadlens/uploads
   ROADLENS_STATIC_DIR=/opt/roadlens/files/roadlens-site
   ROADLENS_CORS_ORIGINS=
   ```
2. First admin:
   ```bash
   python -m backend.create_admin admin@your-domain.example "Admin Name"
   ```
   (Password prompt, or `ROADLENS_ADMIN_PASSWORD` for that command only.)
3. Run uvicorn on localhost only, behind a TLS reverse proxy (nginx/Caddy):
   ```
   uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers
   ```
   Use **one worker** with the in-memory rate limiter, or add proxy rate limiting for several workers.
4. nginx example:
   ```nginx
   server {
     listen 443 ssl;
     server_name roadlens.example;
     # ssl_certificate / ssl_certificate_key ...
     client_max_body_size 6m;
     location / {
       proxy_pass http://127.0.0.1:8000;
       proxy_set_header Host $host;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto https;
     }
   }
   ```
   Set `ROADLENS_TRUST_PROXY=1` only when this proxy is trusted.
5. Backups: copy `ROADLENS_DB_PATH` (SQLite file) and `ROADLENS_UPLOADS_DIR` on a schedule. Keep `ml/artifacts/` in version control.
6. Verify: `GET /api/health` returns `mode: standard`; demo logins must fail.

## D. Docker / Docker Compose

```bash
docker compose run --rm api python -m backend.create_admin admin@example.com "Admin Name"
docker compose up --build
```

The image runs as a non-root user, serves on port 8000, stores SQLite and uploads in the `roadlens_data` volume, and has a health check. The compose file keeps demo mode off. For HTTPS, put a reverse proxy in front and set `ROADLENS_COOKIE_SECURE=1`.

> Docker was not available in the verification environment; the Dockerfile and compose file are written but the image build was **not executed** there. Check the build on your machine before relying on it.

## E. Rebuilding data, model and site

```bash
python -m data_pipeline          # validate + features + metadata + quality report
python -m ml.train               # ~2 min: evaluation, artifacts, registry, ml/reports/MODEL_EVALUATION.md
python raw/build_site_data.py    # regenerate files/roadlens-site/data.js, geo.js, downloads
# or all three:
python scripts/run_pipeline.py
```

Re-zip the static site after frontend changes:

```bash
cd files/roadlens-site && zip -rq ../roadlens-site.zip . -x '.*'
```

## F. Environment variables

See `.env.example`. Main ones: `ROADLENS_ENV`, `ROADLENS_DEMO_MODE`, `ROADLENS_DB_PATH`, `ROADLENS_STATIC_DIR`, `ROADLENS_UPLOADS_DIR`, `ROADLENS_SESSION_HOURS`, `ROADLENS_COOKIE_SECURE`, `ROADLENS_CORS_ORIGINS`, `ROADLENS_LOGIN_MAX_ATTEMPTS`, `ROADLENS_MAX_UPLOAD_BYTES`, `ROADLENS_ADMIN_EMAIL`, `ROADLENS_ADMIN_PASSWORD`, and optional `GEMINI_API_KEY` / `OPENAI_API_KEY`.

## G. Troubleshooting

| Symptom | Check |
|---|---|
| Page shows "Sign in with your RoadLens account" but no account works | Demo accounts exist only with `ROADLENS_DEMO_MODE=1`. Create an admin with `backend.create_admin`. |
| Login works but reload signs you out | Cookie must be `Secure` only over HTTPS; set `ROADLENS_COOKIE_SECURE=0` for local HTTP. |
| Admin actions return 403 "Missing or invalid CSRF token" | Reload the page (fetch a fresh token from `/api/auth/me`), then act again. |
| `/api/models/metrics` or predict fails | Run `python -m ml.train` and `python raw/build_site_data.py`; artifacts in `ml/artifacts/` are required. |
| PDF report returns 501 | `reportlab` is not installed: `pip install -r requirements.txt`, or use `format=html` and print. |
| Map is blank | Basemap tiles need internet. |
| Static site loads but `/api/...` returns 404 | You are on the plain static server. Start uvicorn as in B. |
