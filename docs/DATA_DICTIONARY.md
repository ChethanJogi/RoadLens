# RoadLens — Data Dictionary

All datasets describe Karnataka road accidents at **district/unit** or **Bengaluru traffic police station** level. They are yearly aggregates, not single-incident records.

## 1. `karnataka_bengaluru_accidents_long.csv` (merged long table)

410 rows (190 district/unit rows + 220 station rows). One row per scope, region and year.

| Column | Type | Unit | Description |
|---|---|---|---|
| `scope` | text | — | `Karnataka district/unit` (2020–2024) or `Bengaluru station` (2018–2022) |
| `region` | text | — | District/unit name (38 values) or Bengaluru traffic police station name (44 values) |
| `zone` | text | — | Bengaluru Traffic Police zone; blank for Karnataka district/unit rows |
| `year` | integer | year | 2020–2024 for districts/units; 2018–2022 for stations |
| `fatal_crashes` | integer | crashes | Crashes with at least one death |
| `killed` | integer | people | People who died |
| `non_fatal_crashes` | integer | crashes | Crashes with injuries only |
| `injured` | integer | people | People injured |
| `total_crashes` | integer | crashes | All reported crashes (`fatal_crashes + non_fatal_crashes`, checked) |
| `source` | text | — | Karnataka State Police via OpenCity, or Bengaluru Traffic Police via OpenCity |

Missing values: Vijayanagara 2020 and 2021 (district formed in 2021); some station fatal breakdowns are blank where the source table has no value. Blanks are never replaced with zero in the source file.

## 2. `karnataka_accident_features_long.csv` (feature table)

1,444 rows = 38 units × 19 categories × 2 years (2023, 2024). One row per region, year, feature group and feature.

| Column | Type | Description |
|---|---|---|
| `scope` | text | Always `Karnataka district/unit` |
| `region` | text | District/unit name |
| `year` | integer | 2023 or 2024 |
| `feature_group` | text | `cause`, `junction` or `vehicle` |
| `feature` | text | Machine name, e.g. `overspeeding`, `t_junction`, `motorised_two_wheeler` |
| `feature_label` | text | Display name, e.g. `Over speeding` |
| `accidents` | integer | Crashes linked to this category |
| `killed` | integer | People killed in those crashes |
| `grievously_injured` | integer | People grievously injured |
| `minor_injured` | integer | People with minor injuries |
| `total_injured` | integer | Total injured (blank for some categories in the source) |
| `source` | text | KSP "Road Accidents in Karnataka" report 2023 or 2024 |

### Categories

| Group | Categories | Share base |
|---|---|---|
| `cause` | Over speeding, Drunken driving, Driving on wrong side, Jumping red light, Use of mobile phone | Share of all crashes in that year (43,062 in 2024) |
| `junction` | T-Junction, Y-Junction, Four arm junction, Staggered junction, Round about junction | Share of crashes **with a recorded junction type** (9,527 in 2024). Table is not complete |
| `vehicle` | Motorised two wheeler, Autorickshaw, Car/Jeep/Van/Taxi, Bus, Truck/Lorry, E-Rickshaw, Bicycle, Pedestrian, Others | Share of all crashes in that year. A crash can name more than one vehicle, so shares can add to more than 100% |

These features describe the **same year's** crashes. They are not model inputs (that would be circular).

## 3. `karnataka_bengaluru_accidents_with_features.csv` (wide table)

410 rows, 48 columns: the 10 columns of the long table, plus 38 feature columns for 2023 and 2024 only.

| Column pattern | Example | Meaning |
|---|---|---|
| `cause_<feature>_accidents` | `cause_overspeeding_accidents` | Crashes by cause in that district/unit and year |
| `junction_<feature>_accidents` | `junction_t_junction_accidents` | Crashes by junction type |
| `vehicle_<feature>_accidents` | `vehicle_pedestrian_accidents` | Crashes by vehicle type involved |
| `cause_<feature>_killed` | `cause_overspeeding_killed` | People killed, same breakdown |
| `junction_<feature>_killed` | `junction_t_junction_killed` | People killed, same breakdown |
| `vehicle_<feature>_killed` | `vehicle_pedestrian_killed` | People killed, same breakdown |

Feature columns are blank for 2018–2022 rows and for Bengaluru station rows.

## 4. Source extracts

| File | Rows | Description |
|---|---|---|
| `karnataka_district_2020_2023.csv` | 39 | District crash and death totals 2020–2023 as published (includes a TOTAL row). Source: Karnataka State Police / OpenCity |
| `btp_station_2018_2020.csv` | 44 | Bengaluru station tables 2018–2020, wide format (Fatal, Killed, Non-Fatal, Injured, Total Cases per year) |
| `btp_station_2021_2022.csv` | 45 | Bengaluru station tables 2021–2022, same format |

