"""Intentional, reproducible GB severity experiment. Never alters count models."""
import json
import platform
from pathlib import Path
from datetime import datetime, timezone
from importlib.metadata import version
import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score, log_loss
from sklearn.utils.class_weight import compute_sample_weight
from .data import ROOT, LABELS, CATEGORICAL, NUMERIC, FEATURES, load_year

ARTIFACTS = ROOT / 'ml/artifacts/severity'
REPORTS = ROOT / 'ml/reports/severity'


def score(y, pred, probabilities):
    report = classification_report(y, pred, labels=[0, 1, 2], target_names=LABELS, output_dict=True, zero_division=0)
    return {'macro_f1': float(f1_score(y, pred, average='macro', labels=[0, 1, 2])),
            'per_class': {name: report[name] for name in LABELS},
            'confusion_matrix': confusion_matrix(y, pred, labels=[0, 1, 2]).tolist(),
            'log_loss': float(log_loss(y, probabilities, labels=[0, 1, 2]))}


def run():
    from xgboost import XGBClassifier
    from catboost import CatBoostClassifier
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    ftrain, train, ytrain, train_report = load_year(2023)
    fval, val, yval, val_report = load_year(2024)
    assert set(ftrain.collision_index).isdisjoint(set(fval.collision_index))
    preprocess = ColumnTransformer([
        ('category', OneHotEncoder(handle_unknown='ignore', sparse_output=True), CATEGORICAL),
        ('numeric', SimpleImputer(strategy='median', add_indicator=True), NUMERIC)], sparse_threshold=1.0)
    xtrain = preprocess.fit_transform(train)
    xval = preprocess.transform(val)
    weight = compute_sample_weight('balanced', ytrain)
    candidates = {
        'most-frequent': DummyClassifier(strategy='most_frequent'),
        'decision-tree': DecisionTreeClassifier(max_depth=8, min_samples_leaf=50, random_state=42),
        'random-forest': RandomForestClassifier(n_estimators=140, max_depth=16, min_samples_leaf=15, n_jobs=4, random_state=42),
        'extra-trees': ExtraTreesClassifier(n_estimators=140, max_depth=16, min_samples_leaf=15, n_jobs=4, random_state=42),
        'xgboost': XGBClassifier(n_estimators=220, max_depth=4, min_child_weight=20, learning_rate=0.06, subsample=0.85,
                                  colsample_bytree=0.9, tree_method='hist', n_jobs=4, random_state=42, objective='multi:softprob'),
        'catboost': CatBoostClassifier(iterations=220, depth=6, learning_rate=0.06, loss_function='MultiClass',
                                      random_seed=42, thread_count=4, verbose=False, allow_writing_files=False),
    }
    validation = {}
    for name, model in candidates.items():
        print('Fitting', name, flush=True)
        model.fit(xtrain, ytrain, **({} if name == 'most-frequent' else {'sample_weight': weight}))
        validation[name] = score(yval, model.predict(xval).ravel().astype(int), model.predict_proba(xval))
        print(name, 'validation macro-F1', round(validation[name]['macro_f1'], 4), flush=True)
    # Freeze selection before opening the untouched final test year.
    winner = max((name for name in candidates if name != 'most-frequent'), key=lambda name: validation[name]['macro_f1'])
    ftest, test, ytest, test_report = load_year(2025)
    assert set(ftest.collision_index).isdisjoint(set(ftrain.collision_index) | set(fval.collision_index))
    xtest = preprocess.transform(test)
    testing = {}
    for name, model in candidates.items():
        testing[name] = score(ytest, model.predict(xtest).ravel().astype(int), model.predict_proba(xtest))
    # Basic comparison only: exceeding a dummy with nonzero class recall is
    # not operational approval and never enables prediction serving.
    surpassed_dummy = (testing[winner]['macro_f1'] > testing['most-frequent']['macro_f1'] and
             all(testing[winner]['per_class'][label]['recall'] > 0 for label in LABELS))
    bundle = Pipeline([('preprocess', preprocess), ('model', candidates[winner])])
    joblib.dump(bundle, ARTIFACTS / 'research-model.joblib', compress=3)
    payload = {'task': 'collision severity conditional on a reported injury collision', 'geography': 'Great Britain only',
        'version': 'stats19-gb-2023-2025-v1', 'selected_model': winner, 'evaluation_completed': True,
        'surpassed_dummy': surpassed_dummy, 'prediction_enabled': False,
        'deployment_review': 'Evaluation only. Weak minority-class performance and no Karnataka validation; no operational predictions enabled.',
        'validated_for_karnataka': False, 'created_at': datetime.now(timezone.utc).isoformat(),
        'source': 'UK Department for Transport STATS19 final collision files',
        'source_url': 'https://www.gov.uk/government/statistical-data-sets/road-safety-open-data',
        'license': 'Contains public sector information licensed under the Open Government Licence v3.0.',
        'class_order': LABELS, 'features': FEATURES, 'class_weighting': 'Inverse-frequency sample weights from training year only; dummy unweighted.',
        'split': {'training': train_report, 'validation': val_report, 'test': test_report},
        'selection_rule': 'Highest 2024 validation macro-F1; 2025 test unopened until selection was frozen. No refit on validation/test.',
        'validation': validation, 'test': testing,
        'dependencies': {name: version(name) for name in ['scikit-learn', 'xgboost', 'catboost', 'numpy', 'pandas', 'joblib']},
        'python': platform.python_version(),
        'limitations': ['Not validated for India or Karnataka; no transfer claim.',
                       'Only police-reported injury collisions, not all journeys or damage-only events.',
                       'Serious/slight labels are subject to reporting-system changes; raw severity labels used, not adjusted estimates.',
                       'Scores are uncalibrated after class weighting; not individual accident probabilities.',
                       'Associations are not causes; scenario changes are not intervention effects.',
                       'Single temporal validation and test split; spatial external validation remains outstanding.']}
    (ARTIFACTS / 'evaluation.json').write_text(json.dumps(payload, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    figures, axes = plt.subplots(2, 3, figsize=(14, 8))
    for ax, (name, result) in zip(axes.flat, testing.items()):
        matrix = np.asarray(result['confusion_matrix'])
        ax.imshow(matrix / np.maximum(matrix.sum(axis=1, keepdims=True), 1), vmin=0, vmax=1, cmap='Blues')
        ax.set_xticks(range(3), LABELS); ax.set_yticks(range(3), LABELS)
        for i in range(3):
            for j in range(3): ax.text(j, i, str(matrix[i, j]), ha='center', va='center')
        ax.set_title(name + ' / F1 ' + str(round(result['macro_f1'], 3)))
        ax.set_xlabel('Predicted'); ax.set_ylabel('Observed')
    figures.suptitle('Great Britain STATS19: untouched 2025 test; counts labelled, row-normalized colours')
    figures.tight_layout(); figures.savefig(REPORTS / 'confusion-matrices.png', dpi=140); plt.close(figures)
    lines = ['# Separate GB accident-severity research evaluation', '', payload['license'], '',
             'Train: 2023. Model selection: 2024. Untouched test: 2025. Geography: Great Britain, not Karnataka.', '',
             '| Model | Validation macro-F1 | Test macro-F1 | Fatal recall | Serious recall | Slight recall |',
             '|---|---:|---:|---:|---:|---:|']
    for name in candidates:
        r = testing[name]
        lines.append(f"| {name} | {validation[name]['macro_f1']:.4f} | {r['macro_f1']:.4f} | " + ' | '.join(f"{r['per_class'][label]['recall']:.4f}" for label in LABELS) + ' |')
    lines += ['', 'Selected by validation: **' + winner + '**. Prediction serving: **disabled**. Comparison to dummy is not operational approval.', '',
              '![Held-out confusion matrices](confusion-matrices.png)', '', '## Limitations', ''] + ['- ' + item for item in payload['limitations']]
    (REPORTS / 'EVALUATION.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'selected': winner, 'surpassed_dummy': surpassed_dummy, 'prediction_enabled': False, 'test': testing[winner]}, indent=2), flush=True)

if __name__ == '__main__':
    run()
