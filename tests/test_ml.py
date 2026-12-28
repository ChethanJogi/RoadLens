"""Machine learning tests: metrics, leakage, explanation exactness, validation, registry."""
from __future__ import annotations

import json
import os

import numpy as np
import pytest

from ml import model_registry
from ml.evaluate import metric_summary, time_series_predict
from ml.explain import decompose, linear_explanation
from ml.predict import FEATURES, scenario_prediction, validate_scenario
from ml.preprocessing import load_district_totals, stacked_training, transition_frame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_metric_summary_handles_zeros_and_small_samples():
    m = metric_summary([0, 10, 20], [0, 10, 30])
    assert m['MAE'] == pytest.approx(10 / 3, abs=0.01)
    assert m['RMSE'] == pytest.approx(np.sqrt(100 / 3), abs=0.02)
    assert m['Bias'] == pytest.approx(10 / 3, abs=0.01)
    # MdAPE and WAPE are computed over actual > 0 only (actuals 10 and 20 -> errors 0% and 50%)
    assert m['MdAPE'] == pytest.approx(25.0, abs=0.01)
    assert m['WAPE'] == pytest.approx(33.33, abs=0.01)
    assert metric_summary([10], [12])['R2'] is None
    assert metric_summary([5, 5, 5], [5, 6, 5])['R2'] is None


def test_transition_frame_drops_missing_not_zero_fills():
    dist = load_district_totals()
    X, y, _ = transition_frame(dist, 2023, 2024, FEATURES)
    assert len(X) == 38 and len(y) == 38
    assert 'Vijayanagara' in X.index
    X20, y20, _ = transition_frame(dist, 2020, 2021, FEATURES)
    assert len(X20) == 0, '2020 rows lack fatal/injured inputs, so no 5-feature pair exists'
    Xc, yc, _ = transition_frame(dist, 2020, 2021, ['total_crashes', 'killed'])
    assert len(Xc) == 37 and 'Vijayanagara' not in Xc.index


def test_chronological_training_uses_only_earlier_transitions():
    dist = load_district_totals()
    train = [(2020, 2021), (2021, 2022), (2022, 2023)]
    X, y, years = stacked_training(dist, train, ['total_crashes', 'killed'])
    assert max(years) == 2023, 'no target year may be on or after the 2024 test year'
    assert set(years) == {2021, 2022, 2023}
    assert len(X) == 37 + 37 + 38


def test_time_series_predictions_use_prior_years_only():
    dist = load_district_totals()
    units = ['Bagalkot', 'Mysuru City']
    for name in ('naive-last-year', 'historical-mean', 'unit-linear-trend'):
        p = time_series_predict(name, dist, 2023, 2024, units, fallback=100.0)
        assert len(p) == 2 and all(np.isfinite(p))
    naive = time_series_predict('naive-last-year', dist, 2023, 2024, units, fallback=100.0)
    d23 = dist[dist['year'] == 2023].set_index('region')
    assert naive[0] == d23.loc['Bagalkot', 'total_crashes']


def test_explanation_matches_deployed_model_exactly():
    import joblib
    model = joblib.load(os.path.join(ROOT, 'ml', 'artifacts', 'lasso-2023-2024.joblib'))
    dep = json.load(open(os.path.join(ROOT, 'ml', 'artifacts', 'deployed.json'), encoding='utf-8'))
    ex = dep['explain']
    dist = load_district_totals()
    X, _, _ = transition_frame(dist, 2023, 2024, FEATURES)
    for i in range(len(X)):
        vals = X.iloc[i].to_dict()
        dec = decompose(ex, vals)
        pred = float(model.predict(X.iloc[i:i + 1].to_numpy(dtype=float))[0])
        assert abs(dec['prediction'] - pred) < 0.05, X.index[i]
    lin = linear_explanation(model, FEATURES)
    assert lin == ex


def test_deployed_forecast_matches_registry():
    dep = json.load(open(os.path.join(ROOT, 'ml', 'artifacts', 'deployed.json'), encoding='utf-8'))
    reg = model_registry.load_registry()
    assert dep['selected_forecast_model'] == 'naive-last-year'
    assert reg['active_forecast'] == 'naive-last-year'
    assert reg['explanation_model'] == 'lasso-2023-2024'
    # baseline forecast total equals the recorded 2024 total
    assert dep['forecast_2025_preferred_total'] == 43062
    assert dep['forecast_2025_lasso_total'] == 42699
    ch = json.load(open(os.path.join(ROOT, 'ml', 'artifacts', 'metrics.json'), encoding='utf-8'))['chronological']
    baseline = next(r for r in ch['models'] if r['model'] == 'naive-last-year')
    trained = [r for r in ch['models'] if r['model'] not in ('naive-last-year', 'historical-mean', 'unit-linear-trend') and r.get('MAE') is not None]
    assert all(r['MAE'] > baseline['MAE'] for r in trained), 'if a trained model beat the baseline, selection must be revisited'


def test_scenario_validation_rules():
    dep = json.load(open(os.path.join(ROOT, 'ml', 'artifacts', 'deployed.json'), encoding='utf-8'))
    rng = dep['input_range']
    good = {'total_crashes': 3000, 'killed': 800, 'injured': 2500, 'fatal_crashes': 700, 'non_fatal_crashes': 2300}
    assert validate_scenario(good, rng)['ok'] is True
    assert validate_scenario({**good, 'total_crashes': -1}, rng)['ok'] is False
    assert validate_scenario({**good, 'total_crashes': 10.5}, rng)['ok'] is False
    assert validate_scenario({**good, 'killed': 'abc'}, rng)['ok'] is False
    assert validate_scenario({**good, 'killed': float('nan')}, rng)['ok'] is False
    missing = dict(good); missing.pop('injured')
    assert validate_scenario(missing, rng)['ok'] is False
    bad_sum = {**good, 'non_fatal_crashes': 2000}
    res = validate_scenario(bad_sum, rng)
    assert res['ok'] is False and any('must equal' in e for e in res['errors'])
    big = validate_scenario({**good, 'total_crashes': 6000, 'fatal_crashes': 1000, 'non_fatal_crashes': 5000}, rng)
    assert big['ok'] is True and big['warnings'], 'values above the training range must warn'
    sc = scenario_prediction(dep['explain'], good)
    assert abs(sc['prediction'] - 2918.55) < 0.5
    assert set(sc['zero_weight_features']) == {'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes'}


def test_registry_promotion_and_rollback(tmp_path):
    p = str(tmp_path / 'registry.json')
    reg = model_registry.load_registry(p)
    model_registry.register_model(reg, 'a', {'name': 'A'})
    model_registry.register_model(reg, 'b', {'name': 'B'})
    assert reg['active_forecast'] is None, 'registering never activates a model'
    model_registry.promote_forecast(reg, 'a', actor='test', reason='first')
    model_registry.promote_forecast(reg, 'b', actor='test', reason='manual')
    assert reg['active_forecast'] == 'b' and reg['models']['a']['status'] == 'retired'
    model_registry.rollback_forecast(reg, 'a', actor='test', reason='back')
    assert reg['active_forecast'] == 'a'
    assert [h['action'] for h in reg['forecast_history']] == ['promote', 'promote', 'rollback']
    with pytest.raises(ValueError):
        model_registry.rollback_forecast(reg, 'a')
    with pytest.raises(KeyError):
        model_registry.promote_forecast(reg, 'missing')
