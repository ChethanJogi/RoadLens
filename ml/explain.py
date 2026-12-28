"""Exact linear explanations for the deployed Lasso model and the naive baseline."""
from __future__ import annotations

import numpy as np

FEATURES = ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']
LABELS = ['Crashes in previous year', 'People killed in previous year', 'People injured in previous year',
          'Fatal crashes in previous year', 'Non-fatal crashes in previous year']


def linear_explanation(pipeline, features: list[str] | None = None) -> dict:
    """Read mean, scale, coefficients and intercept from a fitted StandardScaler -> linear pipeline.

    prediction = intercept + sum(coef[j] * (x[j] - mean[j]) / scale[j])
    """
    features = features or FEATURES
    scaler = pipeline.named_steps['scaler']
    est = pipeline.named_steps['model']
    coef = np.ravel(est.coef_)
    intercept = float(np.ravel(est.intercept_)[0])
    return {
        'features': list(features),
        'mean': [round(float(v), 4) for v in scaler.mean_],
        'scale': [round(float(v), 4) for v in scaler.scale_],
        'coef': [round(float(c), 4) for c in coef],
        'intercept': round(intercept, 2),
    }


def decompose(explain: dict, values) -> dict:
    """values may be a dict keyed by feature or a sequence in explain['features'] order."""
    if isinstance(values, dict):
        x = [float(values[f]) for f in explain['features']]
    else:
        x = [float(v) for v in values]
    contrib = [explain['coef'][j] * (x[j] - explain['mean'][j]) / explain['scale'][j]
               for j in range(len(x))]
    full = explain['intercept'] + sum(contrib)
    rounded = [round(c, 2) if abs(c) >= 0.005 else 0.0 for c in contrib]
    return {'features': explain['features'], 'values': x, 'contributions': rounded,
            'intercept': explain['intercept'], 'prediction': round(full, 2),
            'zero_weight_features': [explain['features'][j] for j in range(len(x)) if abs(explain['coef'][j]) < 1e-9]}


def explain_baseline(values) -> dict:
    """The preferred forecast is the previous-year total, so its explanation is one term."""
    v = values['total_crashes'] if isinstance(values, dict) else values[0]
    return {'method': 'naive-last-year', 'prediction': float(v),
            'note': 'The preferred forecast copies the previous-year total. No feature weights are learned.'}
