# RoadLens — Model Evaluation Report

Generated: 2026-12-27T08:41:20Z

## Task and data

- Task: District/unit next-year total crash count forecast. Target: `total_crashes`.
- Inputs (5): last-year `total_crashes`, `killed`, `injured`, `fatal_crashes`, `non_fatal_crashes`.
- District/unit totals 2020–2024 (38 units; Vijayanagara starts in 2022). Station tables end in 2022 and are not used for the count model.
- Seed: 42. Scaling and feature selection are fitted inside each training fold.
- Feature tables (cause/junction/vehicle) exist for 2023–2024 only and are examined in the cross-sectional comparison (sets A and C).
- 2020–2022 rows have only total crashes and people killed; fatal, non-fatal and injured counts start in 2023. Chronological training therefore uses those 2 inputs; the 5-input models are only evaluated leave-one-out on 2023 → 2024.

## Deployed models

- Active forecast model: `naive-last-year` — the naive previous-year baseline, because no trained model beats it.
- Explanation model: Lasso (`v1.0-lasso-2023-2024`), best trained model on the 2024 backtest. Keeps total_crashes; the other four inputs have weight 0.
- 2025 forecast totals: preferred baseline 43,062 crashes; Lasso research forecast 42,699 crashes. Untested: no 2025 actual data.

## 1. Chronological rolling-origin evaluation (inputs available in all years: total crashes, people killed)

expanding-window rolling-origin: train on earlier transitions only; test folds 2022, 2023, 2024.

| Rank | Model | MAE | RMSE | R² | MdAPE % | WAPE % | Bias | Pooled MAE |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | Same as last year (naive baseline) | 62.37 | 86.98 | 0.99 | 4.86 | 5.5 | 9.95 | 109.48 |
| 2 | Per-unit linear trend | 107.93 | 144.43 | 0.973 | 9.32 | 9.52 | 75.46 | 123.78 |
| 3 | Gradient Boosting | 116.7 | 139.6 | 0.975 | 11.56 | 10.3 | 80.8 | 130.28 |
| 4 | Ridge Regression | 123.46 | 181.93 | 0.957 | 10.55 | 10.89 | 107.24 | 122.4 |
| 5 | Lasso Regression | 124.43 | 193.07 | 0.951 | 9.41 | 10.98 | 108.62 | 119.83 |
| 6 | Linear Regression | 124.45 | 193.34 | 0.951 | 9.44 | 10.98 | 108.63 | 119.84 |
| 7 | Random Forest | 126.3 | 175.27 | 0.96 | 12.03 | 11.15 | 63.6 | 150.26 |
| 8 | Historical mean baseline | 145.96 | 241.84 | 0.924 | 8.38 | 12.88 | -125.0 | 167.93 |
| 9 | Poisson Regression | 396.8 | 1436.89 | -1.697 | 13.85 | 35.02 | 283.55 | 274.94 |
| 10 | Negative Binomial Regression | 1075.57 | 5332.58 | -36.149 | 10.66 | 94.91 | 986.69 | 588.2 |

Selection: **naive-last-year** (best 2024 test MAE; baseline MAE 62.37, best trained MAE 116.7).

### Year-wise performance (MAE by test year)

| Model | 2022 | 2023 | 2024 |
|---|---:|---:|---:|
| Same as last year (naive baseline) | 157.92 | 109.42 | 62.37 |
| Per-unit linear trend | 158.47 | 105.85 | 107.93 |
| Gradient Boosting | 151.26 | 123.44 | 116.7 |
| Ridge Regression | 159.96 | 84.77 | 123.46 |
| Lasso Regression | 151.64 | 84.25 | 124.43 |
| Linear Regression | 151.63 | 84.29 | 124.45 |
| Random Forest | 183.22 | 142.13 | 126.3 |
| Historical mean baseline | 158.47 | 199.11 | 145.96 |
| Poisson Regression | 231.57 | 195.3 | 396.8 |
| Negative Binomial Regression | 284.45 | 396.58 | 1075.57 |

## 2. Cross-sectional leave-one-out, 2023 → 2024

Each unit is predicted by a model fitted on the other 37 units. This is not proof of future forecasting performance; units are not years.

| Feature set | Model | R² | MAE | RMSE | MdAPE % | WAPE % | Bias |
|---|---|---:|---:|---:|---:|---:|---:|
| Naive baseline | Same as 2023 (previous year) | 0.99 | 62.37 | 86.98 | 4.86 | 5.50 | 9.95 |
| B: last-year totals only (5) | LassoCV | 0.98 | 79.19 | 125.20 | 6.12 | 6.99 | 13.16 |
| B: last-year totals only (5) | Linear Regression | 0.98 | 79.46 | 130.01 | 5.68 | 7.01 | 12.87 |
| B: last-year totals only (5) | Ridge Regression | 0.98 | 80.54 | 130.03 | 5.86 | 7.11 | 15.57 |
| A: all 43 features | LassoCV | 0.98 | 84.69 | 117.25 | 7.80 | 7.47 | 3.48 |
| C: last-year features only (38) | LassoCV | 0.98 | 102.27 | 129.86 | 8.81 | 9.03 | -5.40 |
| B: last-year totals only (5) | Gradient Boosting | 0.82 | 156.15 | 371.97 | 9.09 | 13.78 | -23.15 |
| B: last-year totals only (5) | Random Forest | 0.80 | 161.12 | 396.35 | 8.16 | 14.22 | -45.64 |
| A: all 43 features | Gradient Boosting | 0.76 | 180.45 | 432.28 | 10.39 | 15.92 | -49.63 |
| A: all 43 features | Random Forest | 0.74 | 188.15 | 442.48 | 9.96 | 16.60 | -54.55 |
| C: last-year features only (38) | Gradient Boosting | 0.74 | 215.68 | 449.65 | 13.53 | 19.03 | -59.03 |
| C: last-year features only (38) | Random Forest | 0.71 | 219.37 | 469.67 | 14.02 | 19.36 | -66.90 |
| A: all 43 features | Ridge Regression | 0.28 | 231.12 | 743.77 | 11.42 | 20.40 | -128.05 |
| C: last-year features only (38) | Ridge Regression | 0.14 | 235.41 | 813.17 | 9.34 | 20.77 | -125.71 |
| C: last-year features only (38) | Linear Regression | -1.44 | 547.62 | 1367.12 | 19.06 | 48.32 | 102.13 |
| A: all 43 features | Linear Regression | -2.61 | 662.66 | 1661.83 | 35.96 | 58.48 | -251.71 |
| B: last-year totals only (5) | Poisson Regression | -11.06 | 722.12 | 3038.36 | 21.91 | 63.72 | 486.92 |
| B: last-year totals only (5) | Negative Binomial Regression | — | — | — | — | — | — |

## 3. Notes and limitations

- MdAPE and WAPE use rows with actual crashes > 0; zero-count rows stay in MAE, RMSE and bias.
- Hyperparameters are fixed in the chronological test (no tuning on the test fold). The LOO table keeps the CV-tuned variants for comparability with earlier RoadLens results.
- R² is not accuracy. It is high mostly because Bengaluru is very large.
- Cronological training has only 1–3 earlier transitions per fold (37–109 rows). Results are fragile and must be read with that in mind.
- No trained model beats the previous-year baseline, so the baseline is the preferred forecast. Lasso is kept as the best trained model for explanations and the What-If Simulator.
- XGBoost, LightGBM, CatBoost and ARIMA/SARIMAX were not installed or used: too few rows per unit and per year to justify them.
- Error bands are descriptive (± RMSE), not calibrated confidence intervals.
