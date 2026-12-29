"""Lag-engineering experiment with chronological selection, no model promotion."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from ml.evaluate import metric_summary

ROOT = Path(__file__).resolve().parents[2]


def transition(df, target):
    prior = df.loc[df.year == target - 1].set_index('region')
    older = df.loc[df.year == target - 2].set_index('region')
    truth = df.loc[df.year == target].set_index('region')
    units = sorted(set(prior.index) & set(truth.index))
    lag = prior.reindex(units)
    lag2 = older.reindex(units)
    x = pd.DataFrame({'lag_crashes': lag.total_crashes, 'lag_killed': lag.killed,
                      'lag2_crashes': lag2.total_crashes, 'prior_growth': lag.total_crashes - lag2.total_crashes})
    return x, truth.loc[units, 'total_crashes'].to_numpy(), units


def run():
    df = pd.read_csv(ROOT / 'files/karnataka_bengaluru_accidents_long.csv')
    df = df.loc[df.scope == 'Karnataka district/unit']
    train, ytrain, _ = transition(df, 2022)
    val, yval, _ = transition(df, 2023)
    test, ytest, units = transition(df, 2024)
    candidates = {'naive-last-year': None, 'damped-growth-25pct': None}
    for alpha in [1, 10, 100]:
        model = make_pipeline(SimpleImputer(add_indicator=True), StandardScaler(), Ridge(alpha=alpha))
        model.fit(train, ytrain)
        candidates['lag-ridge-' + str(alpha)] = model
    def predict(name, model, x):
        if name == 'naive-last-year': return x.lag_crashes.to_numpy()
        if name == 'damped-growth-25pct':
            growth = x.prior_growth.fillna(0).clip(-x.lag_crashes * 0.2, x.lag_crashes * 0.2)
            return np.maximum(0, x.lag_crashes + growth * 0.25)
        return np.maximum(0, model.predict(x))
    validation = {name: metric_summary(yval, predict(name, model, val)) for name, model in candidates.items()}
    selected = min(validation, key=lambda name: validation[name]['MAE'])
    final = {name: metric_summary(ytest, predict(name, model, test)) for name, model in candidates.items()}
    report = {'task': 'Karnataka count forecasting research', 'training_target': 2022, 'validation_target': 2023,
              'untouched_test_target': 2024, 'training_rows': len(train), 'validation_rows': len(val), 'test_rows': len(test),
              'features': list(train.columns), 'validation': validation, 'test': final, 'selected_by_validation': selected,
              'active_model_unchanged': 'naive-last-year',
              'limitation': 'No new compatible Karnataka district-year data acquired. One small temporal split, COVID-era training, and no independent 2025 test; no automatic promotion.'}
    folder = ROOT / 'ml/reports/phase5';folder.mkdir(exist_ok=True)
    (folder / 'forecast-experiment.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))

if __name__ == '__main__': run()
