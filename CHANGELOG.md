# Changelog

## Unreleased

- Limit authenticated administrative writes per account and compress server-delivered static assets.

- Bound API request bodies before JSON and multipart parsing, with a separate allowance for CSV uploads.
- Use a database and forecast artifact readiness probe for Docker health checks.

- Bind Docker Compose to loopback and enable secure cookies by default.
- Provide a separate local demo override and exclude development files from the runtime image.

## Phase 6 Assistant reliability and verified summaries

- Rejected unsupported places before answering analytics; applied explicit historical date ranges and separated recorded counts from the sole untested 2025 forecast target.
- Added regression coverage for unsupported geography, year filters, historical-versus-forecast wording, unsupported forecast horizons and offline behavior.
- Replaced provider style selection with optional evidence-grounded explanation summaries. The backend sends only deterministic tool results, keeps provider credentials server-side, requires the response to cite the supplied evidence reference and rejects new numeric values/citations. Provider failures retain the deterministic answer. No real provider calls are part of QA.
- Added a mobile navigation drawer, reduced initial Assistant suggestions, allowed the full conversation to flow with mobile page scrolling and updated accurate provider/possible-cost copy.
- Added Assistant dark/light/mobile screenshots and updated the public README. The regenerated static download is a local ignored artifact and is not committed.
- Made validation paths portable across Windows drives and made CSV source hashes canonical across CRLF/LF checkouts.

## Targeted maintenance

- Isolated Swagger UI’s CSP to `/api/docs` and pinned the CDN scripts and styles with integrity checks.
- Made data-only pipeline artifacts reproducible using stable paths and LF line endings without run timestamps. Validation reads the active datasets before falling back to snapshots.
- Added a Python 3.12 dependency lock and a clean, reproducible source ZIP exporter.

## Final refinement and QA

- Improved keyboard navigation, chart preview focus, scrollable tables and light-theme text contrast. Batched map heat redraws and reused API aggregates and Explorer filter results.
- Added direct server PDF downloads and contextual Assistant follow-ups with retry feedback.
- Added station CSV staging checks and an administrator workflow for dataset review and explicit model actions. Recovered abandoned training jobs on restart and required CSRF for server sign-out.

## Backend study views and station map usability

- Backed Predictions, Explainable AI, What-If, report previews and Dataset Explorer with FastAPI. Added version checks and kept offline renderers.
- Shared the primary district and compatible year filters across views. Added zoom-based station clustering and kept historical district playback on a fixed scale.
- Added server-side dataset validation and training-job status to the administrator panel. Serialized model management against background training and made registry replacement atomic.
- Added grounded historical district and station-ranking answers. API validation errors omit submitted field values.

## Final upgrade audit and verification

- Connected the overview analytics and Assistant to FastAPI in backend mode. The static site retains its bundled analytics and deterministic Assistant.
- Added district crash history playback and yearly choropleth selection on a fixed scale. Historical district API rows preserve missing counts as `null`.
- Corrected Lasso explanation periods and restricted registry operations to the model that serves the preferred forecast.
- Restricted built-in demo accounts and sessions to development demo mode, including when a database is reused.
- Enabled rebuilding against the shipped district geometry and chart assets. Rebuilt the static download and added Windows and browser jobs to CI.

## RoadLens 2.0 — final engineering, ML and production upgrade (branch `feature/roadlens-2.0`)

### Added

- **Data pipeline** (`data_pipeline/`): schema definitions, validation (schema, duplicates, missing values, numeric, temporal, sum consistency), leakage-safe lag features, source registry, dataset versions, file hashes, JSON + Markdown quality reports. `data/raw/` snapshot, `data/processed/`, `data/metadata/`.
- **Reproducible ML package** (`ml/`): `config/config.json`, `preprocessing.py`, `features.py`, `train.py`, `evaluate.py`, `predict.py`, `explain.py`, `model_registry.py`, `artifacts/` (model joblib, `deployed.json`, `metrics.json`, `registry.json`), `reports/MODEL_EVALUATION.md`.
  - Models evaluated: naive previous-year baseline, historical mean, per-unit linear trend, Linear, Ridge, Lasso, Poisson, Negative Binomial, Random Forest, Gradient Boosting (LOO on 5 inputs; chronological rolling-origin on the 2 inputs present in all years).
  - Metrics: MAE, RMSE, R², MdAPE, WAPE, bias, year-wise folds, district errors. Zero-count handling documented.
  - Selection by chronological test MAE: no trained model beats the baseline, so the **preferred forecast is the previous-year baseline**. Lasso stays the best trained model and explanation model.
  - Registry with explicit promote/rollback and history; training never replaces the active model.
