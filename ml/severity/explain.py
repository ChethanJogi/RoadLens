"""Descriptive validation-set permutation explanations, not causal effects."""
import json
import joblib
import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.metrics import make_scorer, f1_score
from .data import ROOT, FEATURES, load_year


def run():
    _, frame, labels, _ = load_year(2024)
    indices = np.random.default_rng(42).choice(len(frame), min(5000, len(frame)), replace=False)
    model = joblib.load(ROOT / 'ml/artifacts/severity/research-model.joblib')
    scorer = make_scorer(f1_score, average='macro', labels=[0, 1, 2], zero_division=0)
    result = permutation_importance(model, frame.iloc[indices], labels[indices], scoring=scorer,
                                    n_repeats=3, random_state=42, n_jobs=1)
    report = {'method': 'Validation-set permutation importance: decrease in macro-F1', 'year': 2024,
              'sample_rows': len(indices), 'repeats': 3, 'seed': 42,
              'features': [{'feature': name, 'mean_decrease_macro_f1': float(mean), 'repeat_std': float(std)}
                           for name, mean, std in zip(FEATURES, result.importances_mean, result.importances_std)],
              'limitations': 'Descriptive, not causal; shuffled combinations may be unrealistic. Repeat standard deviation is not a confidence interval. No individual predictions are enabled.'}
    path = ROOT / 'ml/artifacts/severity/explanations.json'
    path.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))

if __name__ == '__main__': run()
