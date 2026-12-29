# RoadLens — Known Limitations

These limits are real and are shown on the site where relevant.

## Data limits

1. **Karnataka yearly totals only.** Local files are district and station aggregates. Separate Great Britain STATS19 collision records support research only; no Karnataka crash-level prediction or exact accident map is enabled.
2. **No population or vehicle counts.** Risk reflects district size, not crashes per person or per vehicle. Crashes per lakh people are not shown because the denominator does not exist in the data.
3. **Two feature years.** Cause, junction and vehicle tables exist only for 2023 and 2024. Deep learning, multi-year feature trends or long rolling-origin tests are not possible.
4. **Feature tables cover the same year as the target.** Using same-year causes or vehicles to predict the same year's total would be circular. They are shown for analysis, not used as model inputs.
5. **Junction table is incomplete.** In 2024, only 9,527 of 43,062 crashes have a recorded junction type. Junction shares use that smaller base.
6. **Vehicle shares overlap.** One crash can involve more than one vehicle type, so vehicle shares can add to more than 100%.
7. **2020 is low** because of COVID-19 travel limits. Trend comparisons should note this.
8. **Missing early years.** Vijayanagara has no 2020–2021 data (district formed in 2021).
9. **Name variant in feature file.** `Kalaburagi city` appears as an extra name next to `Kalaburagi City`; the data-quality report flags it.
10. **No official road-segment blackspots.** The top-10 fatal station list ranks police-station areas by fatal crashes (2018–2022). It is not an official blackspot list.

## Model limits

11. **The baseline wins.** "Same as last year" has lower error (2024 backtest MAE 62.4, RMSE 87.0; chronological rolling-origin MAE 62.4) than every trained model (best trained: Lasso, MAE 79.2, RMSE 125.2; chronological test best trained: gradient boosting 116.7). The preferred 2025 forecast is therefore the previous-year baseline (43,062). The site says this plainly.
12. **R² is not accuracy.** R² 0.98 comes mostly from Bengaluru being much larger than other units. MAE and median error are the better guides.
13. **Lasso uses one input.** `total_crashes` is the only feature with a non-zero coefficient. The model is close to a scaled copy of last year's total. Fatal crashes, killed, injured and non-fatal crashes have zero weight.
14. **Small test set.** 38 units, one forecast step (2023 → 2024). Results have wide uncertainty.
15. **Leave-one-out vs full model.** Backtest numbers use the leave-one-out model; explanations use the full-data model. They are labelled separately. Small differences are expected.
16. **2025 forecast is untested.** No compatible 2025 actual district table has been acquired and validated in this release. The preferred forecast is "same as 2024" (43,062 total); the Lasso research forecast (42,699 total; 4,619 for Bengaluru City) applies the full Lasso model to 2024 inputs. Recent 2025 accident reports, when added, will show which was closer.
16a. **Chronological test uses 2 inputs.** Rows for 2020–2022 contain only total crashes and people killed, so the rolling-origin test cannot use injured, fatal-crash or non-fatal-crash inputs. The 5-input comparison is leave-one-out 2023→2024 only, which is cross-sectional and not proof of future performance.
16b. **Negative binomial failed** in the leave-one-out track (recorded as failed in `ml/artifacts/metrics.json`); Poisson and NB are far worse than the baseline.
17. **Error band is descriptive.** Prediction ± RMSE is the backtest RMSE. It is not a calibrated confidence interval.
18. **Associations, not causes.** Feature contributions show the model's arithmetic. They do not prove that a cause led to a crash, and the model's zero weights do not mean a factor is unimportant in real life.
19. **Risk score is relative.** It is a percentile rank of predictions across 38 units, not a probability. "High risk" means high within Karnataka, not a crash chance.
20. **Counts, not severity.** The model predicts total crashes. It does not predict deaths, severity class or the chance that any single trip ends in a crash.

## Map limits

21. **Old boundaries.** Map uses 30 district polygons from 2011. Vijayanagara sits inside Ballari; newer districts are not split.
22. **Shared polygons.** City units (for example Bengaluru City, Mysuru City, Mangaluru City) share the parent district polygon. The panel lists every unit inside.
23. **Approximate points.** Station dots, hotspot dots, district centres and heat points are approximate locality centres, not exact station or junction coordinates. They are never presented as exact crash locations.
24. **Heat layer mixes periods.** At state view the heat layer uses district totals for 2024; at city zoom it uses station totals for 2018–2022. The map labels this. Do not compare the two views directly.
25. **Karnataka Railways** is in the totals but has no polygon.
26. **Basemaps need internet.** Esri tiles are fetched online. The map area is empty without a connection.
27. **No route risk, road-segment heat or 3D view.** These need road-level data that the project does not have.

## Application and security limits

28. **Offline demo mode has demo authentication only.** In the static download (or plain static server) passwords live in plain text in browser localStorage. Use that mode for local demonstration only. Backend mode uses scrypt hashes, server sessions, CSRF and audit; see `docs/SECURITY.md`.
29. **Public chart pages still compute in the browser.** In backend mode, sign-in, accounts, notices, audit, uploads, jobs and model promotion use the API, and `/api/predict|explain|simulate|assistant/query|reports/generate` exist and are tested. The visual pages still read the generated `data.js` (same ML artifacts, so values agree). Moving every page to API calls is a future step.
30. **Rate limiter is in memory per process.** Several uvicorn workers or replicas need proxy-level limits or a shared store. SQLite suits a single instance; PostgreSQL is a future step for concurrent production load.
31. **No email verification, password reset by email, or MFA.** Admins create accounts and can reset passwords.
32. **Optional LLM assistant path is not live-tested.** It is off unless `GEMINI_API_KEY` or `OPENAI_API_KEY` is set in the server environment; without a key the deterministic assistant answers. No key is included and no paid service was used.
33. **Docker and CI files were not executed in the development sandbox.** Docker was unavailable; the GitHub Actions workflow and `tests/browser/acceptance.mjs` need a first run on your side (`docs/TESTING.md`).
34. **Dependency versions were not audited** with `pip-audit` here.
35. **Dependencies for stronger models were not installed.** XGBoost, CatBoost, LightGBM and ARIMA were not justified for 38 units and at most 4 transitions.
36. **No crash-level severity model.** The original severity dataset is not in the repository; nothing was fabricated (`docs/SEVERITY_CLASSIFICATION.md`).
37. **No guarantees.** RoadLens is a student research project. It does not guarantee accident prevention, safer routes, or exact forecasts.

## Phase 5 research limits

Official newer local tables could not be acquired (HTTP 403/source access errors), so no new local values are integrated. The GB classifier is not validated for Karnataka and its minority-class performance is too weak for enabled prediction serving. Population denominators must match year and police jurisdictions, and annual local counts cannot be joined to current weather as historical collision exposure. See [the Phase 5 review](PHASE5_RESEARCH.md).
