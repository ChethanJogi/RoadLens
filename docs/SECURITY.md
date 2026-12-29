# RoadLens — Security

Status as of this branch (`feature/roadlens-2.0`). Two modes exist and they have different security levels.

## 1. Offline demonstration mode (static download / `python -m http.server`)

- The site reads `site-config.js` → `ROADLENS_API_MODE=false`, `ROADLENS_DEMO_MODE=true`.
- Sign-in, accounts, notices and the activity log live in browser `localStorage` (`roadlens_*_v1`). Passwords are plain text there. **This mode is for local demonstration only. Do not put demo-mode files on a public host.**
- Demo accounts shown in the login box: `user@roadlens.in / user123`, `admin@roadlens.in / admin123`. They are seeded only when `ROADLENS_DEMO_MODE !== false`.
- No personal data is collected. All data is public aggregate statistics.

## 2. Backend mode (FastAPI, `backend.main:app`)

Run with `ROADLENS_DEMO_MODE=0` and `ROADLENS_ENV=production` for real use. The backend serves the same static site at `/` and replaces `/site-config.js` with `ROADLENS_API_MODE=true`, `ROADLENS_DEMO_MODE=false`. The frontend then hides demo accounts and uses the server for sign-in, accounts, notices and the audit log.

### Implemented controls (verified by tests in `tests/test_api.py`)