## 5. Model outputs

### `model_comparison_results.csv` (16 rows)

| Column | Description |
|---|---|
| `feature_set` | `Naive baseline`, `A: all 43 features`, `B: last-year totals only (5)`, `C: last-year features only (38)` |
| `model` | Baseline rule, Linear, RidgeCV, LassoCV, RandomForest, GradientBoosting |
| `R2` | Coefficient of determination on the 2024 leave-one-out test |
| `MAE` | Mean absolute error in crashes |
| `RMSE` | Root mean squared error in crashes |
| `median_abs_pct_error` | Median absolute percentage error |

### `model_predictions_2024.csv` (38 rows)

| Column | Description |
|---|---|
| `district` | District/unit name |
| `actual_2024_crashes` | Recorded 2024 total crashes |
| `pred_baseline_2023` | Baseline prediction = 2023 total crashes |
| `pred_best_model` | Lasso leave-one-out prediction for 2024 |
| `error_best` | `pred_best_model − actual_2024_crashes` |

## 6. Site-only values (in `data.js`)

| Value | Definition |
|---|---|
| Risk score | Percentile rank (0–1) of the 2024 leave-one-out predictions across 38 units |
| Risk band | High ≥ 0.70, Medium 0.40–0.70, Low < 0.40 |
| 2024 backtest | Leave-one-out Lasso prediction (each unit predicted by a model that never saw it) |
| Forecast 2025 | Full model trained on 2023→2024 pairs, applied to 2024 totals. Untested |
| Map areas | 30 district polygons (2011 Census boundaries). City units and district units share a parent polygon. Karnataka Railways has no polygon |
| Heat layer | State view: district 2024 totals at district centre points. City zoom: station 2018–2022 totals at station points. Approximate |

## 7. Sources and usage

| Data | Source | Period | Notes |
|---|---|---|---|
| District/unit crash totals | Karnataka State Police reports via OpenCity | 2020–2024 | Public open data |
| Cause/junction/vehicle tables | KSP "Road Accidents in Karnataka" 2023 and 2024 reports via OpenCity | 2023–2024 | Annexure tables |
| Bengaluru station totals | Bengaluru Traffic Police station tables via OpenCity | 2018–2022 | City only |
| District boundaries | datta07/INDIAN-SHAPEFILES (2011 Census set) | 2011 | 30 districts; newer districts not split |
| Station and area points | OpenStreetMap Nominatim lookups | — | Approximate centres, not exact locations |
| Basemap tiles | Esri public services | — | Online only, with attribution |

## 8. Known data quality notes

See `docs/DATA_QUALITY_REPORT.md` for the machine check results. Main points:

- One extra name variant `Kalaburagi city` exists in the feature file besides `Kalaburagi City`; the checks flag it. The site uses the exact totals names.
- No negative counts; no duplicate keys; `fatal_crashes + non_fatal_crashes = total_crashes` holds on every complete row.
- No population or vehicle registration denominator data exists in the project.

## 9. New columns and files after the upgrade

- `files/model_comparison_results.csv` (regenerated by `ml/train.py`): adds `WAPE` and `Bias` (mean signed error, predicted − actual) to the earlier columns. Sets A (baseline LOO), B (Lasso 5-input LOO) and C (all methods) stay; chronological results are in `ml/artifacts/metrics.json` and the site lab.
- `files/model_predictions_2024.csv`: now `district, actual_2024_crashes, pred_baseline_2023, pred_best_model, error_best, pred_lasso_forecast_2025, pred_preferred_forecast_2025`. `pred_preferred_forecast_2025` = 2024 actual (previous-year baseline); `pred_lasso_forecast_2025` = Lasso research forecast.
- `data/raw/*.csv` — byte-identical snapshot of the six source CSVs in `files/`; hashes in `data/metadata/dataset_versions.json`.
- `data/processed/district_features_processed.csv` — 1,444 feature rows (38 units × 19 categories × 2 years) with canonical unit id and display name.
- `data/metadata/sources.json` — source registry (publisher, URL, date, licence, coverage, definitions, known gaps).
- `data/metadata/quality_report.json` / `docs/DATA_QUALITY_REPORT.md` — 8 tables, errors/warnings, missing-value analysis.
- `ml/artifacts/metrics.json` — LOO comparison, chronological rolling-origin folds, deployed metrics, per-district errors. Non-finite values are `null`.
- `ml/artifacts/registry.json` — models with version, metrics, path, active flag and change history.
