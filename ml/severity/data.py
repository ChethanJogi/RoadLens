"""STATS19 validation and a strict, scene-context feature allowlist.

No casualty totals, injury adjustments, identifiers or post-crash investigation
fields are ever admitted to the feature frame. GB data is never joined to KSP.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LABELS = ['Fatal', 'Serious', 'Slight']
CATEGORICAL = ['first_road_class', 'road_type', 'light_conditions', 'weather_conditions',
               'road_surface_conditions', 'urban_or_rural_area']
NUMERIC = ['speed_limit', 'hour_sin', 'hour_cos', 'month_sin', 'month_cos', 'weekend']
FEATURES = CATEGORICAL + NUMERIC
FORBIDDEN = ['collision_severity', 'enhanced_severity_collision', 'number_of_casualties',
             'collision_adjusted_severity_serious', 'collision_adjusted_severity_slight',
             'collision_index', 'collision_ref_no', 'number_of_vehicles', 'collision_injury_based']


def context_frame(frame):
    out = pd.DataFrame(index=frame.index)
    for key in CATEGORICAL:
        values = pd.to_numeric(frame[key], errors='coerce')
        out[key] = values.fillna(-1).astype(int).astype(str)
    speed = pd.to_numeric(frame['speed_limit'], errors='coerce')
    out['speed_limit'] = speed.where(speed.between(10, 70))
    dates = pd.to_datetime(frame['date'], format='%d/%m/%Y', errors='raise')
    hour = pd.to_numeric(frame['time'].astype('string').str.slice(0, 2), errors='coerce')
    hour = hour.where(hour.between(0, 23))
    for name, value, period in [('hour', hour, 24), ('month', dates.dt.month, 12)]:
        out[name + '_sin'] = np.sin(2 * np.pi * value / period)
        out[name + '_cos'] = np.cos(2 * np.pi * value / period)
    out['weekend'] = (dates.dt.dayofweek >= 5).astype(int)
    return out[FEATURES]


def load_year(year, folder=None):
    path = Path(folder or ROOT / 'data/external/stats19') / f'collisions-{year}.csv'
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if folder is None:
        records = json.loads((ROOT / 'data/metadata/phase5/acquisition.json').read_text(encoding='utf-8'))
        source = next((item for item in records if item['file'] == f'data/external/stats19/collisions-{year}.csv'), None)
        if not source or source.get('status') != 'acquired' or source.get('sha256') != digest:
            raise ValueError('Official source checksum mismatch; review the dataset before training')
    frame = pd.read_csv(path, low_memory=False)
    required = set(CATEGORICAL + ['collision_index', 'collision_year', 'collision_severity', 'date', 'time', 'speed_limit'])
    if not required.issubset(frame.columns):
        raise ValueError('Unexpected official STATS19 schema: ' + ', '.join(sorted(required - set(frame.columns))))
    if frame['collision_index'].isna().any() or frame['collision_index'].duplicated().any():
        raise ValueError('Missing or duplicate collision identifiers')
    if set(frame['collision_year']) != {year} or not frame['collision_severity'].isin([1, 2, 3]).all():
        raise ValueError('Unexpected year or severity labels')
    dates = pd.to_datetime(frame['date'], format='%d/%m/%Y', errors='raise')
    if not dates.dt.year.eq(year).all():
        raise ValueError('Dates disagree with declared year')
    x = context_frame(frame)
    report = {'year': year, 'rows': len(frame), 'sha256': digest,
              'class_counts': {LABELS[i-1]: int((frame['collision_severity'] == i).sum()) for i in [1, 2, 3]},
              'numeric_missing': {key: int(x[key].isna().sum()) for key in NUMERIC},
              'categorical_missing_or_unreported': {key: int((x[key] == '-1').sum()) for key in CATEGORICAL}}
    return frame, x, frame['collision_severity'].to_numpy(dtype=int) - 1, report
