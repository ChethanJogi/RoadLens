# RoadLens — API Contract

Base URL: `http://localhost:8000` in development (or port 3000 when using the preview/proxy). Interactive docs: `/api/docs` (OpenAPI at `/api/openapi.json`).

Swagger UI at `/api/docs` uses a route-specific CSP and integrity-checked, version-pinned jsDelivr assets. Interactive docs require access to that CDN. The OpenAPI JSON remains available directly, and API response security policies are independent of the docs page.

All JSON errors use: `{"ok": false, "error": "message", "details"?: ..., "errors"?: [...]}`.

Numbers come from the same files as the site: `files/*.csv` plus `ml/artifacts/` (`deployed.json`, `registry.json`, `metrics.json`). Latest data year is 2024; forecast target year is 2025 (untested).

## Public endpoints (no sign-in)

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Status, data version, latest year, active models, demo/standard mode. |
| GET | `/api/datasets` | Source registry, dataset versions, list of data that is not available. |
| GET | `/api/datasets/quality` | Latest quality report (`data/metadata/quality_report.json`). |
| GET | `/api/analytics/overview` | 2024 KPIs, 2020–2024 trend, model summary and forecast totals. |
| GET | `/api/analytics/trends?scope=karnataka\|bengaluru` | Yearly series (Karnataka 2020–2024; Bengaluru stations 2018–2022). |
| GET | `/api/analytics/districts?year=2024` | 38 district/unit rows with recorded, backtest, forecasts and risk. Other years: crashes and killed only. |
| GET | `/api/maps/districts` | Aggregates per 2011 district polygon (30 polygons). City units share the parent polygon. |
| GET | `/api/maps/stations` | 44 Bengaluru station areas with approximate points (2018–2022). Not official blackspots. |
| GET | `/api/models` | Registry summary, active forecast model, explanation model, history. |
| GET | `/api/models/metrics` | Full metrics: deployed, leave-one-out comparison, chronological rolling-origin. |
| GET | `/api/notice` | Public dashboard notice text. |

## Model endpoints

### POST `/api/predict`

Mode 1 — one unit (most fields are returned as recorded):

```json
{"unit": "Bengaluru City"}
```

Response (abridged):

```json
{
  "ok": true, "mode": "unit", "unit": "Bengaluru City",
  "recorded_2024": 4769, "backtest_2024": 5283.1, "backtest_error": 514.1,
  "forecast_2025_preferred": 4769.0, "forecast_2025_lasso": 4619.4,
  "risk": 1.0, "band": "High",
  "risk_note": "Percentile rank across 38 units, not a probability.",
  "models": {"explanation_model": {"id": "lasso-2023-2024", "version": "v1.0-lasso-2023-2024"}, "preferred_forecast": "naive-last-year"},
  "period": {"latest_data_year": 2024, "forecast_target_year": 2025, "note": "Forecast is untested: no 2025 actual data yet."}
}
```

Mode 2 — explicit inputs (previous-year totals):

```json
{"inputs": {"total_crashes": 3000, "killed": 800, "injured": 2500, "fatal_crashes": 700, "non_fatal_crashes": 2300}}
```

Returns `prediction` (Lasso point estimate), `error_band` (`lower`, `upper`, `rmse`, note that it is descriptive, not a calibrated interval), `contributions`, `zero_weight_features`, `warnings`. Invalid inputs → 422 with `errors`.

### POST `/api/explain`

`{"unit": "Bengaluru City"}` or `{"inputs": {...}}`. Returns the exact linear decomposition of the Lasso research model: `intercept`, per-feature `contributions`, `prediction`, `zero_weight_features`, coefficients, mean/scale, model version, and a note that contributions are not causal effects.

The unit explanation uses recorded 2023 inputs and a 2024 target. Its point estimate uses the full research model. A custom-input explanation uses the 2024 input and 2025 target convention.

The unit prediction includes the recorded 2023 crash count and a `backtest_error_band` with endpoints and RMSE. The lower endpoint is floored at zero. The displayed band describes the 2024 backtest residuals.

### POST `/api/simulate`

```json
{"inputs": {"total_crashes": 3000, "killed": 800, "injured": 2500, "fatal_crashes": 700, "non_fatal_crashes": 2300}}
```

Pass an optional `unit` to include its observed 2024 inputs, the reference Lasso estimate and the preferred forecast in `reference`. Scenario inputs and references use the same deployed Lasso coefficients.

Validation (same rules as the site): all five inputs required, finite whole numbers ≥ 0, unrealistic (> 10,000,000) rejected, `fatal_crashes + non_fatal_crashes = total_crashes`. Invalid → 422 with `errors`. Valid → `scenario_prediction`, `contributions`, `zero_non_weight_features`, `warnings` when values are outside the 2023 training range, and a disclaimer.

### POST `/api/assistant/query`

The Assistant accepts a 1–500 character `question`, optional bounded `context`, and legacy `context_unit`. Context has `units`, `topic`, `year` and `metric`; extra context keys are rejected. Responses include deterministic `answer`, `source`, `period`, `tool_data`, optional `chart`, `context`, `citations`, `versions`, `uncertainty`, `followups`, `provider_status` and `llm_used`.

Recorded Karnataka district/unit totals cover 2020–2024. Historical requests can select an inclusive range such as “from 2021 to 2023”; unsupported years and places are rejected rather than substituted. The only forecast target is 2025, explicitly labelled untested. Asking for a recorded 2026 value or a forecast for another year does not return the 2024 value.

