# Separate Accident Severity Research

Phase 5 acquired official UK Department for Transport STATS19 collision-level data under the Open Government Licence. It did not obtain a usable Karnataka accident-level dataset or restore the original CatBoost project model. The Great Britain research is kept separate from district count forecasting.

Decision Tree, Random Forest, Extra Trees, XGBoost and CatBoost were evaluated with training-only class weights, chronological validation/test splits, macro-F1, per-class precision/recall and confusion matrices. Random Forest won validation, but held-out macro-F1 is 0.3308, fatal precision 3.42% and serious recall 23.19%. **Prediction serving remains disabled**, including for GB. No Karnataka severity Prediction form or severity scenario calculator is enabled.

The Severity Research page, ML Lab, Assistant and report/PDF generator expose the actual evidence and limitations in both backend and offline modes. Count predictions, Lasso explanations, What-If calculations and the active baseline are preserved.

- [Complete source, validation and methodology review](PHASE5_RESEARCH.md)
- [All model results and confusion matrices](../ml/reports/severity/EVALUATION.md)
- [Official-source hashes and quality profiles](../data/metadata/phase5/)

`GET /api/research` returns synchronized evidence; `GET /api/severity/status` explicitly reports prediction disabled. `POST /api/severity/predict` always returns HTTP 503 and never loads a model for live predictions. A high-level dummy comparison is not a clinical/operational safety or domain-transfer approval.
