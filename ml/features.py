"""Cross-sectional feature sets for the 2023 -> 2024 comparison."""
from __future__ import annotations

import pandas as pd

from .preprocessing import BASE_FEATURES, WIDE_CSV


def load_wide_district(csv_path: str | None = None) -> pd.DataFrame:
    df = pd.read_csv(csv_path or WIDE_CSV, dtype={'year': int})
    return df[df['scope'].str.startswith('Karnataka')].copy()


def available_feature_columns(dist: pd.DataFrame) -> list[str]:
    cols = list(BASE_FEATURES) + [c for c in dist.columns if c.endswith('_accidents') or c.endswith('_killed')]
    return [c for c in cols if c in dist.columns]


def feature_sets(csv_path: str | None = None):
    """Build the three feature sets used in the model comparison.

    A: last-year totals + last-year cause/junction/vehicle columns (non-constant)
    B: last-year totals only (5)
    C: last-year cause/junction/vehicle columns only (non-constant)

    Inputs come from 2023 (known at prediction time); the target is 2024.
    """
    dist = load_wide_district(csv_path)
    d23 = dist[dist['year'] == 2023].set_index('region')
    d24 = dist[dist['year'] == 2024].set_index('region')
    units = sorted(set(d23.index) & set(d24.index))
    raw_cols = available_feature_columns(dist)
    X = d23.loc[units, raw_cols].apply(pd.to_numeric, errors='coerce')
    y = pd.to_numeric(d24.loc[units, 'total_crashes'], errors='coerce')
    keep = [c for c in raw_cols if X[c].nunique() > 1]
    ok = y.notna() & X[BASE_FEATURES].notna().all(axis=1)
    X = X.loc[ok].fillna(0.0)
    y = y.loc[ok]
    feature_cols = [c for c in keep if c not in BASE_FEATURES]
    sets = {
        'A: last-year features (totals + cause/junction/vehicle)': X[keep],
        'B: last-year totals only (5)': X[BASE_FEATURES],
        'C: last-year cause/junction/vehicle only': X[feature_cols],
    }
    return sets, y, list(X.index)
