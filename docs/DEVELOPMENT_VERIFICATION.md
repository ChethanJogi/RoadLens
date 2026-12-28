# RoadLens development verification

## Runtime integration

Backend mode reads per-unit backtests and forecasts through `/api/predict`, exact linear contributions through `/api/explain`, and hypothetical scenarios through `/api/simulate`. The scenario request waits for typing to settle, and stale responses cannot overwrite a newer selection. Reports render structured server results in the existing printable view. Explorer loads the selected table and keeps sorting, filtering, pagination and export in the browser. Offline mode uses the bundled equivalents.

The product views compare the server’s data version, explanation model version and preferred forecast ID with the bundled release before mixing responses with snapshot detail. The map geometry, historical polygon series and summary comparison tables remain part of that snapshot. Update the data version and regenerate the site when publishing new source data. Keep model artifacts and the site bundle from the same build.

The primary district selection is shared across study views and explanation reports. A map polygon covering multiple reporting units retains the current unit when it belongs to that polygon. Otherwise it selects the first listed unit. Historical map years carry over to compatible Explorer tables. At lower zoom levels, station dots are grouped by projected map position. Cluster totals count station areas. Individual markers at close zoom represent approximate locality centres. Historical colour playback uses district counts and a fixed scale. Normal wheel scrolling moves the page around the embedded map. Full screen allows wheel zoom.

The admin panel can stage a CSV for validation, see its status and review training jobs. Uploads remain separate from the public data release. Optional provider rephrasing receives the verified answer and provenance without the raw user question. The deterministic answer remains the primary API answer. External providers were disabled during verification.

## Data candidates and validation limits

- **Bengaluru Traffic Police.** The publisher catalog includes station CSVs for 2023, 2024 and 2025. The 2023 resource lists crash and person counts. The 2024 and 2025 resources list total, fatal and non-fatal crashes without person counts. All three CSV download URLs returned HTTP 403 during this review. No row counts, joins, totals or jurisdiction changes could be verified. Keep the deployed station series at 2018–2022 until the raw CSVs are accessible. [Publisher catalog](https://data.opencity.in/dataset/bengaluru-road-crashes-data) [2023 schema](https://www.data.opencity.in/dataset/bengaluru-road-crashes-data/resource/8f0f281c-2cb6-4491-ac76-d1874ce38583) [2024 schema](https://www.data.opencity.in/dataset/bengaluru-road-crashes-data/resource/e59bc255-7b94-49df-b934-9b40fb2cc741) [2025 schema](https://www.data.opencity.in/dataset/bengaluru-road-crashes-data/resource/cf9acd17-f593-45b6-9b98-d3eab9d81143)
- **Karnataka State Police.** The available catalog and report identify an official 2024 KSP dataset. The source search did not confirm a 2025 annual district/unit table with comparable definitions and coverage. Bengaluru Traffic Police station and city series use a different reporting scope and cannot validate the statewide 2025 forecast. [Karnataka catalog](https://data.opencity.in/dataset/road-accidents-in-karnataka)
- **Severity classification.** The adjacent `traffic-accident-prediction` folder is empty in this workspace. No original code, labeled crash records or saved severity model were available. Severity remains separate from the count forecasts.

Before appending candidate station records, check station identity and jurisdiction across adjacent years, aggregate rows and duplicates, non-negative whole counts, fatal plus non-fatal totals and reconciliation to the source’s city aggregates. Keep missing person counts blank. Treat any newly mapped points as approximate locations and require a documented coordinate provenance.

## Forecast check

An exploratory fixed rule averaged the most recent count and the median of the available prior counts for each unit. Each target year used only years before that target and the same complete district/unit rows as the rolling-origin comparison. MAE is measured in crashes per unit.

| Evaluation | Previous-year baseline | Latest count averaged with past median |
|---|---:|---:|
| 2022 | 157.92 | 158.20 |
| 2023 | 109.42 | 162.46 |
| 2024 | 62.37 | 89.97 |
| 2022–2024 pooled | 109.48 | 136.69 |

The rule was an exploratory check and was not promoted. The previous-year baseline remains preferred. The per-unit API publishes a descriptive ± RMSE backtest band with its lower endpoint floored at zero. This band does not establish future coverage.

## Tests executed

- Windows Python suite using the existing virtual environment and temporary SQLite databases. **28 tests passed.**
- Chrome acceptance on temporary localhost servers. **48 backend-mode checks and 42 offline checks passed.** Covered the five API products, admin CSV upload, historical playback, station clusters, shared filters, and the mobile Explorer after resizing.
- JavaScript syntax checks for five frontend files and the browser acceptance script. Python compilation checks for `backend` and `ml`.