An optional `provider_summary` may contain generated `summary`, `explanation` and fixed `evidence_refs` when an explicitly enabled OpenAI or Gemini backend call succeeds. The provider receives only validated analytical tool output and source/period; it does not receive the raw question, conversation history, keys, tools or SQL. Output must cite the server-supplied `R1`, add no numeric values absent from evidence, and pass strict size/schema checks. Invalid output, provider errors and disabled configuration leave deterministic analysis intact. Provider use may incur charges and is disabled by default. No live provider call is part of QA. See [Assistant design](ASSISTANT.md).

### POST `/api/assistant/report`

Accepts `{"question":"Show historical trend for Udupi from 2021 to 2023", "context": { ... }, "format":"json|html|pdf"}`. It always recomputes deterministic tool output with provider generation disabled. The report contains verified answer/chart data, source, period, limitations, versions and citations.


### POST `/api/reports/generate`

`{"kind": "karnataka|bengaluru|compare|trend|model|explain|quality", "format": "json|html|pdf"}`.

Explanation reports accept an optional `unit`, with Bengaluru City as the default. An unknown unit returns HTTP 422.

### GET `/api/datasets/explorer/{key}`

Keys are `totals`, `stations`, `features` and `predictions`. The response contains `name`, `period`, `source`, `cols` and `rows`. Numeric values retain their published precision. Missing cells are JSON `null`. Unknown keys return HTTP 404. The browser filters, sorts, paginates and exports the returned table locally.

Overview, unit prediction, explanation, simulation, JSON reports and explorer products expose `data_version`, `model_version` and `preferred_forecast`. Views that combine API results with bundled records check all three before displaying the result. A version mismatch is visible in that view.

The Assistant accepts `context_unit` for historical follow-ups such as “What about 2023?”. An explicitly named unit takes precedence. The response exposes `context_unit` for single-unit answers. Client retries can use the `Retry-After` header when a public endpoint returns HTTP 429.

Sign-out requires the current session’s `X-CSRF-Token`. Sign-out clears that session on the server. An unsuccessful server sign-out remains retryable in the UI.
JSON returns the structured report; HTML returns a printable page; PDF returns `application/pdf` (via reportlab; 501 if reportlab is missing). Reports include title, generated time, data period, sources, tables, methodology, limitations and disclaimer.

## Authentication

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/api/auth/login` | `{"email","password"}` | Sets `roadlens_session` cookie (HttpOnly, SameSite=Strict). Returns `user`, `csrf_token`, `notice`. Wrong credentials → 401; too many attempts → 429. |
| POST | `/api/auth/logout` | — (cookie) | Deletes the session and clears the cookie. |
| GET | `/api/auth/me` | — (cookie) | Current `user`, `csrf_token`, `notice`; 401 when not signed in. |

## Admin endpoints

Require an admin session cookie. Every POST/PUT/PATCH/DELETE also requires the `X-CSRF-Token` header (value from login/me).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/admin/users` | List accounts. |
| POST | `/api/admin/users` | Create account: `{"name","email","password" (≥8), "role": "user"\|"admin"}`. 409 if email exists. |
| PATCH | `/api/admin/users/{id}` | Change `role`, `is_active` or `password`. Cannot demote self or remove the last admin. Sessions revoked on change. |
| DELETE | `/api/admin/users/{id}` | Delete account (not self, not last admin). |
| GET | `/api/admin/audit?limit=100` | Audit entries (newest first, max 500). |
| GET/PUT | `/api/admin/notice` | Read or set the public notice (`{"text"}`). |
| GET | `/api/admin/datasets` | Uploaded dataset history with validation results. |
| POST | `/api/admin/datasets` | Multipart `file` (CSV). Validated and stored; rejected files return 422 with reasons. Never changes the active model. |
| GET | `/api/admin/jobs`, `/api/admin/jobs/{id}` | Training job status. |
| POST | `/api/admin/training` | Queue a background training job (202). 409 if one is running. Does **not** replace the active model. |
| POST | `/api/admin/models/promote` | `{"model_id","reason"}`. Requires published preferred forecasts for the selected model. |
| POST | `/api/admin/models/rollback` | `{"model_id","reason"}`. Restores an eligible preferred forecast model. |

The current scheduled forecast outputs support `naive-last-year`. Selecting a research candidate for promotion returns HTTP 409.
| GET | `/api/admin/health` | System health: users, sessions, artifacts, active models, LLM configured, disk. |

Promotion/rollback update `ml/artifacts/registry.json` and the API immediately. The static `data.js` is rebuilt by the pipeline (`python3 raw/build_site_data.py`), so the site pages reflect a promotion only after that rebuild.

## Phase 5 research evidence (develop)

- `GET /api/research`: severity evaluation, validation permutation explanations, count lag experiment and conditional GB context associations. Includes a content-derived `research_version` independent from the deployed count-model release.
- `GET /api/severity/status`: GB evaluation and `prediction_enabled: false`.
- `POST /api/severity/predict`: HTTP 503, always disabled; no Karnataka-validated operational classifier exists.
- `POST /api/reports/generate` accepts `kind: severity` in JSON/HTML/PDF formats. It attributes GB STATS19 and labels the model as research with prediction disabled.
- Assistant questions about severity, macro-F1, XGBoost or CatBoost return grounded evidence and limits, rather than count-forecast numbers.

The browser checks backend research version against `research-data.js` and displays a mismatch error rather than mixing versions. Use `python raw/build_research_data.py` after intentional changes to research artifacts. No severity model is auto-promoted into the count registry.
