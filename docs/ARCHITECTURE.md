# RoadLens — Architecture

## 1. Current architecture (branch `feature/roadlens-2.0`)

```
files/*.csv (source data, unchanged)
   │
   ▼
data/raw/ (snapshot with SHA-256 hashes)        data_pipeline/  ──► data/processed/, data/metadata/, docs/DATA_QUALITY_REPORT.md
   │
   ▼
ml/  (preprocessing, features, train, evaluate, predict, explain, registry)
   ├── ml/artifacts/  registry.json, deployed.json, metrics.json, lasso-2023-2024.joblib
   └── ml/reports/MODEL_EVALUATION.md
   │
   ├──► raw/build_site_data.py ──► files/roadlens-site/{data.js, geo.js, downloads/*}
   │
   ▼
backend/  FastAPI (serves files/roadlens-site at /, API at /api/*, replaces /site-config.js)
   │
   ├── SQLite (users, sessions, audit_log, notices, dataset_uploads, jobs)
   ├── routers: public, auth, admin
   └── services: data (CSV readers), model_service (ml inference), assistant_tools (allowlisted analysis), assistant (context and citations), llm (optional evidence-grounded summaries), reports (JSON/HTML/PDF)
```

Two run modes, same frontend files:

| | Offline demonstration | Backend mode |
|---|---|---|
| How | static server or zip, `site-config.js` as shipped | `uvicorn backend.main:app` |
| Mode flag | `ROADLENS_API_MODE=false`, `ROADLENS_DEMO_MODE=true` | backend-generated `/site-config.js`: API on, demo off |
| Sign-in / accounts / notice / audit | browser `localStorage` (demo only) | server sessions, SQLite, CSRF, audit |
| Analytics, predict, explain, simulate, assistant, reports | computed in browser from `data.js` | available via `/api/*`; the public pages still use `data.js` (same artifacts, values agree) |

## 2. Components

### Frontend (`files/roadlens-site/`)
- `index.html`, `style.css` — shell, theme (dark / light / system), responsive layout.
- `app.js` — navigation, sign-in (demo or API), map, predictions, analytics, admin (demo or API).
- `pages.js` — comparison, risk, XAI, what-if, ML lab, assistant, explorer, reports, research, settings.
- `api.js` — fetch wrapper for backend mode; `site-config.js` — mode flags.
- `data.js` (generated), `geo.js` (30 district polygons), `assets/` (Leaflet vendor, logos), `downloads/`.

### Data pipeline (`data_pipeline/`)
- `schema.py` — expected columns and units for 8 tables.
- `validate.py` — schema, duplicates, missing values, numeric, temporal, sum consistency (fatal + non-fatal = total). Reads `data/raw/` first, then `files/`.
- `features.py` — long-format features 2023–2024 + processed feature CSV.
- `metadata.py` — `sources.json`, `dataset_versions.json` (row counts, columns, SHA-256 of raw files).
- `quality.py` — builds `quality_report.json` and `docs/DATA_QUALITY_REPORT.md`.
- Run: `python -m data_pipeline` (`scripts/run_pipeline.py --all` also trains and rebuilds site data).

### ML package (`ml/`)
- `config/config.json` — seeds, model list, features, validation settings, preprocessing choice.
- `preprocessing.py`, `features.py` — lag-1 pairs; missing inputs dropped, never filled; same-year features excluded.
- `train.py` — fits and evaluates in two tracks:
  - chronological rolling-origin on the 2 inputs available in all years (`total_crashes`, `killed`): train 2021→2022, test 2022→2023; train 2021–2022→2023, test 2023→2024; average MAE and last-year MAE;
  - leave-one-out 2023→2024 on 5 inputs for comparison with earlier results.
  - Writes artifacts, metrics, registry, `MODEL_EVALUATION.md`. Selected forecast model by chronological MAE; baseline wins.
- `evaluate.py` — metric formulas (MAE, RMSE, R², MdAPE, WAPE, bias) shared with tests.
- `predict.py` — `run_deployed_model()` used by `raw/build_site_data.py` and the backend (preferred baseline + Lasso backtest + Lasso forecast).
- `explain.py` — exact linear decomposition of the Lasso model.
- `model_registry.py` — artifact registry, history, explicit activate, no auto-activation on register.
- Limits: XGBoost / LightGBM / CatBoost / ARIMA were not installed — with 38 units and at most 4 transitions they are not justified. Poisson (statsmodels GLM) and Negative Binomial (statsmodels GLM NB2) were evaluated and are far worse than the baseline; NB is recorded as failed in the LOO track.

