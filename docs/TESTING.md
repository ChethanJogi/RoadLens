# RoadLens — Testing Report

## Targeted maintenance verification

- Installed `requirements.lock.txt` in a fresh Windows CPython 3.12.10 virtual environment, extracted the clean project ZIP, and ran the regression suite from the extracted project. **36 tests passed**, and `pip check` found no broken requirements.
- Loaded `/api/docs` in Chrome with the pinned CDN assets, opened the OpenAPI schema and executed `GET /api/health`. Chrome reported zero CSP violations. Regression tests verify that the docs nonce changes and other API paths retain their strict policy.
- Ran the data-only pipeline twice. All five generated outputs were byte-identical after the first rebuild. It validated eight tables with zero errors and two existing warnings. All 18 checked source CSVs, snapshot CSVs and model artifacts retained their hashes.
- Tested the 131-entry ZIP with Python’s archive integrity check. Export regression tests cover local state exclusions, repeatable ZIP bytes and refusal to overwrite an existing archive.

The lockfile was verified on Windows. Package installation on other platforms and Docker was outside this verification run.

Date: 2026-12-27. Branch: `feature/roadlens-2.0`. Environment: Linux sandbox, Python 3.12, Node 24.

## 1. Automated tests executed and passed

Command: `python -m pytest` → **27 passed** (8.6 s).

| File | Covers |
|---|---|
| `tests/data/test_data_pipeline.py` | Schema validation of 8 tables (0 errors), 410-row long table, no duplicate keys, fatal + non-fatal = total, 112 rows without full breakdown kept as is, Kalaburagi city variant reported not merged, lag features use only past years and never zero-fill missing fatal counts, bad rows rejected, metadata files and SHA-256 hashes present. |
| `tests/test_ml.py` | Metric formulas with zero counts and n=1 (R² = None), MdAPE/WAPE on actual > 0, bias; missing inputs dropped not filled; chronological training uses only earlier transitions; time-series predictions use prior years only; explanation equals the saved Lasso model prediction within 0.05 for all 38 units; preferred forecast is the baseline and no trained model beats it; What-If validation (negative, fractional, non-numeric, NaN, missing, sum mismatch, out-of-range warning); registry promote/rollback and no auto-activation on register. |
| `tests/test_api.py` | Health, security headers, datasets, quality, overview, trends (both scopes, bad scope), districts, maps, models, metrics; predict (unit + inputs + errors), explain, simulate (valid + 422 cases + range warnings); assistant intents, forecast wording (43,062 preferred / 42,699 Lasso / untested), fallback on injection attempt, length limits; reports JSON/HTML/PDF (PDF starts with `%PDF`); login/me/logout, wrong password message, HttpOnly + SameSite cookie, scrypt hash in DB, login rate limit 429 with Retry-After; RBAC (401/403), CSRF required on admin mutations, user CRUD rules (cannot demote/delete self or last admin), audit entries including committed failed logins, server notice, dataset upload accept/reject (HTML disguised as CSV, ragged rows, duplicate header, wrong extension) and non-admin blocked; training job runs in background, never changes active model; promote/rollback on a temporary registry; production mode has no demo accounts. |

Command: `python -m data_pipeline` → 8 tables, 0 errors, 2 warnings, exit 0.

Command: `python -m ml.train` → completed; selected forecast model `naive-last-year`; 2024 test MAE baseline 62.37 vs best trained gradient-boosting 116.7; LOO Lasso MAE 79.19 / RMSE 125.2 / R² 0.98 vs baseline 62.37 / 86.98 / 0.99. Negative binomial and Poisson were evaluated and are far worse than the baseline.

Command: `node --check` on `app.js`, `pages.js`, `api.js`, `data.js`, `geo.js` → all passed.

## 2. Real browser checks executed (Playwright through the cloud browser)

These were executed against the running site in a real Chromium browser.

**Static demo mode (before switching the preview port to the backend):**

- Guest login; all 14 guest views opened without console or page errors.
- ML Lab: residual bins show "Below 0 (under-predicted)" and "(over-predicted)" for positive bins; median absolute error 47.9 equals the average of the 19th and 20th sorted values (even count); chronological table shows 10 rows with baseline 157.9 / 109.4 / 62.4 MAE for 2022/2023/2024.
- What-If: default scenario 4,619; negative, fractional, blank, and fatal + non-fatal ≠ total each show "Scenario not calculated" with the reason; valid scenario 3,000 → 2,919; changed zero-weight inputs → prediction unchanged; values above training range show the out-of-range warning; no NaN.
- District Comparison shows both "Forecast 2025 (preferred: same as 2024)" (4,769 Bengaluru City) and "Lasso research forecast 2025" (4,619).
- Assistant answers cite baseline, chronological result, preferred and Lasso forecasts, and label forecasts untested.
- Model evaluation report builds with the chronological table and preferred-forecast note.

**Backend mode (uvicorn on port 3000, `ROADLENS_DEMO_MODE=1`, temporary DB):**

