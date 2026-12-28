"""Cached read-only data access for the API. Numbers come from the same CSV files
and ml/ artifacts that the site is built from."""
from __future__ import annotations

import json
import os
from functools import lru_cache

import pandas as pd
from ml.model_registry import load_registry as registry

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILES = os.path.join(ROOT, 'files')
LONG_CSV = os.path.join(FILES, 'karnataka_bengaluru_accidents_long.csv')
FEAT_CSV = os.path.join(FILES, 'karnataka_accident_features_long.csv')
PRED_CSV = os.path.join(FILES, 'model_predictions_2024.csv')
COMP_CSV = os.path.join(FILES, 'model_comparison_results.csv')
ARTIFACTS = os.path.join(ROOT, 'ml', 'artifacts')
REPORTS = os.path.join(ROOT, 'ml', 'reports')
COORDS_JSON = os.path.join(ROOT, 'raw', 'geo', 'station_coords.json')

BASE = ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes']
DATA_VERSION = 'roadlens-data-2026.12'


def release() -> dict:
    return {'data_version': DATA_VERSION, 'model_version': deployed()['version'],
            'preferred_forecast': registry().get('active_forecast')}


@lru_cache(maxsize=4)
def explorer_table(key: str) -> dict:
    counts = ['fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes']
    if key == 'totals':
        df = long_df().loc[lambda d: d['scope'] == 'Karnataka district/unit']
        name, period, source = 'District & unit totals', '2020-2024', 'Karnataka State Police via OpenCity'
        cols, sort = ['region', 'year', *counts], ['region', 'year']
    elif key == 'stations':
        df = long_df().loc[lambda d: d['scope'] == 'Bengaluru station']
        name, period, source = 'Bengaluru station totals', '2018-2022', 'Bengaluru Traffic Police via OpenCity'
        cols, sort = ['region', 'zone', 'year', *counts], ['region', 'year']
    elif key == 'features':
        df = feature_df()
        name, period, source = 'Feature table (cause, junction, vehicle)', '2023-2024', 'Karnataka State Police via OpenCity'
        cols = ['region', 'year', 'feature_group', 'feature_label', 'accidents', 'killed']
        sort = ['year', 'region', 'feature_group', 'feature_label']
    elif key == 'predictions':
        df = predictions_df()
        name, period, source = '2024 backtest and 2025 forecast', '2024-2025', 'RoadLens model artifacts'
        cols = ['district', 'actual_2024_crashes', 'pred_baseline_2023', 'pred_best_model', 'error_best',
                'pred_lasso_forecast_2025', 'pred_preferred_forecast_2025']
        sort = ['district']
    else:
        raise KeyError(key)
    rows = json.loads(df.sort_values(sort)[cols].to_json(orient='values'))
    return {'name': name, 'period': period, 'source': source, 'cols': cols, 'rows': rows}

POLY_MAP = {
    'Bagalkot': 'Bagalkote', 'Ballari': 'Ballari', 'Belagavi City': 'Belagavi', 'Belagavi Dist': 'Belagavi',
    'Bengaluru City': 'Bangalore', 'Bengaluru Dist': 'Bengaluru Rural', 'Bidar': 'Bidar',
    'Chamarajanagar': 'Chamarajanagara', 'Chickballapura': 'Chikkaballapura', 'Chikkamagaluru': 'Chikkamagaluru',
    'Chitradurga': 'Chitradurga', 'Dakshina Kannada': 'Dakshina Kannada', 'Mangaluru City': 'Dakshina Kannada',
    'Davanagere': 'Davanagere', 'Dharwad': 'Dharwad', 'Hubballi Dharwad City': 'Dharwad', 'Gadag': 'Gadag',
    'Hassan': 'Hassan', 'Haveri': 'Haveri', 'Kalaburagi': 'Kalaburagi', 'Kalaburagi City': 'Kalaburagi',
    'K.G.F': 'Kolar', 'Kodagu': 'Kodagu', 'Kolar': 'Kolar', 'Koppal': 'Koppal', 'Mandya': 'Mandya',
    'Mysuru City': 'Mysuru', 'Mysuru Dist': 'Mysuru', 'Raichur': 'Raichur', 'Ramanagara': 'Ramanagara',
    'Shivamogga': 'Shivamogga', 'Tumakuru': 'Tumakuru', 'Udupi': 'Udupi', 'Uttara Kannada': 'Uttara Kannada',
    'Vijayanagara': 'Ballari', 'Vijayapur': 'Vijayapura', 'Yadgir': 'Yadgir', 'Karnataka Railways': None,
}


