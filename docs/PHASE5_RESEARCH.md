# Phase 5 - Advanced ML and Data Intelligence

Work is local on `develop`, branched from stable `main` commit `e3442f41d7c2251015cadc0afa8aa40741b3c772`. Main is not modified; no develop changes are pushed or merged.

## Sources and acquisition

| Candidate | Official source and licence | Actual result |
|---|---|---|
| Karnataka 2025 accident report | [KSP reports via OpenCity](https://data.opencity.in/dataset/road-accidents-in-karnataka), Other (Public Domain) | Catalog lists a 2025 report. Catalog API access returned HTTP 403; a verified downloadable report could not be acquired. No new district data integrated. |
| Bengaluru station totals 2023-2025 | [BTP via OpenCity](https://data.opencity.in/dataset/bengaluru-road-crashes-data), Other (Public Domain) | Direct 2024 and 2025 CSV downloads returned HTTP 403. One catalog hostname also failed DNS. No values reconstructed from snippets. |
| Great Britain collision records | [UK Department for Transport STATS19](https://www.gov.uk/government/statistical-data-sets/road-safety-open-data), [OGL](https://www.data.gov.uk/dataset/cb7ae6f0-4be6-4935-9277-47e5ce24a11f/road-safety-data) | Acquired final collision CSVs for 2023, 2024, 2025 and the official data guide; recorded hashes and validated schemas. Separate research only. |

The newer Bengaluru formats omit killed/injured person counts in 2024-2025; fatal crashes are not fatalities. Station jurisdictions may have changed. District/police-unit rows and Census districts are also not interchangeable. Acquisition failure prevents checks of totals, row completeness and jurisdiction continuity, so those local candidates remain blocked.

Official acquisition URLs, SHA-256 hashes, dates, status and licensing are in `data/metadata/phase5/acquisition.json`; catalog access results are in `opencity-access.json`. Large research inputs are retained locally under ignored `data/external/`; they are not committed. `python -m data_pipeline.acquire_external --source stats19` verifies existing hashes or reacquires the pinned official files. A changed publisher checksum requires a fresh review rather than silently overwriting source data.

## Separate severity experiment

This task classifies **the severity of an already reported injury collision in Great Britain**, not the chance of an accident, next-year district counts or Karnataka crash severity. Police-reported personal-injury collisions exclude damage-only incidents and unreported events. Severity reporting systems changed across forces/years; raw reported severity is used, not the adjusted severity fields.

| Split | Year | Collisions | Fatal | Serious | Slight |
|---|---:|---:|---:|---:|---:|
| Training | 2023 | 104,258 | 1,522 | 23,438 | 79,298 |
| Model selection | 2024 | 100,927 | 1,502 | 23,567 | 75,858 |
| Untouched final test | 2025 | 101,525 | 1,453 | 25,191 | 74,881 |

All 306,710 collision identifiers are unique across the three files. Dates and declared years match, labels are valid and selected categorical codes match the official dictionary. Coordinate ranges and missingness are recorded in `severity-profile.json`; coordinates are not model inputs. Missing/unreported categories remain explicit, and numeric imputation is fitted only on training data.

The feature allowlist contains road class/type, lighting, recorded weather, surface conditions, urban/rural context, speed limit (mph), cyclic hour/month and weekend. Identifiers, casualty/vehicle counts, injury-derived/adjusted severity, attendance/investigation fields and geography IDs are excluded. Scene-context features describe a recorded collision and are not a pre-journey risk assessment. No British data is joined to Karnataka tables.

Preprocessing is fitted on 2023 only. Inverse-frequency training sample weights address imbalance for all five requested classifiers. The unweighted most-frequent dummy is reported alongside them. Tree complexity, sample minimums, iterations and seeds are fixed in the training source. Selection uses 2024 macro-F1; 2025 outcomes are not used to choose a winner. No refit on validation/test is performed.

| Model | Validation macro-F1 | Test macro-F1 | Fatal recall | Serious recall | Slight recall |
|---|---:|---:|---:|---:|---:|
| Most-frequent dummy | 0.2861 | 0.2830 | 0.0000 | 0.0000 | 1.0000 |
| Decision Tree | 0.3208 | 0.3168 | 0.5650 | 0.1744 | 0.6059 |
| Random Forest | 0.3353 | 0.3308 | 0.5389 | 0.2319 | 0.5975 |
| Extra Trees | 0.3347 | 0.3304 | 0.5533 | 0.2354 | 0.5907 |
| XGBoost | 0.3256 | 0.3212 | 0.5926 | 0.2540 | 0.5406 |
| CatBoost | 0.3290 | 0.3238 | 0.5898 | 0.2479 | 0.5544 |

Random Forest was selected on validation. Its fatal precision is **3.42%** and serious recall **23.19%** on the test set. Beating a majority dummy is not operational validation. This review follows the observed evaluation and is not represented as a predeclared numeric promotion threshold. **Severity predictions remain disabled**, including for GB; no Accident Severity Prediction form is enabled. An evaluation-only Severity Research page exposes the results rather than suggesting a reliable local predictor.

Per-class precision/recall/F1/support, all confusion matrices and log loss are in `ml/artifacts/severity/evaluation.json`. [Evaluation figures](../ml/reports/severity/EVALUATION.md) use counts with row-normalized colours. Validation permutation importance uses a fixed 5,000-row sample, three repeats and no refitting. Negative importances remain negative; no causal claim is made. Repeat standard deviation is not a confidence interval. Class-weighted scores are not calibrated individual probabilities, and spatial external validation remains outstanding.

## Karnataka count-forecasting experiment

A meaningful new lag-feature experiment was run without retraining the existing count-model pipeline: lag crashes, lag killed, second-year crash lag and prior growth. Training targets are 2022, model selection 2023, and the held-out test is 2024. Median imputation/scaling for Ridge is fitted only on training examples. A capped, 25% damped-growth rule and Ridge strengths 1, 10 and 100 are compared with the previous-year baseline.

Damped growth won validation MAE (89.79 versus 109.42), but lost on the held-out test: **MAE 71.57 versus baseline 62.37**. The best new Ridge candidate has test MAE 121.37. The previous-year baseline therefore remains active. This single small COVID-era sequence is not evidence for broader promotion. No new compatible Karnataka district-year data was acquired, so the 2025 forecast is still not validated against actual outcomes. See `ml/reports/phase5/forecast-experiment.json`.

## Population, weather and spatial-temporal investigation

- Current contemporaneous population denominators matched to the 38 police jurisdictions were not acquired. Older Census districts, city police units and railway reporting cannot be divided without a verified, nonoverlapping crosswalk. A compatibility gate rejects mismatched years, boundaries or overlapping units; no population-adjusted rates are displayed.
- Karnataka collision dates/time and consistent historical weather are unavailable in the current annual aggregates. Current representative-point weather cannot substitute for historical accident exposure. No weather variables enter count predictions.
- As a separate descriptive GB analysis, 2023 recorded weather and severity have Cramer's V **0.04366** among reported injury collisions. This is a small conditional association, not a causal effect or a risk of driving in rain. There is no exposure denominator. Weather-group counts and monthly counts are in `ml/reports/phase5/context-associations.json`.
- Existing Karnataka district-year map playback is retained. No exact crash locations, road-segment blackspots or geographically transferred GB predictions are introduced.

## Reproduction

Runtime and evidence display continue to use `requirements.lock.txt`. Optional model-training/dictionary tooling uses `requirements-research.lock.txt`, installed and checked on Windows Python 3.12; other platforms were not independently installed in this phase.

```bash
python -m pip install -r requirements-research.lock.txt
python -m data_pipeline.acquire_external --source stats19
python -m ml.severity.dictionary
# Intentional experiments only; do not retrain unchanged inputs routinely:
python -m ml.severity.train
python -m ml.severity.explain
python -m ml.research.forecast
python -m ml.research.intelligence
python raw/build_research_data.py
```

The GB research artifact and its dependency versions are separate from `naive-last-year` and the Lasso explanation model. Retraining is not performed on application startup, CI, page load or ordinary regression tests. The frozen offline research snapshot comes from the same versioned backend evidence.

## Verification

The first full Python run passed 49/49, including tests for feature leakage, temporal lags, invalid datasets, denominator compatibility, evidence synchronization, disabled serving, Assistant grounding and report/PDF correctness. `pip check` found no broken dependencies. The data-only pipeline retained 8 tables, zero errors and two existing warnings. Final browser and packaging results are appended after execution.

### Final executed QA

- Full regression suite after the source-checksum guard: **50/50 passed**. This adds a test rejecting a semantically unchanged CSV whose bytes no longer match the reviewed source manifest.
- Before that final import guard, the full clean exported source passed **49/49** without the raw GB corpus or local databases. Routine tests do not retrain the severity model or contact data sources.
- Backend browser suite: **86/86 passed**. Offline browser suite: **76/76 passed**. The expanded matrix covered **90 states per mode** (180 total), with no document-level horizontal overflow and no axe WCAG A/AA violations after fixes.
- Two additional mobile theme scans verified keyboard accessibility of a long offline Assistant conversation. The longer backend conversation exposed a missing focus target; adding a focusable labelled conversation region resolved it.
- Existing weather browser checks: **10/10 passed**, using the actual free provider and its failure-handling route.
- The new offline severity report initially referenced the wrong rendering helper; that runtime bug was fixed and both browser modes then verified its contents. Browser selectors were also updated to handle multiple Assistant messages and repeat uploads to the isolated QA database.
- Data pipeline: **8 tables, 0 errors, 2 existing warnings**. Frontend/browser JavaScript syntax, Python compilation and `pip check` passed.
- Offline site archive: **24 entries**, including the research snapshot, passed ZIP integrity checks. Clean export includes the real-data fixture, optional research lockfile and CI configuration, and excludes raw external corpus/databases.
- Stable count CSVs, original model artifacts and registry were compared against main and are unchanged. Main remains at e3442f41d7c2251015cadc0afa8aa40741b3c772.

No development changes were pushed, no merge into main was performed and no deployment or paid provider calls were made. Docker and cross-platform optional dependency installation were not repeated in this phase. CI configuration is updated locally but was not run on GitHub because develop was not pushed.
