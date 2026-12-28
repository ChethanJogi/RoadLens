"""Model definitions and fitting helpers. Reproducible seeds come from config."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Lasso, LassoCV, LinearRegression, PoissonRegressor, Ridge, RidgeCV
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import load_config

try:  # statsmodels is only needed for negative binomial regression
    import statsmodels.api as sm
    from statsmodels.discrete.discrete_model import NegativeBinomial
    HAS_STATSMODELS = True
except Exception:  # pragma: no cover - optional dependency
    HAS_STATSMODELS = False


class NegativeBinomialRegressor(RegressorMixin, BaseEstimator):
    """Small sklearn-style wrapper around statsmodels NegativeBinomial (NB2) GLM.

    The dispersion (alpha) is estimated by maximum likelihood together with the coefficients.
    """

    def __init__(self, maxiter: int = 100):
        self.maxiter = maxiter

    def get_params(self, deep: bool = True) -> dict:
        return {'maxiter': self.maxiter}

    def set_params(self, **params):
        for k, v in params.items():
            setattr(self, k, v)
        return self

    def fit(self, X, y):
        import warnings
        if not HAS_STATSMODELS:
            raise RuntimeError('statsmodels is not installed')
        Xc = sm.add_constant(np.asarray(X, dtype=float), has_constant='add')
        model = NegativeBinomial(np.asarray(y, dtype=float), Xc, loglike_method='nb2')
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            self.result_ = model.fit(disp=0, maxiter=self.maxiter, method='bfgs')
        return self

    def predict(self, X):
        Xc = sm.add_constant(np.asarray(X, dtype=float), has_constant='add')
        return np.maximum(np.asarray(self.result_.predict(Xc), dtype=float), 0.0)


MODEL_LABELS = {
    'naive-last-year': 'Same as last year (naive baseline)',
    'historical-mean': 'Historical mean baseline',
    'unit-linear-trend': 'Per-unit linear trend',
    'linear': 'Linear Regression',
    'ridge': 'Ridge Regression',
    'lasso': 'Lasso Regression',
    'poisson': 'Poisson Regression',
    'negative-binomial': 'Negative Binomial Regression',
    'random-forest': 'Random Forest',
    'gradient-boosting': 'Gradient Boosting',
}

TRAINED_MODELS = ['linear', 'ridge', 'lasso', 'poisson', 'negative-binomial', 'random-forest', 'gradient-boosting']
TIME_SERIES_MODELS = ['naive-last-year', 'historical-mean', 'unit-linear-trend']


def make_estimator(name: str, seed: int = 42, mode: str = 'fixed'):
    """Return an unfitted estimator. mode='loo' uses CV-tuned variants for comparability
    with earlier RoadLens results; mode='fixed' uses documented fixed hyperparameters
    (no tuning on test folds) for chronological evaluation."""
    if name == 'linear':
        return make_pipeline(StandardScaler(), LinearRegression())
    if name == 'ridge':
        if mode == 'loo':
            return make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 30)))
        return make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    if name == 'lasso':
        if mode == 'loo':
            return make_pipeline(StandardScaler(), LassoCV(cv=5, random_state=seed, max_iter=50000))
        return make_pipeline(StandardScaler(), Lasso(alpha=0.1, max_iter=50000))
    if name == 'poisson':
        return make_pipeline(StandardScaler(), PoissonRegressor(alpha=0.01, max_iter=1000))
    if name == 'negative-binomial':
        return make_pipeline(StandardScaler(), NegativeBinomialRegressor())
    if name == 'random-forest':
        return RandomForestRegressor(n_estimators=500, random_state=seed, max_features='sqrt')
    if name == 'gradient-boosting':
        return GradientBoostingRegressor(n_estimators=200, max_depth=2, learning_rate=0.05, random_state=seed)
    raise ValueError(f'unknown model: {name}')


def loo_predictions(make_model, X, y) -> np.ndarray:
    """Leave-one-out predictions. The model (including scaling) is fitted on n-1 rows."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    pred = np.zeros(len(y))
    for i in range(len(y)):
        mask = np.ones(len(y), dtype=bool)
        mask[i] = False
        m = make_model()
        m.fit(X[mask], y[mask])
        pred[i] = float(m.predict(X[i:i + 1])[0])
    return pred


def fit_deployed_lasso(X, y, seed: int = 42):
    """Full-data Lasso pipeline used for explanations and the Lasso forecast."""
    m = Pipeline([('scaler', StandardScaler()), ('model', LassoCV(cv=5, random_state=seed, max_iter=50000))])
    m.fit(np.asarray(X, dtype=float), np.asarray(y, dtype=float))
    return m


