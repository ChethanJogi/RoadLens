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

The image runs as a non-root user and stores SQLite and uploads in the project's `roadlens_data` volume. Compose publishes to loopback and defaults to secure cookies with demo accounts disabled. Use an HTTPS reverse proxy for authenticated production access. Set `ROADLENS_PORT` before starting to select an unused host port.

For a local HTTP demo, use a separate project so it has its own volume:

```sh
docker compose -p roadlens-demo -f docker-compose.yml -f docker-compose.demo.yml up --build
```

Back up SQLite and uploads together. Stop the RoadLens service to quiesce writes, then back up the named volume and keep a copy outside Docker. Restore into a fresh volume on an isolated Compose project first. Verify SQLite integrity and check that administrator login and uploaded datasets work before using the restored volume. Model changes written under `/app/ml` require a separate backup before replacing the container.

For a stateful installation on a free plan, investigate an Oracle Always Free VM with block storage. Check capacity, architecture compatibility, transfer allowances, and idle reclamation before relying on it. Render's free Docker service is suitable for an ephemeral demo. It has 512 MB RAM, sleeps after inactivity, and does not offer a persistent disk on the free plan. See [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [Render free services](https://render.com/docs/free), and [Render pricing](https://render.com/pricing).

### Release plan

For a future disposable public portfolio demo, use the production environment with demo accounts disabled, providers disabled, and no bootstrap administrator credentials. Use fresh demo-only storage and let visitors access the guest workflow. Put HTTPS in front of the API and use `/api/ready` for readiness. Render fits an ephemeral preview. For persistent users and uploads, use a VM with a durable volume and keep the application on loopback behind the HTTPS reverse proxy. The unresolved Pillow advisory blocks opening either configuration to public traffic.

The equivalent loopback HTTP comparison used 3,000 warm Overview requests per image and worker count, with the same client and Docker host. CPU and memory are observed maxima from Docker stats samples.

| Image | Workers | Requests/s | Median / p95 (ms) | CPU / memory |
|---|---:|---:|---:|---:|
| Phase 6 | 1 | 309.87 | 3.076 / 4.370 | 89.91% / 175.8 MiB |
| Phase 7A | 1 | 248.19 | 3.828 / 5.755 | 57.85% / 153.9 MiB |
| Phase 6 | 8 | 412.45 | 19.090 / 26.733 | 120.93% / 177.1 MiB |
| Phase 7A | 8 | 357.53 | 20.499 / 37.788 | 112.40% / 154.9 MiB |

The candidate used less memory but was slower. The 154.9 MiB Overview peak fits within Render's documented 512 MB free memory limit for this workload. Training, weather traffic and other mixed workloads were outside this measurement. Render free disk is ephemeral and does not preserve the database or uploads. OCI Always Free compute with block storage is a better match for persistence, subject to home-region availability, idle reclamation and architecture validation. See [Render limits](https://render.com/docs/free), [Render pricing](https://render.com/pricing), and [OCI quotas](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).

Chromium measured 15 requests through initial map display at both 1440px and 390px. Compression on the static mount reduced resource transfer from 3,672,926 to 938,928 bytes, including `geo.js` from 2,983,624 to 760,413 bytes. Individual navigation times varied, so the evidence supports a transfer-size improvement only. The HTTP workload above preceded the static compression change and calls an API route outside the static mount.

The local Phase 7A image comparison used Docker Desktop with a Linux backend. Each HTTP sample used a fresh curl process against loopback. The table reports 15 sequential samples per route and one idle Docker stats sample per image.

| Measurement | Baseline | Candidate |
|---|---:|---:|
| Build wall time | 235.31 s (cold) | 6.27 s (cached dependencies) |
| Image size reported by Docker | 1,151,894,579 bytes | 1,040,142,352 bytes |
| Time from Docker run to HTTP readiness | 11.45 s | 3.12 s |
| Homepage HTTP median / p95 | 6.21 / 9.07 ms | 6.17 / 8.57 ms |
| Overview API median / p95 | 5.19 / 14.62 ms | 8.37 / 33.12 ms |
| Idle CPU and memory | 0.20%, 155.5 MiB | 0.18%, 154.5 MiB |

Both images reached Docker healthy status after restart. Each retained an upload directory marker and passed SQLite integrity checking after restart. A separate drill replaced the container, opened the original volume, backed up the database with SQLite's backup API, and started another container against the restored database in a fresh volume. The persisted test row and integrity check passed after restore. The startup samples include host and Docker overhead. The HTTP measurements cover transfer time only and do not measure browser rendering.

Docker probes `/api/ready`, which opens the existing database in read-only mode and checks the forecast artifacts. `/api/health` continues to report release metadata.

Phase 7A.1 verified that a CSV uploaded through the authenticated admin API and its database record survived full container replacement on the same volume.

The Windows Overview handler profile showed 1,000 registry reads in 500 calls before optimization and 500 afterward. Three warm runs of 1,000 calls per workload measured the following ranges. These measurements omit HTTP, serialization and middleware. They do not establish the cause of the earlier Docker HTTP latency difference.

| Workers | Version | Calls/s | Median (ms) | p95 (ms) |
|---:|---|---:|---:|---:|
| 1 | Before | 1,030–1,099 | 0.831–0.879 | 1.183–1.370 |
| 1 | After | 2,005–2,211 | 0.400–0.448 | 0.568–0.650 |
| 8 | Before | 1,185–1,562 | 4.946–5.553 | 6.730–7.908 |
| 8 | After | 2,175–2,944 | 2.570–2.913 | 3.747–4.347 |

Use `v2.1.0` as the proposed release version after Phase 7A acceptance. Verify the version is unused before tagging. Base the release on the stable merge commit after its CI passes. Include tested startup instructions, the changelog, image and benchmark results, data and model versions, screenshots, and known limitations. Verify any downloadable demo archive and publish its SHA-256 checksum with the release notes.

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
