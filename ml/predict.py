"""Deployed model outputs and scenario validation shared by the site builder and the API."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .evaluate import metric_summary
from .explain import FEATURES, decompose, linear_explanation
from .preprocessing import load_config, load_district_totals, transition_frame
from .train import fit_deployed_lasso, loo_predictions, make_estimator

LABELS = ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']


def run_deployed_model(dist: pd.DataFrame | None = None, cfg: dict | None = None) -> dict:
    """Reproduce the deployed RoadLens model outputs.

    - 2024 backtest: leave-one-out Lasso on 2023 inputs -> 2024 target (38 units).
    - Lasso forecast 2025: full Lasso (fitted on 2023 -> 2024) applied to 2024 inputs.
    - Preferred forecast 2025: previous-year baseline (same as 2024), kept because no
      trained model beats it in chronological testing.
    """
    cfg = cfg or load_config()
    seed = cfg['seed']
    features = cfg['features']
    dist = dist if dist is not None else load_district_totals()
    X23, y24, _ = transition_frame(dist, 2023, 2024, features)
    units = list(y24.index)
    X23v = X23.to_numpy(dtype=float)
    y24v = y24.to_numpy(dtype=float)

    pred_loo = loo_predictions(lambda: make_estimator('lasso', seed=seed, mode='loo'), X23v, y24v)
    model = fit_deployed_lasso(X23v, y24v, seed=seed)
    lasso = model.named_steps['model']

    d24 = dist[dist['year'] == 2024].set_index('region').loc[units]
    X24 = d24[features].apply(pd.to_numeric, errors='coerce').fillna(0.0).astype(float)
    X24v = X24.to_numpy(dtype=float)
    future_lasso = np.maximum(model.predict(X24v), 0.0)
    future_baseline = X24v[:, 0].copy()

    explain = linear_explanation(model, features)
    # exact decomposition check on the first unit
    check = decompose(explain, X23v[0])['prediction']
    model_check = float(model.predict(X23v[0:1])[0])
    if abs(check - model_check) > 0.05:
        raise AssertionError(f'explanation does not match model: {check} vs {model_check}')

    input_range = {}
    for j, f in enumerate(features):
        col = X23v[:, j]
        input_range[f] = {'min': int(col.min()), 'max': int(col.max()),
                          'p95': int(round(float(np.percentile(col, 95))))}

    metrics_lasso = metric_summary(y24v, pred_loo)
    metrics_base = metric_summary(y24v, X23v[:, 0])
    return {
        'units': units, 'features': features, 'X23': X23, 'X24': X24, 'y24': y24v,
        'pred_loo': pred_loo, 'pred_full_2024': model.predict(X23v),
        'future_lasso': future_lasso, 'future_baseline': future_baseline,
        'metrics_lasso': metrics_lasso, 'metrics_base': metrics_base,
        'model': model, 'alpha': round(float(lasso.alpha_), 4), 'explain': explain,
        'input_range': input_range,
        'seed': seed,
        'train': {
            'units': len(units), 'featureYear': 2023, 'targetYear': 2024,
            'features': len(features), 'cv': 5, 'seed': seed,
            'pipeline': 'StandardScaler -> LassoCV(cv=5, random_state=42)',
            'featuresList': features,
        },
    }


def validate_scenario(payload: dict, input_range: dict | None = None) -> dict:
    """Strict validation for What-If scenario inputs.

    Rules: all five counts present, finite, integer, >= 0; fatal + non-fatal = total;
    soft warnings when a value is outside the training range (2023 inputs).
    """
    errors, warnings, values = [], [], {}
    for f in FEATURES:
        if f not in payload or payload[f] is None or payload[f] == '':
            errors.append(f'{f} is required')
            continue
        v = payload[f]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            try:
                v = float(v)
            except Exception:
                errors.append(f'{f} must be a number')
                continue
        if not math.isfinite(v):
            errors.append(f'{f} must be a finite number')
            continue
        if float(v) != int(v):
            errors.append(f'{f} must be a whole number')
            continue
        if v < 0:
            errors.append(f'{f} must be 0 or more')
            continue
        if v > 10_000_000:
            errors.append(f'{f} is unrealistically large')
            continue
        values[f] = int(v)
    if not errors and values.get('fatal_crashes', 0) + values.get('non_fatal_crashes', 0) != values.get('total_crashes'):
        errors.append('fatal_crashes + non_fatal_crashes must equal total_crashes')
    if not errors and input_range:
        for f in FEATURES:
            r = input_range.get(f)
            if r and values[f] > r['max']:
                warnings.append(f"{f} ({values[f]:,}) is above the highest training value ({r['max']:,}, 2023)")
            elif r and values[f] < r['min']:
                warnings.append(f"{f} ({values[f]:,}) is below the lowest training value ({r['min']:,}, 2023)")
    return {'ok': not errors, 'errors': errors, 'warnings': warnings, 'values': values}


def scenario_prediction(explain: dict, values: dict) -> dict:
    d = decompose(explain, values)
    return {
        'prediction': d['prediction'],
        'intercept': d['intercept'],
        'contributions': [
            {'feature': f, 'value': v, 'coef': explain['coef'][j],
             'contribution': d['contributions'][j]}
            for j, (f, v) in enumerate(zip(explain['features'], d['values']))
        ],
        'zero_weight_features': d['zero_weight_features'],
    }
