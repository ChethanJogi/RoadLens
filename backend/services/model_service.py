"""Prediction, explanation and What-If services. Uses the saved ml/ artifacts."""
from __future__ import annotations

from ml.explain import decompose
from ml.predict import FEATURES, scenario_prediction, validate_scenario

from . import data as D


def _descriptive_band(prediction: float, rmse: float) -> dict:
    return {'lower': round(max(0, prediction - rmse), 1), 'upper': round(prediction + rmse, 1), 'rmse': rmse,
            'note': 'Descriptive ± RMSE band from the 2024 backtest, not a calibrated prediction interval. Lower bound floored at zero.'}


def _explain() -> dict:
    return D.deployed()['explain']


def _model_meta() -> dict:
    dep = D.deployed()
    reg = D.registry()
    return {
        'explanation_model': {'id': 'lasso-2023-2024', 'version': dep.get('version'),
                              'alpha': dep.get('alpha'), 'metrics_loo': dep.get('metrics_lasso_loo')},
        'preferred_forecast': reg.get('active_forecast'),
        'selected_forecast_model': dep.get('selected_forecast_model'),
    }


def predict(req: dict) -> dict:
    """Predict next-year total crashes.

    Mode 1: {"unit": name} returns the 2024 leave-one-out backtest, the preferred
    and Lasso 2025 forecasts and the relative risk score for that unit.
    Mode 2: {"inputs": {...five previous-year totals...}} returns a Lasso point
    prediction with the descriptive ± RMSE band (not a confidence interval).
    """
    unit = req.get('unit')
    inputs = req.get('inputs')
    if inputs is not None:
        chk = validate_scenario(inputs, D.deployed().get('input_range'))
        if not chk['ok']:
            return {'ok': False, 'errors': chk['errors'], 'warnings': chk['warnings']}
        sc = scenario_prediction(_explain(), chk['values'])
        rmse = float(D.deployed()['metrics_lasso_loo']['RMSE'])
        return {
            'ok': True, 'mode': 'inputs', 'model': _model_meta()['explanation_model'],
            'prediction': sc['prediction'],
            'error_band': _descriptive_band(sc['prediction'], rmse),
            'contributions': sc['contributions'], 'zero_weight_features': sc['zero_weight_features'],
            'warnings': chk['warnings'], 'period': {'input_latest_year': 2024, 'forecast_target_year': 2025},
        }
    if not unit:
        return {'ok': False, 'errors': ['Provide either "unit" or "inputs".']}
    rows = {r['unit']: r for r in D.district_rows()}
    r = rows.get(unit)
    if not r:
        return {'ok': False, 'errors': [f'Unknown unit: {unit}']}
    model = _model_meta()
    rmse = float(model['explanation_model']['metrics_loo']['RMSE'])
    return {
        **D.release(),
        'ok': True, 'mode': 'unit', 'unit': unit,
        'recorded_2023': r['crashes2023'],
        'recorded_2024': r['crashes2024'],
        'backtest_2024': r['backtest2024'],
        'backtest_error': r['backtestError'],
        'backtest_error_band': _descriptive_band(r['backtest2024'], rmse),
        'forecast_2025_preferred': r['forecast2025'],
        'forecast_2025_lasso': r['forecast2025Lasso'],
        'risk': r['risk'], 'band': r['band'], 'risk_note': 'Percentile rank across 38 units, not a probability.',
        'models': model,
        'period': {'latest_data_year': 2024, 'forecast_target_year': 2025, 'note': 'Forecast is untested: no comparable 2025 district totals in this release.'},
    }


def explain(req: dict) -> dict:
    unit = req.get('unit')
    inputs = req.get('inputs')
    ex = _explain()
    input_year = 2024
    if inputs is None:
        if not unit:
            return {'ok': False, 'errors': ['Provide either "unit" or "inputs".']}
        d23 = D.districts_df(2023)
        if unit not in d23.index:
            return {'ok': False, 'errors': [f'Unknown unit: {unit}']}
        r = d23.loc[unit]
        inputs = {f: int(r[f]) for f in FEATURES}
        input_year = 2023
    else:
        chk = validate_scenario(inputs, D.deployed().get('input_range'))
        if not chk['ok']:
            return {'ok': False, 'errors': chk['errors'], 'warnings': chk['warnings']}
        inputs = chk['values']
    dec = decompose(ex, inputs)
    return {
        **D.release(),
        'ok': True, 'unit': unit, 'model': _model_meta()['explanation_model'],
        'method': 'exact linear decomposition: prediction = intercept + sum(coef * (input - mean) / scale)',
        'inputs': {f: inputs[f] for f in FEATURES},
        'intercept': ex['intercept'], 'coefficients': dict(zip(ex['features'], ex['coef'])),
        'mean': dict(zip(ex['features'], ex['mean'])), 'scale': dict(zip(ex['features'], ex['scale'])),
        'contributions': [{'feature': f, 'value': inputs[f], 'contribution': dec['contributions'][j]}
                          for j, f in enumerate(ex['features'])],
        'prediction': dec['prediction'],
        'zero_weight_features': dec['zero_weight_features'],
        'note': 'Contributions are the model arithmetic, not causal effects. This is the Lasso research model; the preferred 2025 forecast is the previous-year baseline.',
        'period': {'input_year': input_year, 'prediction_target_year': input_year + 1},
    }


def simulate(req: dict) -> dict:
    """What-If scenario using the exact linear Lasso decomposition with strict validation."""
    inputs = req.get('inputs') or {}
    dep = D.deployed()
    chk = validate_scenario(inputs, dep.get('input_range'))
    if not chk['ok']:
        return {'ok': False, 'errors': chk['errors'], 'warnings': chk['warnings']}
    v = chk['values']
    p_new = scenario_prediction(_explain(), v)
    unit = req.get('unit')
    reference = None
    if unit:
        districts = D.districts_df(2024)
        if unit not in districts.index:
            return {'ok': False, 'errors': ['Unknown reference unit.']}
        observed = {f: int(districts.loc[unit, f]) for f in FEATURES}
        original = scenario_prediction(_explain(), observed)['prediction']
        reference = {'unit': unit, 'inputs': observed, 'prediction': original,
                     'preferred_forecast': observed['total_crashes']}
    return {
        **D.release(),
        'ok': True, 'model': _model_meta()['explanation_model'],
        'scenario_prediction': p_new['prediction'],
        'reference': reference,
        'intercept': p_new['intercept'],
        'contributions': p_new['contributions'],
        'zero_weight_features': p_new['zero_weight_features'],
        'warnings': chk['warnings'],
        'note': 'Hypothetical scenario analysis with the Lasso research model. It is not a forecast, not a calibrated prediction interval and not a causal model.',
        'period': {'input_year': 2024, 'target_year': 2025},
    }
