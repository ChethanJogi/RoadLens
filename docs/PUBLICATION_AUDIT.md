# RoadLens publication audit

Date: 2026-12-28. Repository: https://github.com/ChethanJogi/RoadLens . Default branch: main. Visibility at initial publication: public. Renamed to RoadLens on 2026-12-28 with visibility unchanged.

## Scope and history

The original local Git lookup resolved to C:/Users/jogic, outside the project. A separate .git directory was initialized in C:/Users/jogic/RoadLens. All subsequent Git commands explicitly target that project, and its top-level was verified. The parent profile repository was not changed.

The existing remote main is c68871d7ab37fcb688a5eaa071e2bcbf788772b8 (Initial commit: Complete RTA prediction project). The new RoadLens commit is a normal descendant of that commit, replacing the previous tracked source tree rather than merging its application code. Old main.py, static/, the empty CatBoost model and tracked bytecode are removed from the current tree; history remains intact. No force-push is used.

The earlier instruction requested a legacy backup, and legacy/pre-roadlens-2026-12-28 was created and verified at the unchanged original commit before the later instruction said not to create a legacy branch. No additional legacy branches are created; the existing backup and original commit history are retained. This timing is disclosed rather than claiming the branch was never created.

## Publication preparation

- Professional README: overview, features, screenshots, architecture diagram, technology stack, actual ML results, installation, configuration, limitations and developer attribution.
- Fresh screenshots: local map in dark mode, overview in light mode and real weather page. No private account information is used.
- Source licence evidence verified: OpenCity identifies KSP and BTP datasets as Other (Public Domain); boundary MIT and Leaflet BSD-2-Clause notices are retained. OSM-derived points retain ODbL attribution. See THIRD_PARTY_NOTICES.md.
- Three unverified popup JPEGs and older screenshots which could contain them are retained locally and excluded from publication. Original schematic road SVGs replace their published references while retaining popup layout.
- CI installs the tested Python lockfile and both required browser testing packages. Docker also installs the lockfile. Weather browser executable selection is portable through CHROMIUM_PATH.
- Generated report formatting was normalized to a single final newline; no model was retrained.
- Git exclusions cover environments, node_modules, caches, QA/temp files, SQLite files, uploads, real .env files, private keys and generated ZIPs. Only .env.example is included, with blank credential fields.
- Staged paths and common credential patterns were reviewed; no profile files, real credentials or blocked runtime artifacts were found. This is a targeted publication review, not a guarantee against all possible secrets.

## Executed verification

- Existing Python environment: full pytest suite, 39 passed. Repeated after publication changes: 39 passed. The exact staged source was extracted without ignored local files, and its full suite also passed 39/39. The final deterministic formatting/export checks passed 7/7.
- Backend browser acceptance: 80/80 passed, including admin upload validation, CSRF/session-related flows, predictions, explanations, scenarios, CSV/PDF exports, reports and independent scrolling.
- Offline browser acceptance: 70/70 passed, including local demo authentication and bundled-data functionality.
- Existing-page responsive/accessibility matrix: 84 states in each mode (168 total), zero page-level horizontal overflow and zero axe WCAG A/AA findings.
- Real weather browser checks: 10/10 passed; six additional loaded-weather accessibility scans found zero violations.
- JavaScript syntax checks passed for frontend scripts and browser tests.
- Data pipeline: 8 tables, 0 errors, 2 pre-existing warnings. No unchanged model training was performed.
- pip check: no broken requirements found.
- Docker CLI exists (29.8.2); its Linux engine pipe is unavailable. A local image build/container run was not verified.

## Remaining limitations

Current accident snapshots end in 2024 and do not validate 2025 forecasts against actual outcomes. District boundaries are older and approximate display/point locations must not be interpreted as crash coordinates. Weather has seven recent past model days rather than arbitrary historical archives; no credential-free live congestion feed is connected. Weather is not used for ML inputs. Severity integration remains blocked by missing usable source dataset/model artifacts. Paid assistant providers and public deployment were not exercised.

See PUBLICATION_MANIFEST.md for the final staged file inventory. The final commit ID and remote confirmation are reported after the push; they are not guessed in this pre-publication audit.

## CI portability correction

The first published run (52310133532) reported 38 passed and one failure on Linux; Windows was cancelled by matrix fail-fast. The weather test had used zero as an expired monotonic-clock timestamp, which is incorrect on a runner with less than 900 seconds of uptime. The test now uses a relative expired timestamp and explicitly covers 100-second and 10,000-second uptime. The complete local suite subsequently passed 40/40. Application weather-cache behavior did not need changing. CI matrix fail-fast is disabled so both operating systems report their own results. This follow-up is a normal commit, not amended or force-pushed history.

## Repository rename

On 2026-12-28 the existing repository was renamed to ChethanJogi/RoadLens using GitHub repository settings. Repository ID 1436121714, public visibility, the main default branch and all existing history were preserved. The local origin URL is now https://github.com/ChethanJogi/RoadLens.git and was verified against the existing main commit before the documentation commit.

Description: AI-Powered Geospatial Road Safety Intelligence Platform — Predict. Visualize. Prevent.

Topics: machine-learning, data-science, road-safety, fastapi, geospatial, explainable-ai, data-visualization, python.

Only repository metadata, documentation references and this file inventory changed. Application functionality and deployment were not modified.
