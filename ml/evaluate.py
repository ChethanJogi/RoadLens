"""Model evaluation: metrics, cross-sectional leave-one-out and chronological rolling-origin."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import feature_sets
from .preprocessing import (
    history_table, load_config, load_district_totals, prior_values, stacked_training, transition_frame,
)
from .train import MODEL_LABELS, TIME_SERIES_MODELS, TRAINED_MODELS, loo_predictions, make_estimator

SET_LABELS = {
    'A: last-year features (totals + cause/junction/vehicle)': 'A: all 43 features',
    'B: last-year totals only (5)': 'B: last-year totals only (5)',
    'C: last-year cause/junction/vehicle only': 'C: last-year features only (38)',
}
LOO_MODELS_BY_SET = {
    'A': ['linear', 'ridge', 'lasso', 'random-forest', 'gradient-boosting'],
    'B': TRAINED_MODELS,
    'C': ['linear', 'ridge', 'lasso', 'random-forest', 'gradient-boosting'],
}


def metric_summary(y_true, y_pred) -> dict:
    """Regression metrics with honest handling of zeros and small samples.

    MAE, RMSE and bias (mean of predicted - actual) are in crashes.
    R2 needs at least two observations and a non-constant target; else None.
    MdAPE is the median absolute percentage error over rows with actual > 0.
    WAPE = sum|error| / sum|actual| * 100 over rows with actual > 0.
    """
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    err = y_pred - y_true
    n = int(len(y_true))
    out = {
        'n': n,
        'MAE': round(float(np.mean(np.abs(err))), 2) if n else None,
        'RMSE': round(float(np.sqrt(np.mean(err ** 2))), 2) if n else None,
        'Bias': round(float(np.mean(err)), 2) if n else None,
    }
    if n > 1 and float(np.var(y_true)) > 0:
        ss_res = float(np.sum(err ** 2))
        ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
        out['R2'] = round(1.0 - ss_res / ss_tot, 3)
    else:
        out['R2'] = None
    pos = y_true > 0
    ape = np.abs(err[pos]) / y_true[pos]
    out['MdAPE'] = round(float(np.median(ape)) * 100, 2) if pos.any() else None
    out['WAPE'] = round(float(np.sum(np.abs(err[pos]))) / float(np.sum(y_true[pos])) * 100, 2) if pos.any() else None
    return out


def chronological_transitions(cfg: dict | None = None) -> list[tuple[int, int]]:
    cfg = cfg or load_config()
    return [tuple(t) for t in cfg['chronological_transitions']]


def time_series_predict(name: str, dist: pd.DataFrame, input_year: int, target_year: int,
                        units, fallback: float) -> np.ndarray:
    """Per-unit time-series forecasts that only use years before the target year."""
    hist = history_table(dist, target_year - 1)
    preds = []
    for u in units:
        vals = prior_values(hist, u, target_year)
        if name == 'naive-last-year':
            p = vals[-1] if vals else fallback
        elif name == 'historical-mean':
            p = float(np.mean(vals)) if vals else fallback
        elif name == 'unit-linear-trend':
            if len(vals) >= 3:
                ys = np.arange(target_year - len(vals), target_year, dtype=float)
                slope, intercept = np.polyfit(ys, np.asarray(vals, dtype=float), 1)
                p = max(0.0, float(intercept + slope * target_year))
            else:
                p = float(np.mean(vals)) if vals else fallback
        else:
            raise ValueError(f'unknown time-series model: {name}')
        preds.append(p)
    return np.asarray(preds, dtype=float)


def run_loo_comparison(cfg: dict | None = None, include_negative_binomial: bool = True):
    """Cross-sectional leave-one-out on 2023 inputs -> 2024 target.

    This is NOT proof of future forecasting performance: units are not years.
    Kept because earlier RoadLens results were reported this way.
    """
    cfg = cfg or load_config()
    seed = cfg['seed']
    sets, y, units = feature_sets()
    rows, predictions = [], {}

    yv = y.to_numpy(dtype=float)
    naive_pred = sets['B: last-year totals only (5)']['total_crashes'].to_numpy(dtype=float)
    m = metric_summary(yv, naive_pred)
    rows.append({'feature_set': 'Naive baseline', 'model': 'Same as 2023 (previous year)',
                 'R2': m['R2'], 'MAE': m['MAE'], 'RMSE': m['RMSE'],
                 'median_abs_pct_error': m['MdAPE'], 'WAPE': m['WAPE'], 'bias': m['Bias']})
    predictions['baseline'] = naive_pred

    for set_label, X in sets.items():
        key = set_label[0]
        Xv = X.to_numpy(dtype=float)
        for name in LOO_MODELS_BY_SET.get(key, TRAINED_MODELS):
            if name == 'negative-binomial' and not include_negative_binomial:
                continue
            try:
                pred = loo_predictions(lambda n=name: make_estimator(n, seed=seed, mode='loo'), Xv, yv)
            except Exception as exc:  # keep the run going and record the failure honestly
                rows.append({'feature_set': SET_LABELS[set_label], 'model': MODEL_LABELS[name],
                             'R2': None, 'MAE': None, 'RMSE': None, 'median_abs_pct_error': None,
                             'WAPE': None, 'bias': None, 'note': f'evaluation failed: {exc}'})
                continue
            m = metric_summary(yv, pred)
            rows.append({'feature_set': SET_LABELS[set_label], 'model': MODEL_LABELS[name] if name != 'lasso' else 'LassoCV',
                         'R2': m['R2'], 'MAE': m['MAE'], 'RMSE': m['RMSE'],
                         'median_abs_pct_error': m['MdAPE'], 'WAPE': m['WAPE'], 'bias': m['Bias']})
            predictions[f"{key}:{name}"] = pred
    comp = pd.DataFrame(rows).sort_values('MAE', na_position='last').reset_index(drop=True)
    return comp, units, yv, predictions


def run_chronological(cfg: dict | None = None):
    """Expanding-window rolling-origin evaluation on last-year totals (feature set B).

    Folds (target year): 2022, 2023, 2024. For each fold the model is fitted only on
    transitions whose target year is earlier than the fold target. No tuning on the test fold.
    """
    cfg = cfg or load_config()
    seed = cfg['seed']
    features = cfg.get('chronological_features') or cfg['features']
    dist = load_district_totals()
    transitions = chronological_transitions(cfg)
    trained = TRAINED_MODELS + ['negative-binomial']
    names = TIME_SERIES_MODELS + [m for m in dict.fromkeys(trained)]
    fold_years = sorted({out_y for _, out_y in transitions})[1:]  # 2022, 2023, 2024

    per_fold = {target: {'units': [], 'actual': [], 'pred': {n: [] for n in names}, 'train_years': []} for target in fold_years}
    for target in fold_years:
        train_trans = [(i, o) for i, o in transitions if o < target]
        Xtr, ytr, _ = stacked_training(dist, train_trans, features)
        fallback = float(np.mean(ytr)) if len(ytr) else 0.0
        Xte, yte, _ = transition_frame(dist, target - 1, target, features)
        units = list(yte.index)
        fold = per_fold[target]
        fold['units'] = units
        fold['actual'] = list(map(float, yte.to_numpy()))
        fold['train_years'] = [o for _, o in train_trans]
        for n in TIME_SERIES_MODELS:
            fold['pred'][n] = list(map(float, time_series_predict(n, dist, target - 1, target, units, fallback)))
        for n in trained:
            try:
                est = make_estimator(n, seed=seed, mode='fixed')
                est.fit(Xtr.to_numpy(dtype=float), ytr.to_numpy(dtype=float))
                p = np.maximum(np.asarray(est.predict(Xte.to_numpy(dtype=float)), dtype=float), 0.0)
                fold['pred'][n] = list(map(float, p))
            except Exception:
                fold['pred'][n] = None  # failed on some fold

    rows = []
    for n in names:
        fold_rows = {}
        ok = True
        for target in fold_years:
            p = per_fold[target]['pred'][n]
            if p is None:
                ok = False
                break
            m = metric_summary(per_fold[target]['actual'], p)
            fold_rows[str(target)] = m
        if not ok:
            rows.append({'model': n, 'label': MODEL_LABELS[n], 'status': 'failed in at least one fold'})
            continue
        final = fold_rows[str(fold_years[-1])]
        pooled_actual = [v for t in fold_years for v in per_fold[t]['actual']]
        pooled_pred = [v for t in fold_years for v in per_fold[t]['pred'][n]]
        pooled = metric_summary(pooled_actual, pooled_pred)
        rows.append({
            'model': n, 'label': MODEL_LABELS[n],
            'test_year': fold_years[-1],
            'MAE': final['MAE'], 'RMSE': final['RMSE'], 'R2': final['R2'],
            'MdAPE': final['MdAPE'], 'WAPE': final['WAPE'], 'Bias': final['Bias'],
            'pooled_MAE': pooled['MAE'], 'pooled_RMSE': pooled['RMSE'], 'pooled_WAPE': pooled['WAPE'],
            'folds': fold_rows,
        })
    rows.sort(key=lambda r: (r.get('MAE') is None, r.get('MAE', 1e18)))
    for i, r in enumerate(rows, 1):
        r['rank_test_2024'] = i

    # district-wise / year-wise detail for the selected candidates
    baseline = next(r for r in rows if r['model'] == 'naive-last-year')
    trained_rows = [r for r in rows if r['model'] not in TIME_SERIES_MODELS and r.get('MAE') is not None]
    best_trained = min(trained_rows, key=lambda r: r['MAE']) if trained_rows else None
    beats = bool(best_trained and baseline['MAE'] is not None and best_trained['MAE'] < baseline['MAE'])
    return {
        'split': 'expanding-window rolling-origin: train on earlier transitions only; test folds 2022, 2023, 2024',
        'fold_years': fold_years,
        'models': rows,
        'baseline': baseline,
        'best_trained': best_trained,
        'trained_beats_baseline': beats,
        'selected_forecast_model': best_trained['model'] if beats else 'naive-last-year',
        'per_fold_predictions': per_fold,
    }


def district_errors(units, actual, pred) -> list[dict]:
    out = []
    for u, a, p in zip(units, actual, pred):
        out.append({'unit': u, 'actual': round(float(a), 1), 'predicted': round(float(p), 1),
                    'error': round(float(p) - float(a), 1),
                    'error_pct': round((float(p) - float(a)) / float(a) * 100, 1) if a else None})
    return out
