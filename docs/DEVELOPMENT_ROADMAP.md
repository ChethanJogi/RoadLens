# RoadLens — Development Roadmap

Status key: done / partial / not started. "Done" means implemented and checked (see `docs/TESTING.md`).

## Phase 6 continuation — Assistant and publication reliability

- Assistant analytical tools are allowlisted and deterministic. Unsupported locations never inherit the Karnataka aggregate; historical ranges are filtered to available years; recorded totals (2020–2024) and the one untested 2025 forecast target have separate responses.
- Optional OpenAI/Gemini explanation summaries receive only the validated tool result and fixed evidence reference `R1`. They cannot choose tools, query a dataset or supply citations; output with ungrounded numeric values or altered references falls back to deterministic text. Providers remain disabled by default and may incur charges when explicitly enabled.
- Offline mode retains its deterministic query tools and uses no provider. Mobile navigation is a drawer; Assistant suggestions start compactly and conversation content uses page scrolling on mobile.
- Cross-platform pipeline hashes use canonical LF CSV bytes. Temporary paths outside the repository use stable `external/<filename>` labels. Windows validation passes locally; Linux behavior remains for GitHub Actions to verify.
- Local Python, API/offline browser, Weather, Assistant, accessibility, responsive and data reproducibility checks passed. The remaining publication gates are the remote `develop` Actions result and, after it is green, a normal `develop` → `main` merge with a green `main` run. Do not interpret local tests as remote CI results.

## Phase 0 — Repository audit and baseline (done)

- Full audit of files, pages, data, model results, auth, dependencies, licence, UI and console errors.
- Baseline preserved on branch `feature/roadlens-2.0` (commits `23ab545`, `1d03513`).
- Docs: `PROJECT_AUDIT.md`, `ARCHITECTURE.md`, `DEVELOPMENT_ROADMAP.md`, `DATA_DICTIONARY.md`, `KNOWN_LIMITATIONS.md`, `SECURITY.md`.

## Phase 1 — Verified bug fixes and consistency (done)

- Residual bin labels, correct median (47.9 for 38 units), residual wording across lab/reports.
- What-If strict validation, zero-weight dimming, range warnings, no calculation on invalid input.
- Forecast period labelling everywhere: latest year 2024, forecast target 2025, untested; preferred baseline vs Lasso research forecast.
- Geographical wording: approximate points, high-fatality police station areas (not official blackspots), period on every overlayer.
- Descriptive error band, not a confidence interval.
- Consistent unit/district naming, risk label, sources; CSV formula-injection guard.

## Phase 2 — Data engineering (done for available data; more source years still open)

- Done: `data/raw/` snapshot with hashes, `data/processed/`, `data/metadata/{sources,dataset_versions,quality_report}.json`, `data_pipeline/` schema + validation + features + metadata + quality, `docs/DATA_QUALITY_REPORT.md`, 8 tables / 0 errors / 2 warnings.
- Source investigation recorded in `docs/PROJECT_AUDIT.md` and `data/metadata/sources.json`. No newer official year (2025) or district population/vehicle counts exist as open files in this repository; nothing was fabricated.
- Next: add 2025 (and older) official tables when published, with source metadata; add population/vehicle numerators when official district data is available.

## Phase 3 — Reproducible ML (done for available data)

- Done: `ml/` package (`train`, `evaluate`, `predict`, `features`, `preprocessing`, `explain`, `model_registry`), config, artifacts, registry, evaluation report.
- Chronological rolling-origin test and leave-one-out comparison. Preferred forecast = previous-year baseline (beats every trained model). Lasso = best trained model and explanation model.
- Poisson and NB evaluated (worse). XGBoost/CatBoost/LightGBM/ARIMA not installed (not justified with this sample size).
- Next (needs more years): re-run chronological test with more transitions, then consider boosting/series models again and calibrated intervals.

## Phase 4 — FastAPI backend (done)

- All suggested endpoints implemented (see `docs/API.md`), plus admin routes for users, audit, notice, uploads, jobs, promotion/rollback, health.
- Static site served by the backend; `/site-config.js` switches the frontend to API mode.
- Next: optionally migrate public chart pages to API calls and add a server-side pagination endpoint for the explorer if tables grow.

