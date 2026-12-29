# RoadLens

**Predict. Visualize. Prevent.**

[Repository](https://github.com/ChethanJogi/RoadLens)

A full-stack road safety research platform for Karnataka and Bengaluru, built by **Chethan G Jogi**. RoadLens connects published accident statistics, geospatial exploration, reproducible forecasting and transparent explanations in one dashboard.

Academic project: *Traffic Accident Prediction and Analysis Using Machine Learning and Data Visualization*.

## Screenshots

[Phase 7 screenshot gallery](docs/screenshots/phase7/) includes desktop light and dark themes and representative mobile views.

| Intelligence map - dark | Overview - light |
|---|---|
| ![RoadLens intelligence map in dark mode](docs/screenshots/map-dark.png) | ![RoadLens overview in light mode](docs/screenshots/overview-light.png) |

| Assistant - dark | Assistant - light |
|---|---|
| ![Grounded RoadLens Assistant in dark mode](docs/screenshots/assistant-dark.png) | ![Grounded RoadLens Assistant in light mode](docs/screenshots/assistant-light.png) |

![RoadLens Assistant on a mobile viewport](docs/screenshots/assistant-mobile.png)

![Weather and Traffic Intelligence](docs/screenshots/weather-dark.png)

Screenshots are captured from the local application. Weather screenshot data: [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)); values are reformatted for display. Weather availability depends on the provider and network. No public deployment is linked.

## Features

- **Road safety workspace:** interactive district choropleth, approximate station locations, marker clustering, historical playback, district comparison and shared filters.
- **Research and forecasting:** preferred previous-year baseline, Lasso explanations, validated What-If scenarios, model evaluation lab and explicit model versions.
- **Data tools:** searchable and paginated Dataset Explorer, filtered CSV downloads with spreadsheet formula protection, reports and PDF downloads.
- **Weather intelligence:** backend-cached Open-Meteo current conditions, forecasts and recent model history, district map layers, timestamps and attribution. Live traffic is explicitly unavailable.
- **Grounded Assistant:** contextual follow-ups, district comparisons, filtered historical trends, explicit recorded-versus-forecast periods, interactive charts, cited reports, model and separate GB severity explanations. Deterministic offline mode works without a key. Optional backend Gemini/OpenAI summaries only receive validated tool results, cannot select tools or query data, and are rejected if they add unsupported numeric values or citations. Provider use requires explicit opt-in and may incur provider charges.
- **Administration:** server sessions, role checks, CSRF protection, dataset validation, training jobs, audit records and explicit model promotion/rollback.
- **Usability:** dark/light/system themes, responsive pages, accessible map search, independent sidebar/details scrolling and offline demonstration mode.

## Architecture

```mermaid
flowchart LR
    CSV[Published accident CSV snapshots] --> Pipeline[Validation and feature pipeline]
    Pipeline --> ML[Temporal evaluation and model registry]
    Pipeline --> Snapshot[Bundled offline snapshot]
    ML --> API[FastAPI backend]
    Snapshot --> UI[HTML / CSS / JavaScript + Leaflet]
    UI --> API
    API --> DB[(SQLite sessions and administration)]
    Weather[Open-Meteo weather API] --> Cache[Backend weather cache]
    Cache --> API
```

Weather remains separate from accident model inputs. Backend mode uses API endpoints for predictions, explanations, scenarios, reports, Explorer and administration. The offline frontend uses a versioned bundled snapshot. Some charts remain snapshot-based; API views check release compatibility.

| Layer | Technology / location |
|---|---|
| Frontend | Plain HTML, CSS, JavaScript and Leaflet; `files/roadlens-site/`; no build step |
| API and security | Python 3.12, FastAPI, Pydantic, Uvicorn, SQLite, scrypt session authentication; `backend/` |
| Data and ML | pandas, NumPy, scikit-learn, joblib; `data_pipeline/`, `ml/` |
| Reports | Matplotlib and ReportLab; generated research charts and PDF exports |
| Verification | pytest, Playwright and axe; `tests/` |
| Packaging | Pinned Python lockfile, Docker and GitHub Actions |