- **Previously missing accuracy terms**: WAPE and bias columns in `files/model_comparison_results.csv`; 2025 forecast columns in `files/model_predictions_2024.csv`; new explorer columns.
- **FastAPI backend** (`backend/`): health, datasets, quality, analytics (overview/trends/districts), maps (districts/stations), models, metrics, predict, explain, simulate (strict validation), assistant (deterministic + optional LLM rephrasing), reports (JSON/HTML/PDF), auth (login/logout/me), admin (users, audit, notice, dataset upload+validation, training jobs, model promote/rollback, health). Serves the static site and replaces `/site-config.js` for API mode.
- **Secure authentication and admin**: scrypt password hashes, hashed session tokens in SQLite, HttpOnly SameSite=Strict cookies, CSRF tokens for admin mutations, server-side RBAC, rate limiting, committed audit log (including failed logins), demo accounts only with `ROADLENS_DEMO_MODE=1`, CLI admin provisioning (`python -m backend.create_admin`).
- **Frontend API mode** (`api.js`, `site-config.js`, app.js): server sign-in, server admin (users, notices, audit) and server notice when served by the backend; offline demo mode stays explicit and unchanged for the static download.
- **Tests**: 27 pytest tests for data pipeline, ML, API, auth, RBAC, CSRF, rate limiting, uploads, training jobs and registry; optional Playwright acceptance script in `tests/browser/`.
- **DevOps and docs**: `requirements.txt`, `.env.example`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, GitHub Actions CI, `scripts/setup_windows.ps1`, `AGENTS.md`, `LICENSE`, `pytest.ini`, `docs/SECURITY.md`, `docs/API.md`, `docs/DEPLOYMENT.md`, `docs/TESTING.md`, `docs/EXTERNAL_INTEGRATIONS.md`, `docs/SEVERITY_CLASSIFICATION.md`.

### Fixed

- ML Lab residual bin label: negative error (`predicted − actual`) now reads "under-predicted" (was mislabeled "over-predicted"); positive bins are labelled over-predicted.
- ML Lab median absolute error now uses the standard median (average of the two middle values for even counts; 38 units → 47.9).
- What-If Simulator: strict validation (required, finite, whole numbers ≥ 0, unrealistic values rejected, fatal + non-fatal = total crashes). No scenario is calculated while validation fails. Zero-weight inputs are dimmed and marked "no model effect". A warning appears when a value is outside the 2023 training range.
- Forecasting period: every page labels latest data year (2024), forecast target (2025, untested) and the preferred baseline forecast vs the Lasso research forecast.
- CSV export: cells starting with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'` (spreadsheet formula injection guard).
- Data quality: 2020–2022 rows have only total crashes and people killed; chronological training uses those two inputs and the reports state the limit.
- Failed-login audit entries were rolled back with the request; now committed before the 401 response is raised.
- `ml/artifacts/metrics.json` no longer contains `NaN` (non-JSON values become `null`).
- What-If field highlighting: valid inputs were marked invalid because of a faulty `sumBad` condition. Now a field is marked only for its own error, and a total mismatch marks only total crashes, fatal crashes and non-fatal crashes. Valid scenarios show no red fields.
- `python3 -m ml.train` now writes the `pred_lasso_forecast_2025` and `pred_preferred_forecast_2025` columns into `files/model_predictions_2024.csv`, so a retrain keeps the columns the backend and data checks expect.

### Changed

