# RoadLens — Separate Accident Severity Classification (not implemented: dataset not available)

The RoadLens count model predicts **next-year district total crashes** from yearly aggregates. It is not a severity classifier.

## Dataset check performed

The repository was searched for crash-level records with severity labels (Slight / Serious / Fatal) and for any saved severity model artifacts:

- `files/*.csv` contain only yearly aggregates: district/unit totals 2020–2024 (38 units), Bengaluru station totals 2018–2022 (44 stations), and cause/junction/vehicle tables for 2023–2024.
- `raw/` has build scripts, source PDFs and map files; no crash-level table.
- No model artifacts for a severity classifier exist in the repository.

**Result: the original severity dataset and model artifacts are not available in this repository.** Per the project rules, no severity module was implemented and no synthetic crash-level data was created.

## If you still have the original dataset

Place the original file (do not share personal data; anonymise where required) in `data/raw/severity/` with a data dictionary, then evaluate it as a separate task:

- Models: Decision Tree, Random Forest, Extra Trees, XGBoost, CatBoost (install only the libraries actually used).
- Labels: only the classes present in the data (for example Slight, Serious, Fatal). Report the real class counts and imbalance.
- Metrics: accuracy, macro-F1, weighted-F1, per-class precision/recall, confusion matrix, probability calibration (reliability curve / Brier score) where probabilities are produced.
- Leakage guards: exclude post-accident fields (for example treatment, hospital, compensation or investigation outcome); exclude identifiers. Use only information known at the time of the crash or before it.
- Class weighting or resampling only inside the training folds. Chronological or grouped train/validation/test split when a date or location grouping exists.
- Keep it separate from the district count forecast. Do not merge the severity table with the Karnataka aggregate tables as if they described the same population.
- Report baseline comparisons (most-frequent class and a simple decision rule) next to every model.

## How it would appear in RoadLens

A separate page and API endpoint (`/api/severity/predict`) would be added only after the dataset is available and the evaluation is done. The ML Lab would show it as a separate task, not mixed with the count forecast.