## Model results and methodology

**Task:** next-year district/unit accident counts from previous-year totals. This is not accident probability, route safety scoring or severity classification.

| Model | 2024 backtest MAE | RMSE | Role |
|---|---:|---:|---|
| Previous-year baseline | 62.37 | 86.98 | Preferred forecast |
| Lasso | 79.19 | 125.20 | Best trained research model; explanations |

The previous-year baseline also outperforms trained candidates in chronological evaluation and remains active as `naive-last-year`. The explanation model is `lasso-2023-2024`; only prior-year crash count has a nonzero coefficient. The preferred **2025 forecast is 43,062 crashes**; the Lasso research forecast is **42,699**. Neither is a validated actual outcome for 2025 in this release.

R-squared is not accuracy. Displayed error bands are descriptive plus/minus RMSE, not confidence intervals. Same-year cause, junction and vehicle statistics are analysis-only and excluded from forecasting inputs. See [full evaluation](ml/reports/MODEL_EVALUATION.md) and [methodology](docs/ARCHITECTURE.md).

See the [deployment guide](docs/DEPLOYMENT.md) for Docker benchmarks, browser transfer measurements, and free hosting constraints.

## Installation

Use Python 3.12 and the committed dependency lockfile. No AI provider is required for installation or the offline demo.

### Windows PowerShell

```powershell
git clone https://github.com/ChethanJogi/RoadLens.git
cd RoadLens
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
$env:ROADLENS_DEMO_MODE = '1'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
```