- The 2025 forecast shown as "Forecast 2025" is the preferred previous-year baseline (total 43,062). The Lasso research forecast (42,699; Bengaluru City 4,619) is shown next to it and used by explanations and the What-If Simulator.
- Risk and backtest remain Lasso leave-one-out; "best trained model" wording replaces "deployed model" where the baseline is preferred.
- ML Lab adds the chronological rolling-origin table and notes that leave-one-out is not proof of future performance.

### Not changed

- Existing datasets and raw source files (a snapshot copy was added in `data/raw/`).
- Existing working pages, map layers, charts and offline demonstration mode.
- No push, no public deployment, no paid services.

## RoadLens 2.0 — Phase 0 and Phase 1 (branch `feature/roadlens-2.0`)

### Added

- Documentation set: `docs/PROJECT_AUDIT.md`, `ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `DATA_DICTIONARY.md`, `KNOWN_LIMITATIONS.md`.
- `raw/data_quality.py` with checks and `docs/DATA_QUALITY_REPORT.md` output.
- New working pages in the site: District Comparison, Risk & Hotspots, Explainable AI, What-If Simulator, ML Intelligence Lab, RoadLens Assistant, Dataset Explorer, Research & Methodology, Settings.
- Printable reports (Karnataka, Bengaluru, comparison, trend, model evaluation, prediction explanation, dataset quality) with print-only CSS.
- Explorer tables in `data.js` with `model.alpha`, `model.version` and `model.train` metadata.
- Grouped navigation: Workspace / AI & Machine Learning / Data & Research / System.
- Theme option "System" (follows the device setting) in Settings.
- README, CHANGELOG, `.gitignore`.

### Changed

- Product name is **RoadLens** everywhere; tagline "Predict. Visualize. Prevent."; developer credit added on the sign-in card.
- Top-10 fatal station layer renamed from "blackspots" to "Top 10 stations by fatal crashes"; tooltip says it is not an official road blackspot list.
- Heat layer period is labelled on the map (district 2024 at state view, station 2018–2022 at city zoom; do not compare directly).
- Error range is labelled as a descriptive error band, not a confidence interval.
- Explanation panel shows the model version and full-model vs leave-one-out provenance.
- Data quality: `Kalaburagi city` zero-count name variant found in the feature file; reported, source data left unchanged.

### Not changed

- Model results (Lasso R² 0.98, MAE 79.2; baseline MAE 62.4 stays best).
- Existing datasets, map layers, demo accounts and working features.

## 2026-12-28 ? Weather intelligence

- Added backend-cached Open-Meteo district weather and a Weather & Traffic page with map layers, current metrics, seven-day forecast and recent model history.
- Added attribution, timestamps, unavailable/offline/error states and production opt-in.
- Retained accident models unchanged; live congestion and long-term historical archives remain unavailable.
- Reconciled current 36-test collection and added three weather adapter tests; 39 Python tests passed.

## 2026-12-28 - Repository renamed to RoadLens

- Renamed the existing GitHub repository to ChethanJogi/RoadLens while preserving repository identity, history and public visibility.
- Updated the local origin URL, README clone/setup commands and documentation references.
- Set the repository description and eight project topics.
- No application functionality or public deployment changes.

## Phase 5 - Local develop research

- Acquired and profiled official GB STATS19 2023-2025 collision records; pinned sources and hashes, while recording blocked newer KSP/BTP acquisitions.
- Evaluated Decision Tree, Random Forest, Extra Trees, XGBoost and CatBoost with chronological splits and class-imbalance handling. Kept prediction serving disabled because of weak minority-class performance and lack of Karnataka validation.
- Added separate severity evidence, confusion matrices, validation permutation importance, read-only API, Severity Research page, ML Lab summary, grounded Assistant answers and reports/PDFs with synchronized offline evidence.
- Evaluated new temporal lag features for count forecasting; retained the baseline after the new candidates lost on the held-out test.
- Added population denominator compatibility gates, documented missing local historical weather/exposure data, and preserved all existing count datasets/model artifacts.