| Control | Implementation |
|---|---|
| Password storage | scrypt (`n=2^14, r=8, p=1`, 16-byte salt, 32-byte key) in `backend/security.py`; stored as `scrypt$...`; never plain text, never logged. |
| Password comparison | `hmac.compare_digest`. |
| Session tokens | 32 random bytes from `secrets.token_urlsafe`; only the SHA-256 hash is stored in SQLite (`sessions.token_hash`). |
| Session cookie | `roadlens_session`, `HttpOnly`, `SameSite=Strict`, `Path=/`, `Secure` when `ROADLENS_COOKIE_SECURE=1` (default in production). Expires after `ROADLENS_SESSION_HOURS` (default 8). Logout deletes the server row. |
| Server-side authorization | `deps.current_user` / `deps.admin_user`; role and `is_active` are read from the database on every request. Admin routes return 401/403 without a valid admin session. |
| CSRF | Per-session random token returned by `/api/auth/login` and `/api/auth/me`; every mutating admin request must send it in `X-CSRF-Token`. Missing or wrong token → 403. |
| Rate limiting | Sliding window in memory: login per IP and per IP+email (`ROADLENS_LOGIN_MAX_ATTEMPTS`, default 8 per 300 s, 429 with `Retry-After`); 60 requests/min for predict/explain/simulate/reports, 30/min for the assistant. |
| Audit log | Server table `audit_log`: logins, failed logins, logouts, user changes, notices, dataset uploads, training requests, model promotion/rollback. Failed logins are committed (fixed during testing). Administrators can read it; there is no clear endpoint. |
| Demo credentials isolation | Demo accounts are seeded only when `ROADLENS_DEMO_MODE=1` and never in production mode. Provision a real admin with `python3 -m backend.create_admin` or `ROADLENS_ADMIN_EMAIL` / `ROADLENS_ADMIN_PASSWORD`. |
| Lock-out protection | An admin cannot remove their own admin role or account, and the last active admin cannot be removed or demoted. |
| Session invalidation | Role change, deactivation or password reset deletes that user's sessions. All sessions are deleted when an admin password is reset from the CLI. |
| Upload validation | Admin dataset uploads: `.csv` extension only, 5 MB limit, UTF-8 text required, HTML pages rejected (challenge pages from failed downloads), header must be non-empty without duplicates, consistent column count, at most 200,000 rows. Uploaded files are stored for review and **never** change the active model or site data. |
| Input validation | Pydantic schemas for every request body; What-If inputs checked server-side (integers ≥ 0, finite, fatal + non-fatal = total, range warnings). |
| Security headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`, `Cache-Control: no-store` and a restrictive `Content-Security-Policy` on `/api/*`; HSTS in production. |
| CORS | Off by default (same-origin only). Optional allow-list via `ROADLENS_CORS_ORIGINS`. |
| Error handling | Consistent `{"ok": false, "error": ...}` body; unexpected exceptions return a generic 500 without stack traces. |
| Output escaping | The site escapes all dynamic text with `esc()`; HTML/PDF reports escape values. CSV exports neutralise leading `= + - @ TAB CR` (formula injection guard). |
| API keys | None in the repository. Optional LLM keys come only from environment variables and are never sent to the browser. |
| SQL injection | All queries use SQLite parameters (`?` placeholders). No user string is interpolated into SQL. |
| Secrets | `.env` is git-ignored; `.env.example` has empty placeholders. |

### Residual risks and limits (honest list)

1. **Rate limiter is in-process memory.** With several uvicorn workers or replicas, each worker has its own counters. Use a reverse-proxy limit (nginx `limit_req`, Cloudflare) or a shared store for production scale.
2. **SQLite** is fine for a single-instance deployment or a small lab; use PostgreSQL for concurrent production traffic. No data migration layer exists yet.
3. **No email verification or password reset flow.** Admins create accounts and can set a new password. A self-service reset needs an email provider (not added).
4. **No MFA.**
5. **Static site pages still compute predictions, explanations, What-If scenarios and assistant answers locally** from `data.js`. The API is authoritative for sign-in, admin and server-side predict/explain/simulate/assistant/reports, but the public chart pages do not call it yet. The numbers are built from the same `ml/` artifacts, so they agree (checked in tests).
6. **Dependency versions** were not audited with `pip-audit` in this environment; run `pip-audit -r requirements.txt` in your own environment and in CI when possible.
7. **HTTPS** must be terminated by a reverse proxy (or platform) in front of uvicorn. `ROADLENS_COOKIE_SECURE=1` assumes HTTPS.
8. **Demo mode on a public host** would expose the demo accounts. Never set `ROADLENS_DEMO_MODE=1` on a public server.
9. **Uploaded datasets** are validated structurally, not semantically. Review before any manual use.
10. **Optional LLM assistant** sends the user's question and the already-computed deterministic answer to the provider. No raw database access or tools are given to the model. Prompt injection is mitigated by design (fixed intents, verified numbers only); it is not formally proven.
11. **Map tiles** are loaded from Esri and require internet; no user data is sent to the tile server beyond normal web requests.

### Deployment checklist

- [ ] `ROADLENS_ENV=production`, `ROADLENS_DEMO_MODE=0`, `ROADLENS_COOKIE_SECURE=1`
- [ ] Admin created with `python3 -m backend.create_admin` and a strong password (≥ 12 characters recommended)
- [ ] HTTPS reverse proxy in front of uvicorn; port 8000 not exposed directly
- [ ] Persistent volume for `ROADLENS_DB_PATH` and `ROADLENS_UPLOADS_DIR`; backups enabled
- [ ] CORS list empty unless a separate frontend origin is used
- [ ] Proxy rate limits configured
- [ ] `.env` not committed; secrets only in environment variables
- [ ] Run `python -m pytest` before deployment
## Phase 7A dependency release gate

The isolated `pip-audit` check of `requirements.lock.txt` found CVE-2026-137940 in Pillow 13.0.0. Matplotlib and ReportLab require Pillow through package metadata. Removing the lock entry would leave Pillow as a resolved dependency and compromise reproducibility. The [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) lists 13.1.0 as patched. The [PyPI version endpoint](https://pypi.org/pypi/Pillow/13.1.0/json) returned HTTP 404 during verification.

RoadLens accepts CSV uploads and has no application call to Pillow ImageMath. The advisory concerns a specific ImageMath operation on integer image data. Keep user image processing out of these endpoints. Leave the advisory visible and hold the stable release until a supported fix is available and passes the lockfile audit and regressions.

Production container request logs use JSON with a route template, method, status and duration. They omit URL queries, header values, request bodies and client identifiers. Review reverse proxy and server exception logs separately.