@lru_cache(maxsize=1)
def long_df() -> pd.DataFrame:
    df = pd.read_csv(LONG_CSV, dtype={'year': int})
    for c in BASE:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')
    return df


@lru_cache(maxsize=1)
def feature_df() -> pd.DataFrame:
    return pd.read_csv(FEAT_CSV, dtype={'year': int})


@lru_cache(maxsize=1)
def predictions_df() -> pd.DataFrame:
    return pd.read_csv(PRED_CSV)


@lru_cache(maxsize=1)
def comparison_df() -> pd.DataFrame:
    return pd.read_csv(COMP_CSV)


@lru_cache(maxsize=1)
def deployed() -> dict:
    with open(os.path.join(ARTIFACTS, 'deployed.json'), encoding='utf-8') as f:
        return json.load(f)


@lru_cache(maxsize=1)
def metrics() -> dict:
    with open(os.path.join(ARTIFACTS, 'metrics.json'), encoding='utf-8') as f:
        return json.load(f)


@lru_cache(maxsize=1)
def station_coords() -> dict:
    with open(COORDS_JSON, encoding='utf-8') as f:
        return json.load(f)


def clear_caches() -> None:
    for fn in (long_df, feature_df, predictions_df, comparison_df, deployed, metrics, station_coords,
               explorer_table, district_rows, station_rows, trend, kpis):
        fn.cache_clear()


def districts_df(year: int) -> pd.DataFrame:
    df = long_df()
    return df[(df['scope'] == 'Karnataka district/unit') & (df['year'] == year)].set_index('region')


def optional_count(value: float) -> int | None:
    return None if pd.isna(value) else int(value)


def units() -> list[str]:
    d23 = districts_df(2023)
    d24 = districts_df(2024)
    return sorted(set(d23.index) & set(d24.index))


@lru_cache(maxsize=1)
def kpis() -> dict:
    d23, d24 = districts_df(2023), districts_df(2024)
    def pct(a, b):
        return round((a - b) / b * 100, 1) if b else None
    out = {}
    for key, col in [('crashes', 'total_crashes'), ('fatal', 'fatal_crashes'), ('killed', 'killed'),
                     ('injured', 'injured'), ('nonfatal', 'non_fatal_crashes')]:
        a = float(d24[col].sum())
        b = float(d23[col].sum())
        out[key] = {'value': int(a), 'change': pct(a, b)}
    return out


@lru_cache(maxsize=1)
def trend() -> list[dict]:
    df = long_df()
    df = df[df['scope'] == 'Karnataka district/unit']
    out = []
    for y in sorted(df['year'].unique()):
        sub = df[df['year'] == y]
        row = {'year': int(y), 'crashes': int(sub['total_crashes'].sum()), 'killed': int(sub['killed'].sum())}
        for key, col in [('fatal', 'fatal_crashes'), ('nonfatal', 'non_fatal_crashes'), ('injured', 'injured')]:
            row[key] = int(sub[col].sum()) if sub[col].notna().any() else None
        out.append(row)
    return out