## Phase 5 — Secure authentication and administration (done; email flows and MFA open)

- Done: scrypt hashes, hashed session tokens, HttpOnly SameSite=Strict cookie, CSRF, server RBAC, rate limiting, audit log, CLI admin provisioning, demo accounts only in `ROADLENS_DEMO_MODE=1`.
- Frontend admin in API mode: server accounts, notice, audit; demo admin stays for offline demo.
- Done: dataset upload + validation history, training job monitoring (never auto-promotes), registry promotion/rollback, system health.
- Next: password reset by email (needs an email provider, approval), MFA, PostgreSQL for multi-instance deployments.

## Phase 6 — Frontend polish without rebuild (done for requested items)

- Existing pages preserved; focus states, loading/empty/error states, table scroll, theme + system theme, responsive layout were already in place from Phase 1.
- New `api.js` / `site-config.js`; no framework migration. Next: optional modular split of `app.js` if it keeps growing.

## Phase 7 — Geospatial intelligence (done for available data; future layers need data)

- Done: year filters, choropleth, station points, heat layer with period labels, top-10 fatal station ranking, search, full screen, legend, three basemaps, provenance notes, missing-data handling (Vijayanagara 2020–21 shown as gaps).
- Not added: timeline playback beyond the existing year selector, marker clustering (only 44 stations), map image export, road-segment or route risk (no road-level crash data).

## Phase 8 — Explainable AI and ML Lab (done)

- Done: exact Lasso local and global explanations tied to the active explanation model, model metadata/version, backtest vs full-model labelling, actual vs predicted, residual table and bins, error summary, chronological table, limitations.
- SHAP not used: the only selected explanation model is linear Lasso; SHAP would add no information.

## Phase 9 — RoadLens Assistant (deterministic path and mocked provider contract tested)

- Deterministic answers over verified values, source and period in every answer, safe fallback.
- Optional server-side evidence-grounded explanations (`backend/services/llm.py`, Gemini or OpenAI via env key). No raw question or conversation is sent; no tools or SQL are exposed. The provider response must cite the supplied result reference and may not introduce numbers or citations. Live provider calls are intentionally not tested (no key and no paid service).

## Phase 10 — Dataset Explorer and reports (done)

- Explorer: search, filter, sort, paging, column choice, CSV export guard, dataset metadata/quality summary, data dictionary in docs.
- Reports: printable HTML reports plus server JSON/HTML/PDF (`reportlab`) with title, date, period, sources, tables, methodology, model version and limits.

## Phase 11 — Optional external integrations (design only, not started by choice)

- Adapter design and candidate sources in `docs/EXTERNAL_INTEGRATIONS.md`. No live data, no paid API, no invented variables.

## Phase 12 — Security and automated testing (done; CI/Playwright/Docker not run here)

- Done: input validation, escaping, CSRF, SQL parameterisation, upload validation, restricted CORS, rate limiting, security headers, env secrets, error handling; 27 pytest tests; real browser checks in both modes; screenshots; `docs/TESTING.md` lists what did not run and why.
- Open: run CI workflow on GitHub, Docker build, local Playwright acceptance script, `pip-audit`, load test.

## Phase 13 — Documentation and deployment readiness (done; public deploy not requested)

- README, CHANGELOG, AGENTS.md, LICENSE, .gitignore, .env.example, requirements.txt, Dockerfile, docker-compose.yml, CI workflow, Windows setup script, SECURITY/API/DEPLOYMENT/TESTING docs.
- Not done: public hosting, GitHub push, release. These need approval.

## Separate severity classification (Phase 8 of the request)

- Original crash-level severity dataset and model artifacts are **not in the repository**; module not implemented (no fabricated data). Plan: `docs/SEVERITY_CLASSIFICATION.md`.

## Approval gates

Stop and ask before: public deployment, paid services, GitHub push, release publication, destructive operations, framework migration, repository visibility changes.
