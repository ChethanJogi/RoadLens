# RoadLens final upgrade audit

## 1. Workspace and runtime

The review used the existing Windows virtual environment and temporary databases. The full data and training pipeline ran in an isolated copy so it could rebuild artifacts and static data without modifying the running checkout. Browser tests used ports 18316 and 18317.

Git discovery from `RoadLens` resolves to an uncommitted repository rooted at the Windows user profile. Milestone commits require restoring or providing the project-scoped Git metadata. The older branch and baseline commit named in `PROJECT_AUDIT.md` could not be verified in this checkout.

## 2. Integration and maps

- FastAPI supplies overview statistics when the server and bundled data versions agree. The Assistant uses the backend in API mode. The offline site retains the local Assistant and bundled data.
- Historical district requests preserve missing counts as `null` and return an empty list for unavailable years. The district choropleth plays the 2020–2024 crash history on a fixed colour scale. Circles and hotspots retain their 2024 period. The heat layer combines 2024 districts and 2018–2022 stations, with the periods displayed on the map. Station locations are approximate locality centres.
- District Lasso explanations apply 2023 inputs to the 2024 target using the full research model. Custom explanation and scenario inputs use the 2024-to-2025 convention. Reported ± RMSE bands describe backtest error and provide no calibrated coverage guarantee.
- Detailed map content, predictions, the simulator, reports and the dataset explorer still rely on the bundled snapshot in the browser. Their API endpoints remain independently tested. Shared filters across pages and marker clustering remain open.

## 3. Data and model results

The isolated `scripts/run_pipeline.py` run validated eight tables with zero errors and two warnings, regenerated processed features and executed both ML evaluations and the static site builder. The builder can reuse the shipped 2011 geometry and prebuilt chart assets when their original build inputs are absent.

| Evaluation | Previous-year baseline MAE | Comparator MAE |
|---|---:|---:|
| 2024 chronological holdout | 62.37 | 116.70, gradient boosting |
| 2024 district leave-one-out | 62.37 | 79.19, Lasso |
| 2024 chronological holdout, exploratory drift rule | 62.37 | 88.82 |
| Pooled 2022–2024 holdouts, exploratory drift rule | 109.48 | 110.13 |

The drift rule adds half of the most recent annual change to the prior count, floors the result at zero and falls back to the prior count when a second observation is unavailable. It uses observations strictly before each target year. The reproduced 2025 totals are 43,062 for the preferred baseline and 42,699 for the Lasso research forecast. The 2025 forecasts remain unevaluated in this checkout.

### Source review

- The Karnataka State Police 2024 annual report confirms the deployed 2024 district/unit totals. The search did not confirm a subsequent annual district/unit table with matching definitions and coverage. [Karnataka State Police report](https://data.opencity.in/dataset/1df26ed7-573e-4b9e-8315-5d204736d254/resource/3676d409-a196-4c3f-8f72-7f657ed9eb43/download/road_accident_report_2024_1.pdf#page=53)
- Bengaluru Traffic Police reports provide newer city and division evidence, including the 2023 fatal-crash study and 2024 annual report. A station-level append still requires checking reporting periods, police jurisdictions, field definitions and redistribution terms. [2023 road safety report](https://data.opencity.in/dataset/7b6fab44-c380-4359-a8a9-01c8787acd57/resource/6c425f17-b19b-402f-a638-6b9cae856025/download/bigrs_2023_btp_roadsafetyreport_final_compressed.pdf) [2024 annual report](https://data.opencity.in/dataset/03d4d85b-7743-4af8-bc08-2155705688f3/resource/9ecd5c73-045e-4b39-93b9-0c5c9e1378b7/download/92622f36-6abd-4ac7-a0cb-1b096eaeaa7f.pdf)
- The adjacent `traffic-accident-prediction` directory was empty. No labeled severity dataset or CatBoost artifact was available for evaluation. Severity classification remains a separate research task.

## 4. Administration and verification

The automated suite covers authentication and existing demo sessions, authorization, dataset upload, reporting, prediction and model administration using a temporary SQLite database. Promotion now rejects evaluation-only models. Rollback can restore the baseline in a registry created by a previous release. Optional external Assistant providers were left unconfigured for verification.

On Windows, the 27 Python tests passed, `pip check` found no broken requirements, and the Chrome acceptance script passed 36 backend-mode checks and 32 offline-demo checks. All five frontend JavaScript files and the acceptance script passed syntax checks. The static download was rebuilt and all 23 entries were checked against the site directory.

Docker Compose configuration parsed locally. An unavailable Docker daemon prevented a container build and startup check. The GitHub workflow now includes Linux and Windows Python runs and Linux browser acceptance. Hosted execution requires a project-scoped checkout and GitHub publication approval.