### Backend (`backend/`)
- `main.py` — app factory, middleware (security headers, optional CORS, upload size, error handling), static site, `/site-config.js`, `/api/*` routers; `create_app()` for tests. `app = create_app()` for uvicorn.
- `config.py` — env-driven settings (`ROADLENS_*`).
- `security.py` — scrypt hashing, token helpers, in-memory sliding-window rate limiter, CSRF token generation.
- `db.py` — stdlib `sqlite3`, schema creation and demo seeding (only when `ROADLENS_DEMO_MODE=1` and not production).
- `deps.py` — cookie session lookup, CSRF check, admin guard.
- `schemas.py` — Pydantic request/response validation (What-If rules, assistant question length, admin inputs).
- `services/` — `data.py` (CSV readers, map aggregation), `model_service.py` (predict/explain/simulate via `ml`), `assistant_tools.py` (allowlisted deterministic analytical operations), `assistant.py` (context, citations, versions and provider fallback), `llm.py` (optional Gemini/OpenAI evidence-grounded explanation summaries), `reports.py` (JSON/HTML/PDF).
- `routers/` — `public.py`, `auth.py`, `admin.py`.
- `create_admin.py` — CLI admin provisioning.
- Endpoint contract: [API.md](API.md). No SQLAlchemy: the few tables use parameterised sqlite3 SQL. SQLite is the local store; PostgreSQL is a future step for multi-instance production.

### Assistant and optional providers

The Assistant computes its factual answer before any provider call. It passes a bounded object containing intent, verified answer, period, source, tool data and chart to the optional provider. The raw user question, conversation history, credentials and database access are not included. The provider can return short explanatory text plus the fixed evidence reference `R1`; the API rejects additional numeric values, unexpected response keys, extra references, oversized output and malformed JSON. The deterministic answer and source citation stay in the response regardless of provider output. Provider errors leave offline and backend answers usable. See [Assistant design and limitations](ASSISTANT.md).

### Tests (`tests/`)
- pytest: data pipeline, ML, API + auth + admin. Optional Playwright script: `tests/browser/acceptance.mjs`.

## 3. Deployment shape

- Local: static server (demo) or `uvicorn backend.main:app --port 3000` (backend).
- Container: see `Dockerfile` and `docker-compose.yml` (SQLite + uploads in a volume, non-root user, health check).
- Production reference: uvicorn on localhost behind a TLS reverse proxy, `ROADLENS_ENV=production`, `ROADLENS_DEMO_MODE=0`, `ROADLENS_COOKIE_SECURE=1`. See [DEPLOYMENT.md](DEPLOYMENT.md) and [SECURITY.md](SECURITY.md).

## 4. Deliberately deferred

- React/TypeScript migration or a build step (no maintainability need yet; plain modules work).
- PostgreSQL/PostGIS (queries are small; SQLite is enough for single-instance use; no spatial SQL is needed).
- Moving public chart pages to API fetches (they work offline from the generated `data.js`; auth and admin already use the API).
- External adapters (weather, traffic, population, vehicles, OSM road joins) — design in [EXTERNAL_INTEGRATIONS.md](EXTERNAL_INTEGRATIONS.md).
- Severity classification — dataset not available; [SEVERITY_CLASSIFICATION.md](SEVERITY_CLASSIFICATION.md).
- 3D maps and route-level analysis — no road-segment data.

## 5. Migration rules kept

- The static site stayed working at every step; offline demo mode is unchanged.
- Backend mode is additive: the same files, one extra mode flag.
- No paid service, no public deploy, no framework migration.

## Phase 5: separate research boundary

`ml/severity/` validates and evaluates GB STATS19 scene-context severity classifiers. Its artifact/report folder is separate from the count registry. `ml/research/` contains the lag-feature count experiment and non-causal GB context association report. Optional training dependencies are isolated in `requirements-research.lock.txt`; backend runtime serves only the frozen JSON evidence and does not load the GB joblib model or fit models.

`backend/services/research.py` derives a shared research version from all evidence artifacts. `raw/build_research_data.py` publishes the same payload for offline use. Severity Research, the ML Lab, Assistant and reports use that evidence; a version mismatch fails explicitly. No collision-level British data is joined to Karnataka aggregates, and no weather/population variables are injected into existing forecast features.
