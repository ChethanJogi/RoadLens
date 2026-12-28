"""RoadLens reproducible machine learning package.

Modules:
    config/           experiment configuration (features, seeds, hyperparameters)
    preprocessing.py  data loading, transition frames, leakage-safe pipelines
    features.py       cross-sectional feature sets (A/B/C) for comparison
    train.py          model definitions and fitting
    evaluate.py       leave-one-out and chronological rolling-origin evaluation
    predict.py        deployed model outputs (backtest, preferred forecast, Lasso forecast)
    explain.py        exact linear contribution breakdown
    model_registry.py model registry with explicit promotion and rollback
    artifacts/        saved models, metrics and the registry
    reports/          generated markdown reports
"""