@lru_cache(maxsize=1)
def district_rows() -> list[dict]:
    d23, d24 = districts_df(2023), districts_df(2024)
    pred = predictions_df().set_index('district')
    us = units()
    loo = pred['pred_best_model'].reindex(us)
    order = loo.rank(method='first').to_numpy()
    risk_by_unit = {u: round(float((order[i] - 1) / (len(us) - 1)), 3) for i, u in enumerate(us)}
    rows = []
    for u in us:
        r24, r23 = d24.loc[u], d23.loc[u]
        row = {
            'unit': u,
            'crashes2024': int(r24['total_crashes']),
            'crashes2023': int(r23['total_crashes']),
            'fatal2024': int(r24['fatal_crashes']),
            'fatal2023': int(r23['fatal_crashes']),
            'killed2024': int(r24['killed']),
            'killed2023': int(r23['killed']),
            'injured2024': int(r24['injured']),
            'injured2023': int(r23['injured']),
            'nonfatal2024': int(r24['non_fatal_crashes']),
            'nonfatal2023': int(r23['non_fatal_crashes']),
            'backtest2024': round(float(pred.loc[u, 'pred_best_model']), 1),
            'backtestError': round(float(pred.loc[u, 'error_best']), 1),
            'risk': risk_by_unit[u],
            'band': 'High' if risk_by_unit[u] >= 0.70 else ('Medium' if risk_by_unit[u] >= 0.40 else 'Low'),
            'forecast2025': round(float(pred.loc[u, 'pred_preferred_forecast_2025']), 1),
            'forecast2025Lasso': round(float(pred.loc[u, 'pred_lasso_forecast_2025']), 1),
        }
        rows.append(row)
    rows.sort(key=lambda r: -r['risk'])
    for i, r in enumerate(rows, 1):
        r['rankRisk'] = i
    return rows


def polygon_rows() -> list[dict]:
    agg: dict[str, dict] = {}
    for row in district_rows():
        p = POLY_MAP.get(row['unit'])
        if p is None:
            continue
        a = agg.setdefault(p, {'polygon': p, 'units': [], 'crashes2024': 0, 'predicted2024': 0.0,
                               'forecast2025': 0.0, 'forecast2025Lasso': 0.0, 'risk': 0.0})
        a['units'].append(row['unit'])
        a['crashes2024'] += row['crashes2024']
        a['predicted2024'] = round(a['predicted2024'] + row['backtest2024'], 1)
        a['forecast2025'] = round(a['forecast2025'] + row['forecast2025'], 1)
        a['forecast2025Lasso'] = round(a['forecast2025Lasso'] + row['forecast2025Lasso'], 1)
        a['risk'] = max(a['risk'], row['risk'])
    out = sorted(agg.values(), key=lambda r: -r['risk'])
    for a in out:
        a['band'] = 'High' if a['risk'] >= 0.70 else ('Medium' if a['risk'] >= 0.40 else 'Low')
    return out


@lru_cache(maxsize=1)
def station_rows() -> list[dict]:
    df = long_df()
    stn = df[df['scope'] == 'Bengaluru station']
    coords = station_coords()
    grouped = stn.groupby('region').agg(total=('total_crashes', 'sum'), fatal=('fatal_crashes', 'sum'),
                                        killed=('killed', 'sum'), nonfatal=('non_fatal_crashes', 'sum')).reset_index()
    y22 = stn[stn['year'] == 2022].set_index('region')
    out = []
    for r in grouped.itertuples(index=False):
        c = coords.get(r.region, {})
        if c.get('lat') is None and r.region == 'U.Gate':
            c = {'lat': 12.9795, 'lon': 77.6155}
        if c.get('lat') is None:
            continue
        out.append({'station': r.region, 'lat': c['lat'], 'lon': c['lon'], 'total2018to2022': int(r.total),
                    'fatal2018to2022': int(r.fatal), 'killed2018to2022': int(r.killed),
                    'crashes2022': int(y22.loc[r.region, 'total_crashes']) if r.region in y22.index else None})
    out.sort(key=lambda s: -s['total2018to2022'])
    for i, s in enumerate(out, 1):
        s['rankByTotal'] = i
    return out


def feature_summary(year: int = 2024) -> dict:
    f = feature_df()
    f = f[f['year'] == year]
    out = {}
    for g in ['cause', 'junction', 'vehicle']:
        t = f[f['feature_group'] == g].groupby('feature_label')['accidents'].sum().sort_values(ascending=False)
        total_all = int(districts_df(year)['total_crashes'].sum())
        base = total_all if g != 'junction' else int(t.sum())
        out[g] = {'base': 'all crashes' if g != 'junction' else 'crashes with a recorded junction type',
                  'baseTotal': base,
                  'rows': [{'label': k, 'accidents': int(v), 'share': round(float(v / base * 100), 1)} for k, v in t.items()]}
    return out
