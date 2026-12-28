"""Data loading and leakage-safe preprocessing for RoadLens count models."""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, 'ml', 'config', 'config.json')
LONG_CSV = os.path.join(ROOT, 'files', 'karnataka_bengaluru_accidents_long.csv')
WIDE_CSV = os.path.join(ROOT, 'files', 'karnataka_bengaluru_accidents_with_features.csv')

BASE_FEATURES = ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']


def load_config(path: str | None = None) -> dict:
    with open(path or CONFIG_PATH, encoding='utf-8') as f:
        return json.load(f)


def load_district_totals(csv_path: str | None = None) -> pd.DataFrame:
    """District/unit yearly totals only (scope = Karnataka district/unit)."""
    df = pd.read_csv(csv_path or LONG_CSV, dtype={'year': int})
    df = df[df['scope'] == 'Karnataka district/unit'].copy()
    for c in BASE_FEATURES:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    return df.reset_index(drop=True)


def input_frame(dist: pd.DataFrame, input_year: int, features: list[str]) -> pd.DataFrame:
    """Feature matrix for input_year: one row per unit with complete inputs."""
    a = dist[dist['year'] == input_year].set_index('region')
    X = a[features].apply(pd.to_numeric, errors='coerce')
    ok = X.notna().all(axis=1)
    return X[ok].astype(float).sort_index()


def transition_frame(dist: pd.DataFrame, input_year: int, target_year: int,
                     features: list[str]) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Matched (inputs from input_year, target from target_year) for units with both.

    Returns (X, y, all_inputs_for_units). Missing inputs or targets are dropped,
    never filled, so training rows are always complete observations.
    """
    a = dist[dist['year'] == input_year].set_index('region')
    b = dist[dist['year'] == target_year].set_index('region')
    units = sorted(set(a.index) & set(b.index))
    X_all = a.loc[units, features].apply(pd.to_numeric, errors='coerce').astype(float)
    y_all = pd.to_numeric(b.loc[units, 'total_crashes'], errors='coerce').astype(float)
    ok = X_all.notna().all(axis=1) & y_all.notna()
    return X_all[ok], y_all[ok], X_all


def history_table(dist: pd.DataFrame, upto_year: int) -> pd.DataFrame:
    """Wide unit x year matrix of total_crashes for years <= upto_year."""
    sub = dist[dist['year'] <= upto_year]
    return sub.pivot_table(index='region', columns='year', values='total_crashes', aggfunc='first').sort_index()


def prior_values(hist: pd.DataFrame, unit: str, before_year: int) -> list[float]:
    if unit not in hist.index:
        return []
    row = hist.loc[unit]
    vals = []
    for y, v in row.items():
        if int(y) < before_year and pd.notna(v):
            vals.append(float(v))
    return vals


def scaled_pipeline(estimator) -> Pipeline:
    """StandardScaler is always fitted inside the pipeline, per training fold."""
    return Pipeline([('scaler', StandardScaler()), ('model', estimator)])


def stacked_training(dist: pd.DataFrame, transitions: list[tuple[int, int]],
                     features: list[str]) -> tuple[pd.DataFrame, pd.Series, list[int]]:
    """Stack several transitions (rows keep the unit name and target year)."""
    xs, ys, years, names = [], [], [], []
    for in_y, out_y in transitions:
        X, y, _ = transition_frame(dist, in_y, out_y, features)
        xs.append(X)
        ys.append(y)
        years.extend([out_y] * len(y))
        names.extend(list(y.index))
    X = pd.concat(xs).reset_index(drop=True)
    y = pd.concat(ys).reset_index(drop=True)
    return X, y, years