- Login screen hides demo accounts and says accounts are managed on the server.
- Wrong password shows "Wrong email or password."; admin login works; Admin role and admin navigation are visible.
- Admin page shows "2 accounts · server" with server rows and audit entries; adding `server.user@example.com` works; saving a notice works and the notice appears on the overview; session survives a reload; logout clears the session; normal user sees no admin navigation; all 14 views open without errors.
- Initial `/api/auth/me` 401 responses while signed out show as expected network console entries in browser devtools (not application errors).

Screenshots were captured with the preview browser tool for the login, overview, ML Lab, What-If and API-mode admin pages (`files/screenshots/`).

## 3. Checks that were NOT run here (and why)

| Check | Reason |
|---|---|
| Docker image build and `docker compose up` | Docker is not available in this sandbox. Files are provided; verify on your machine. |
| GitHub Actions workflow | No GitHub push or runner in this sandbox (and pushes need approval). The same commands are runnable locally. |
| Windows 11 PowerShell setup script | No Windows machine here. Syntax follows plain PowerShell; verify locally. |
| `tests/browser/acceptance.mjs` (optional local Playwright script) | Not executed here because the sandbox has no npm Playwright package/browsers installed. Browser checks above were done with the cloud browser tool. To run locally: `npm init -y && npm i -D playwright && npx playwright install chromium && node tests/browser/acceptance.mjs` against a running site. |
| Real LLM assistant (Gemini/OpenAI) | No API key is configured and paid services need approval. Deterministic fallback is tested; the adapter path is not live-tested. |
| Printing a report to a physical printer / paper PDF | Only PDF bytes generated by the server were verified (`%PDF`, 4 KB+); browser print dialog was not exercised. |
| Public deployment / HTTPS proxy | Not deployed (no approval). |
| `pip-audit` dependency audit | Tool not installed in the sandbox. Run `pip-audit -r requirements.txt` locally or in CI. |
| Population/vehicle external data, live traffic, weather | No reliable free source integrated; not fabricated. |
| Severity classification model | Original severity dataset is not in this repository (see `docs/SEVERITY_CLASSIFICATION.md`). |

## 4. Known test gaps

- No real Gemini/OpenAI request was made; paid-provider behavior is covered with mocked responses only.
- No physical-printer test or load/performance benchmark was run.
- Docker Compose configuration was checked, but container runtime validation requires a running Docker daemon.

## Phase 3 verification (2026-12-28)

39 Python tests passed (36 existing + 3 weather). Backend browser suite: 80/80. Weather browser suite: 10/10. Accessibility: 84 existing-page states + 6 weather states, zero findings. Use a workspace-local `--basetemp` on Windows where system temp permissions prevent fixtures. Full details: [Weather and Traffic](WEATHER_TRAFFIC.md).

## Publication CI portability follow-up

The first Linux CI run exposed an expired-cache test which incorrectly assumed system uptime exceeded 15 minutes. The corrected test covers both fresh and long-running hosts using a controlled clock. The local full suite passed 40/40 after the correction; the earlier publication baseline had 39 cases.

## Phase 5 local develop verification

50 Python regressions passed after adding the official-input checksum guard. The clean source export passed the preceding 49-case suite without the ignored raw corpus. Browser checks passed 86/86 in backend mode and 76/76 offline, including 90 theme/viewport states each with zero horizontal overflow and zero axe findings. Two additional mobile long-conversation scans and 10 existing weather checks passed. No GitHub CI run or paid LLM verification was performed. Full methodology, test failures corrected during development and limits: [Phase 5 research](PHASE5_RESEARCH.md).

## Phase 6 final local verification (2026-12-29)

- Full Python regression suite: **76 passed** using the existing Windows Python 3.12 virtual environment and a project-local pytest temp directory. Provider tests used mocked OpenAI/Gemini responses; no key or paid request was used.
- `pip check`: no broken requirements. Nine Node syntax checks passed for changed and dependent frontend/browser scripts.
- `python -m data_pipeline` ran twice against unchanged sources: eight tables, zero errors, two existing warnings. Generated dataset-version and quality-report hashes matched across both runs.
- Browser API mode: acceptance **86/86**; covers admin upload/draft protection, map search and playback, synchronized filters, prediction, explanation, What-If, report/PDF and CSV export. The full **90** page/theme/viewport accessibility scans reported zero axe issues and zero horizontal overflow.
- Browser offline mode: acceptance **76/76**; retains the deterministic Assistant and demo behavior. The same **90**-state accessibility and responsive matrix passed without API services.
- Assistant-specific browser suite: API **31 checks**, offline **28 checks**, covering unsupported geography, historical ranges, forecast scope, context, injection attempts, mocked-provider output contract, mobile header/content, reports and citations. Weather browser suite: **10 checks** with an intercepted fixture response.
- Docker Compose config succeeds; `docker version` cannot connect because the local Docker Engine pipe is absent.
- New dark, light and mobile screenshots are in `docs/screenshots/assistant-*.png`. The local ignored `files/roadlens-site.zip` was rebuilt and checked for archive integrity and required files, including `assistant-tools.js`.
- GitHub Actions status is recorded only after the authorized `develop` push; local results are not represented as remote CI results.
