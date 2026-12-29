# Separate GB accident-severity research evaluation

Contains public sector information licensed under the Open Government Licence v3.0.

Train: 2023. Model selection: 2024. Untouched test: 2025. Geography: Great Britain, not Karnataka.

| Model | Validation macro-F1 | Test macro-F1 | Fatal recall | Serious recall | Slight recall |
|---|---:|---:|---:|---:|---:|
| most-frequent | 0.2861 | 0.2830 | 0.0000 | 0.0000 | 1.0000 |
| decision-tree | 0.3208 | 0.3168 | 0.5650 | 0.1744 | 0.6059 |
| random-forest | 0.3353 | 0.3308 | 0.5389 | 0.2319 | 0.5975 |
| extra-trees | 0.3347 | 0.3304 | 0.5533 | 0.2354 | 0.5907 |
| xgboost | 0.3256 | 0.3212 | 0.5926 | 0.2540 | 0.5406 |
| catboost | 0.3290 | 0.3238 | 0.5898 | 0.2479 | 0.5544 |

Selected by validation: **random-forest**. Prediction serving: **disabled**. Comparison to dummy is not operational approval.

![Held-out confusion matrices](confusion-matrices.png)

## Limitations

- Not validated for India or Karnataka; no transfer claim.
- Only police-reported injury collisions, not all journeys or damage-only events.
- Serious/slight labels are subject to reporting-system changes; raw severity labels used, not adjusted estimates.
- Scores are uncalibrated after class weighting; not individual accident probabilities.
- Associations are not causes; scenario changes are not intervention effects.
- Single temporal validation and test split; spatial external validation remains outstanding.

## Deployment review

Fatal precision is 3.42% and serious recall is 23.19% on the test set. The classifier is an evaluated research artifact, not an operational or Karnataka-validated prediction service. This review follows the observed evaluation and is not presented as a predeclared numeric promotion threshold.