### Linux / macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock.txt
ROADLENS_DEMO_MODE=1 python -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
```

Open **http://127.0.0.1:3000**. API documentation: **http://127.0.0.1:3000/api/docs**. Choose another unused port if necessary.

Local demo accounts: `user@roadlens.in / user123` and `admin@roadlens.in / admin123`; guest access is also available. Backend demo accounts exist only when demo mode is explicitly enabled and production mode is disabled.

### Offline demonstration

```bash
python -m http.server 3000 --bind 127.0.0.1 --directory files/roadlens-site
```

Offline accounts are browser-only demonstrations, separate from backend authentication. The dashboard and bundled accident data work without API access; live weather and server administration do not. Map basemap tiles require an internet connection.

### Configuration and production preparation

See [.env.example](.env.example) for configuration names. Variables must be set in the shell/container, or loaded explicitly with an appropriate environment loader; merely copying a `.env` file does not load it automatically. Keep all real credentials outside version control.

Use `ROADLENS_ENV=production`, `ROADLENS_DEMO_MODE=0` and secure HTTPS cookies for production. Create the first administrator using `python -m backend.create_admin admin@example.com "Admin Name"`. Review [security](docs/SECURITY.md) and [deployment](docs/DEPLOYMENT.md) before hosting. Docker files are included; local Docker execution is reported separately rather than assumed verified.

Weather is optional. Set `ROADLENS_WEATHER_ENABLED=1` only for permitted noncommercial Open-Meteo use; production defaults to disabled. Its free service excludes commercial/promotional usage and has quotas. API keys for optional assistant providers belong only on the backend; no paid provider calls are part of verification.

## Data, licensing and limitations

- Accident data: Karnataka State Police and Bengaluru Traffic Police via OpenCity, whose dataset pages identify the tables/reports as **Other (Public Domain)**. Attribution and source links are retained.
- Coverage: 38 district/police-unit rows per year for 2020-2024, 44 Bengaluru stations for 2018-2022, and cause/junction/vehicle features for 2023-2024.
- The existing map has 30 older district boundaries. Stations and weather use approximate locality/representative points, not accident coordinates. The top-10 station ranking is not an official blackspot list.
- The crash heat layer mixes district 2024 and station 2018-2022 periods and is labelled accordingly.
- Weather consists of model-grid current data, forecasts and seven recent past days; it is not station observations or a long-term historical archive. No verified credential-free live congestion feed is connected.
- Karnataka severity prediction remains unavailable. A separate GB STATS19 severity research module evaluates five classifiers, reports poor minority-class performance transparently and keeps prediction serving disabled. It is not merged into count forecasting.
- RoadLens does not guarantee accident prevention or safe navigation.

Project code is [MIT licensed](LICENSE). Third-party data and assets retain their own terms; see [third-party notices](THIRD_PARTY_NOTICES.md), [source metadata](data/metadata/sources.json) and [weather terms](docs/WEATHER_TRAFFIC.md).

## Verification and reproducibility

```bash
python -m pip check
python -m pytest --basetemp=.qa-tests
python -m data_pipeline
node --check files/roadlens-site/app.js
node --check files/roadlens-site/pages.js
node --check files/roadlens-site/api.js
```

The data-only pipeline validates inputs without refitting models. Train intentionally only when data or research methodology changes: `python -m ml.train`. Rebuild bundled data with `python raw/build_site_data.py` after an intentional data/model update. Do not repeatedly retrain unchanged datasets.

Browser verification uses Playwright and axe; run against a locally started backend or static server. Install free test tooling with `npm install --no-save --no-package-lock playwright@1.62.1 @axe-core/playwright`, then `npx playwright install chromium`. Set `BASE_URL`, `API_MODE=1` for backend mode, and optionally `CHROMIUM_PATH`; run `node tests/browser/acceptance.mjs`. Weather browser checks make real free-provider requests and can report unavailable during outages.

Current publication verification and file review are recorded in [PUBLICATION_AUDIT.md](docs/PUBLICATION_AUDIT.md). Historical test reports are retained with their dates; they are not promises that every environment was tested.

## Repository layout

```text
backend/              FastAPI application, authentication and services
data/                 Source snapshots, processed features and metadata
data_pipeline/        Validation and reproducible processing
files/roadlens-site/   Complete static frontend and offline snapshot
ml/                   Training, evaluation, registry and model artifacts
raw/                  Build/import scripts and required small source extracts
scripts/              Windows setup, pipeline runner and clean exporter
tests/                Python and browser regressions
docs/                 Architecture, API, methodology, audits and screenshots
```

Virtual environments, local databases, uploads, caches, credentials and generated ZIPs are excluded. An optional clean local archive can be created with `python scripts/export_project.py --output roadlens-project.zip`; generated archives are not committed.

## Developer

**Chethan G Jogi** - RoadLens developer and student researcher. [GitHub](https://github.com/ChethanJogi)

This baseline replaces the repository's older application files in a normal descendant commit. Original Git history remains available; the old CatBoost source is not merged into RoadLens. Future development starts from this full-stack baseline.

## Phase 5 development (local develop branch)

The local `develop` branch contains an evaluation-only **Severity Research** page, backend evidence endpoints, grounded Assistant answers, report/PDF support and a synchronized offline research snapshot. Stable `main` remains unchanged until an explicitly approved merge.

Official GB STATS19 data are used only for separate accident-level research. The selected Random Forest has held-out macro-F1 0.3308, fatal precision 3.42% and serious recall 23.19%; predictions are disabled and no Karnataka validity is claimed. New lag-feature count models did not beat the baseline on the held-out 2024 test. Newer KSP/BTP downloads remain blocked by source access restrictions. Population-adjusted rates and Karnataka historical weather joins are unavailable pending compatible data.

See [Phase 5 sources, actual results and reproduction](docs/PHASE5_RESEARCH.md). Optional intentional model training uses `requirements-research.lock.txt`; ordinary application runtime needs only the existing base lockfile. Reacquire the ignored official research CSVs with `python -m data_pipeline.acquire_external --source stats19`. Regression tests use committed artifacts and a small actual-source fixture, not live downloads or model retraining.
