# AGENTS.md — notes for coding agents working on RoadLens

## What this repository is

RoadLens: "Traffic Accident Prediction and Analysis Using Machine Learning and Data Visualization" (student research project by Chethan G Jogi). Product name: **RoadLens**. Tagline: "Predict. Visualize. Prevent." Coverage: Karnataka and Bengaluru, India.

Layers:

| Layer | Path | Notes |
|---|---|---|
| Static frontend | `files/roadlens-site/` | Plain HTML/CSS/JS + Leaflet. No build step. `index.html`, `app.js` (shell, map, auth), `pages.js` (2.0 pages), `api.js` (backend client), `site-config.js` (demo/API mode flag), generated `data.js` and `geo.js`. |
| Source data | `files/*.csv`, snapshot in `data/raw/` | Never edit source CSVs by hand. Missing values stay blank. |
| Data pipeline | `data_pipeline/` | Validation, processed features, metadata, quality report. |
| ML package | `ml/` | Reproducible training, evaluation, prediction, explanation, registry, artifacts, reports. |
| Backend | `backend/` | FastAPI app: public analytics, predict/explain/simulate, assistant, reports, secure auth, admin. |
| Tests | `tests/` | pytest for data, ML, API, auth, admin. Browser acceptance script in `tests/browser/`. |
| Docs | `docs/` | Audit, architecture, roadmap, data dictionary, quality, limitations, security, API, deployment, testing. |

## Rules (non-negotiable)

- No fake data, fake predictions, fake accuracy, fake live traffic, or invented blackspots.
- R² is not accuracy. The previous-year baseline beats every trained model and is the **preferred forecast**. Do not hide this.
- Error bands are descriptive ± RMSE, not confidence intervals.
- Same-year cause/junction/vehicle features are analysis only, never model inputs.
- Heat layer mixes periods (district 2024 vs station 2018–2022); always label it.
- Top-10 fatal stations are not official roadspots/blackspots.
- Never commit secrets, plaintext passwords, `.env` or real personal data. Demo accounts only exist with `ROADLENS_DEMO_MODE=1`.
- Do not force-push, do not push/publish/deploy without explicit approval.
- Preserve existing data files, history and working features. Extend, do not rewrite the frontend.

## Common commands

```bash
python -m data_pipeline        # validate data, features, metadata, quality report
python -m ml.train             # evaluate models (~2 min), artifacts, registry, ml/reports/MODEL_EVALUATION.md
python scripts/run_pipeline.py # data_pipeline + ml.train + raw/build_site_data.py
python -m pytest               # automated tests
node --check files/roadlens-site/app.js   # also pages.js, api.js, data.js, geo.js
```

Run the site:

```bash
# static offline demo mode (browser-only demo accounts)
cd files/roadlens-site && python -m http.server 3000
# backend mode (server sessions, admin, API), demo accounts only if flag is 1
ROADLENS_DEMO_MODE=1 python -m uvicorn backend.main:app --port 3000
```

After editing frontend files, bump the `?v=` query in `index.html`, and rebuild the download zip:
`cd files/roadlens-site && zip -rq ../roadlens-site.zip . -x '.*'`.

## Frontend conventions

- New 2.0 page logic goes in `pages.js` via `window.RoadLensPages.init(api)`. Do not grow `app.js` unless needed for the shell.
- Escape all dynamic text with `esc()`.
- API mode is detected from `window.ROADLENS_API_MODE` (set by `site-config.js`; the backend replaces `/site-config.js`). In API mode sign-in, accounts and audit use the backend; otherwise browser-only demo auth is used.
- Overview analytics require a matching data version before replacing the bundled numbers. The Assistant uses FastAPI in API mode and the bundled query logic in offline mode.
- CSV exports prefix cells that start with `= + - @` with `'` to block spreadsheet formula injection.

## Backend conventions

- `backend/config.py` reads env vars on every access (tests change env at runtime).
- Sessions: random token in an HttpOnly SameSite=Strict cookie; only SHA-256(token) stored in SQLite. CSRF token per session; mutating admin routes require `X-CSRF-Token`.
- Passwords: scrypt hashes (`backend/security.py`). Never store or log plaintext.
- Errors: `{"ok": false, "error": "...", "details"?: ...}`.
- Training jobs run in a background thread and never change the active model; promotion/rollback are explicit admin actions recorded in the registry history.
- Only the previous-year baseline currently has published preferred forecasts. Register research candidates for comparison and require served forecast outputs before enabling their promotion.
- Production disables backend demo mode, including access through existing built-in demo sessions.

## Data facts to keep consistent

- 38 district/unit rows × 5 years (2020–2024); 44 Bengaluru stations × 5 years (2018–2022); features 2023–2024 only.
- 2020–2022 rows only have `total_crashes` and `killed`.
- 2024: 43,062 crashes, 11,616 fatal crashes, 12,390 killed, 52,591 injured, 31,446 non-fatal.
- Preferred 2025 forecast total: 43,062 (same as 2024). Lasso research forecast: 42,699.
- 2024 LOO: baseline MAE 62.37 / RMSE 86.98 / MdAPE 4.86%; Lasso MAE 79.19 / RMSE 125.2 / R² 0.98.
- Active forecast model: `naive-last-year`. Explanation model: `lasso-2023-2024` (only `total_crashes` has a non-zero coefficient).

## Publication baseline

Git must resolve its top-level to this RoadLens folder before any operation; do not operate on the parent Windows profile repository. Main continues the existing remote history without importing legacy source. Generated ZIPs, QA folders and the unverified incident JPEGs are excluded. Retain THIRD_PARTY_NOTICES.md and original SVG popup illustrations. Use the committed Python lockfile for installation. Publish only after reviewing staged paths and running regressions; do not enable paid providers during QA.

## Phase 5 development rules

Continue on `develop`; `main` is the stable published baseline. Commit verified milestones locally. Do not push develop, merge main or deploy without approval. Never mix the separate GB STATS19 corpus with Karnataka counts. Severity evidence is evaluation-only and POST /api/severity/predict stays disabled until an explicitly reviewed, suitable model and target-domain validation exist. Keep research artifacts out of the count-model registry. Optional extras are pinned in requirements-research.lock.txt; routine startup/tests must not refit models or download datasets. Refresh research-data.js through raw/build_research_data.py after artifact changes.
