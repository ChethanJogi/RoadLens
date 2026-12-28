"""Leakage-safe derived features. Every feature for year t uses only years <= t-1."""
from __future__ import annotations

import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LONG_CSV = os.path.join(ROOT, 'files', 'karnataka_bengaluru_accidents_long.csv')
OUT_CSV = os.path.join(ROOT, 'data', 'processed', 'district_features_processed.csv')


def build_district_features(long_path: str = LONG_CSV) -> pd.DataFrame:
    """District/unit table with lag-1 inputs and year-over-year change.

    Columns added:
      prev_total_crashes, prev_killed, yoy_change_pct (vs previous known year),
      yoy_change_pct_known_year (same, only when the previous calendar year exists)
    Rows for years before a unit's first record keep NaN lags (never zero-filled).
    """
    df = pd.read_csv(long_path, dtype={'year': int})
    df = df[df['scope'] == 'Karnataka district/unit'].copy()
    df = df.sort_values(['region', 'year']).reset_index(drop=True)
    for c in ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    g = df.groupby('region', sort=False)
    df['prev_total_crashes'] = g['total_crashes'].shift(1)
    df['prev_killed'] = g['killed'].shift(1)
    df['prev_year'] = g['year'].shift(1)
    known = df['prev_year'] == (df['year'] - 1)
    df['yoy_change_pct_known_year'] = ((df['total_crashes'] - df['prev_total_crashes']) / df['prev_total_crashes'] * 100).where(known).round(2)
    df['yoy_change_pct'] = ((df['total_crashes'] - df['prev_total_crashes']) / df['prev_total_crashes'] * 100).round(2)
    return df


def write_processed(long_path: str = LONG_CSV) -> str:
    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    out = build_district_features(long_path)
    out.to_csv(OUT_CSV, index=False, encoding='utf-8', lineterminator='\n')
    return OUT_CSV