# ---------------------------------------------------------------------------
# Reproducible training entry point:  python3 -m ml.train
# ---------------------------------------------------------------------------
def train_and_register(write_files: bool = True) -> dict:
    """Evaluate all models, save artifacts, update the registry and reports.

    The active forecast model is chosen by chronological test MAE. If no trained
    model beats the naive previous-year baseline, the baseline stays active.
    A training run never changes the active model by itself unless it is the
    first run (no active model yet) or the selected model is explicitly promoted.
    """
    import json
    import math
    import os

    import joblib

    from .evaluate import run_chronological, run_loo_comparison
    from .features import BASE_FEATURES
    from .model_registry import (
        ARTIFACTS, REPORTS, load_registry, now_iso, promote_forecast, register_model, save_registry,
    )
    from .predict import run_deployed_model

    cfg = load_config()
    os.makedirs(ARTIFACTS, exist_ok=True)
    os.makedirs(REPORTS, exist_ok=True)

    deployed = run_deployed_model(cfg=cfg)
    loo_comp, units, y24, loo_preds = run_loo_comparison(cfg)
    chrono = run_chronological(cfg)

    selected = chrono['selected_forecast_model']
    lasso_ver = 'v1.0-lasso-2023-2024'
    baseline_id = 'naive-last-year'

    # ---- artifacts ----
    artifact_model = os.path.join(ARTIFACTS, f'lasso-{cfg["loo_input_year"]}-{cfg["loo_target_year"]}.joblib')
    joblib.dump(deployed['model'], artifact_model)
    deployed_meta = {
        'version': lasso_ver, 'trained_at': now_iso(), 'config': cfg,
        'explain': deployed['explain'], 'alpha': deployed['alpha'],
        'input_range': deployed['input_range'], 'train': deployed['train'],
        'metrics_lasso_loo': deployed['metrics_lasso'], 'metrics_baseline_loo': deployed['metrics_base'],
        'units': deployed['units'],
        'forecast_2025_lasso_total': round(float(deployed['future_lasso'].sum()), 0),
        'forecast_2025_preferred_total': round(float(deployed['future_baseline'].sum()), 0),
        'selected_forecast_model': selected,
    }
    if write_files:
        with open(os.path.join(ARTIFACTS, 'deployed.json'), 'w', encoding='utf-8') as f:
            json.dump(deployed_meta, f, indent=2)
            f.write('\n')

    # comparison CSV for 2024 leave-one-out (same columns as before + WAPE, bias)
    if write_files:
        comp_out = loo_comp[['feature_set', 'model', 'R2', 'MAE', 'RMSE', 'median_abs_pct_error']].copy()
        comp_out['WAPE'] = loo_comp['WAPE']
        comp_out['bias'] = loo_comp['bias']
        comp_out.to_csv('files/model_comparison_results.csv', index=False)
        pred_out = pd.DataFrame({
            'district': units,
            'actual_2024_crashes': y24,
            'pred_baseline_2023': deployed['X23']['total_crashes'].to_numpy(dtype=float),
            'pred_best_model': np.round(deployed['pred_loo'], 1),
            'pred_lasso_forecast_2025': np.round(deployed['future_lasso'], 1),
            'pred_preferred_forecast_2025': np.round(deployed['future_baseline'], 1),
        })
        pred_out['error_best'] = (pred_out['pred_best_model'] - pred_out['actual_2024_crashes']).round(1)
        pred_out.to_csv('files/model_predictions_2024.csv', index=False)

    metrics_doc = {
        'generated_at': now_iso(), 'config': cfg,
        'deployed': {k: v for k, v in deployed_meta.items() if k not in ('units', 'explain', 'config')},
        'loo_cross_sectional': loo_comp.to_dict(orient='records'),
        'chronological': {
            'split': chrono['split'], 'fold_years': chrono['fold_years'],
            'models': chrono['models'],
            'selected_forecast_model': chrono['selected_forecast_model'],
            'trained_beats_baseline': chrono['trained_beats_baseline'],
        },
    }
    def _clean(o):
        # JSON must not contain NaN/Infinity: failed or undefined metrics become null
        if isinstance(o, float):
            return None if (math.isnan(o) or math.isinf(o)) else o
        if isinstance(o, dict):
            return {k: _clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(v) for v in o]
        if hasattr(o, 'item') and not isinstance(o, (str, bytes)):
            try:
                return _clean(o.item())
            except Exception:
                return o
        return o
    metrics_doc = _clean(metrics_doc)
    if write_files:
        with open(os.path.join(ARTIFACTS, 'metrics.json'), 'w', encoding='utf-8') as f:
            json.dump(metrics_doc, f, indent=2, allow_nan=False)
            f.write('\n')

    # ---- registry ----
    reg = load_registry()
    first_run = reg.get('active_forecast') is None
    base_m = next((r for r in chrono['models'] if r['model'] == baseline_id), {})
    register_model(reg, baseline_id, {
        'name': MODEL_LABELS[baseline_id], 'version': 'v1.0-naive-2023-2024',
        'role': 'forecast_baseline', 'method': 'predict next year = previous year total',
        'metrics_chronological_test_2024': {k: base_m.get(k) for k in ('MAE', 'RMSE', 'R2', 'MdAPE', 'WAPE', 'Bias')},
        'metrics_loo_2024': deployed['metrics_base'],
        'notes': 'Simple rule. Retained as the preferred forecast while no trained model beats it.',
    })
    register_model(reg, 'lasso-2023-2024', {
        'name': 'Lasso regression', 'version': lasso_ver,
        'role': 'explanation_model', 'method': 'StandardScaler -> LassoCV(cv=5, seed 42) on last-year totals',
        'artifact': os.path.relpath(artifact_model, os.path.dirname(ARTIFACTS)),
        'metrics_loo_2024': deployed['metrics_lasso'],
        'notes': 'Best trained model on the 2024 backtest. Keeps only total_crashes. Used for exact explanations and the What-If Simulator.',
    })
    for r in chrono['models']:
        if r['model'] in (baseline_id,):
            continue
        register_model(reg, r['model'], {
            'name': r['label'], 'version': 'v1.0-eval-2026-12',
            'role': 'time_series_baseline' if r['model'] in TIME_SERIES_MODELS else 'candidate_trained',
            'metrics_chronological_test_2024': {k: r.get(k) for k in ('MAE', 'RMSE', 'R2', 'MdAPE', 'WAPE', 'Bias')},
            'metrics_chronological_pooled': {k: r.get('pooled_' + k) for k in ('MAE', 'RMSE', 'WAPE')},
            'folds': r.get('folds', {}),
            'notes': 'Evaluated with fixed hyperparameters in chronological order.',
        })
    reg['explanation_model'] = 'lasso-2023-2024'
    if first_run or reg.get('active_forecast') != selected:
        if first_run:
            promote_forecast(reg, selected, actor='ml.train', reason='first training run: selected by chronological test MAE')
        else:
            # A new training run must not swap the active model silently.
            # It only reports the selected model; promotion is an explicit admin action.
            reg['last_selection'] = {'time': now_iso(), 'selected': selected,
                                     'active_unchanged': reg.get('active_forecast')}
    if write_files:
        save_registry(reg)

    # ---- markdown report ----
    lines = ['# RoadLens — Model Evaluation Report', '',
             f'Generated: {now_iso()}', '',
             '## Task and data', '',
             f'- Task: {cfg["task"]}. Target: `{cfg["target"]}`.',
             f'- Inputs ({len(cfg["features"])}): last-year ' + ', '.join(f'`{f}`' for f in cfg['features']) + '.',
             '- District/unit totals 2020–2024 (38 units; Vijayanagara starts in 2022). Station tables end in 2022 and are not used for the count model.',
             f'- Seed: {cfg["seed"]}. Scaling and feature selection are fitted inside each training fold.',
             '- Feature tables (cause/junction/vehicle) exist for 2023–2024 only and are examined in the cross-sectional comparison (sets A and C).',
             '- 2020–2022 rows have only total crashes and people killed; fatal, non-fatal and injured counts start in 2023. Chronological training therefore uses those 2 inputs; the 5-input models are only evaluated leave-one-out on 2023 → 2024.',
             '', '## Deployed models', '',
             f'- Active forecast model: `{selected}` — ' + ('the naive previous-year baseline, because no trained model beats it.' if selected == baseline_id else 'selected because it beats the naive baseline on the 2024 chronological test.'),
             f'- Explanation model: Lasso (`{lasso_ver}`), best trained model on the 2024 backtest. Keeps total_crashes; the other four inputs have weight 0.',
             f'- 2025 forecast totals: preferred baseline {int(deployed_meta["forecast_2025_preferred_total"]):,} crashes; Lasso research forecast {int(deployed_meta["forecast_2025_lasso_total"]):,} crashes. Untested: no 2025 actual data.',
             '', '## 1. Chronological rolling-origin evaluation (inputs available in all years: total crashes, people killed)', '',
             chrono['split'] + '.', '',
             '| Rank | Model | MAE | RMSE | R² | MdAPE % | WAPE % | Bias | Pooled MAE |',
             '|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in chrono['models']:
        if r.get('MAE') is None:
            lines.append(f"| — | {r['label']} | — | — | — | — | — | — | — |")
            continue
        lines.append(f"| {r['rank_test_2024']} | {r['label']} | {r['MAE']} | {r['RMSE']} | {r['R2']} | {r['MdAPE']} | {r['WAPE']} | {r['Bias']} | {r['pooled_MAE']} |")
    lines += ['', f"Selection: **{selected}** (best 2024 test MAE; baseline MAE {chrono['baseline']['MAE']}, best trained MAE "
              f"{(chrono['best_trained'] or {}).get('MAE')}).", '']
    lines += ['### Year-wise performance (MAE by test year)', '',
              '| Model | 2022 | 2023 | 2024 |', '|---|---:|---:|---:|']
    for r in chrono['models']:
        folds = r.get('folds') or {}
        cells = [str(folds.get(str(y), {}).get('MAE', '—')) for y in chrono['fold_years']]
        lines.append(f"| {r['label']} | " + ' | '.join(cells) + ' |')
    lines += ['', '## 2. Cross-sectional leave-one-out, 2023 → 2024', '',
              'Each unit is predicted by a model fitted on the other 37 units. This is not proof of future forecasting performance; units are not years.', '',
              '| Feature set | Model | R² | MAE | RMSE | MdAPE % | WAPE % | Bias |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for _, r in loo_comp.iterrows():
        def fmtv(v):
            return '—' if pd.isna(v) else (f'{v:.2f}' if isinstance(v, float) else str(v))
        lines.append(f"| {r['feature_set']} | {r['model']} | {fmtv(r['R2'])} | {fmtv(r['MAE'])} | {fmtv(r['RMSE'])} | {fmtv(r['median_abs_pct_error'])} | {fmtv(r['WAPE'])} | {fmtv(r['bias'])} |")
    lines += ['', '## 3. Notes and limitations', '',
              '- MdAPE and WAPE use rows with actual crashes > 0; zero-count rows stay in MAE, RMSE and bias.',
              '- Hyperparameters are fixed in the chronological test (no tuning on the test fold). The LOO table keeps the CV-tuned variants for comparability with earlier RoadLens results.',
              '- R² is not accuracy. It is high mostly because Bengaluru is very large.',
              '- Cronological training has only 1–3 earlier transitions per fold (37–109 rows). Results are fragile and must be read with that in mind.',
              '- No trained model beats the previous-year baseline, so the baseline is the preferred forecast. Lasso is kept as the best trained model for explanations and the What-If Simulator.',
              '- XGBoost, LightGBM, CatBoost and ARIMA/SARIMAX were not installed or used: too few rows per unit and per year to justify them.',
              '- Error bands are descriptive (± RMSE), not calibrated confidence intervals.', '']
    if write_files:
        with open(os.path.join(REPORTS, 'MODEL_EVALUATION.md'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines).rstrip() + '\n')

    return {'deployed': deployed, 'loo': loo_comp, 'chrono': chrono, 'registry': reg, 'metrics': metrics_doc}


if __name__ == '__main__':
    import json as _json
    out = train_and_register(write_files=True)
    ch = out['chrono']
    print('LOO best:', out['loo'].iloc[0][['feature_set', 'model', 'MAE', 'RMSE']].to_dict())
    print('Chronological selected:', ch['selected_forecast_model'])
    print('2024 test MAE: baseline', ch['baseline']['MAE'], 'best trained', (ch['best_trained'] or {}).get('model'), (ch['best_trained'] or {}).get('MAE'))
    for r in ch['models']:
        print(' ', r['model'], 'MAE', r.get('MAE'), 'RMSE', r.get('RMSE'), 'R2', r.get('R2'), 'Bias', r.get('Bias'))
    print('2025 preferred total', out['deployed']['future_baseline'].sum(), 'lasso total', round(float(out['deployed']['future_lasso'].sum()), 0))
    print('registry active:', out['registry']['active_forecast'], 'explanation:', out['registry']['explanation_model'])
