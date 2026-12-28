"""Descriptive GB context associations; no Karnataka weather joins."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from ml.severity.data import ROOT, load_year


def run():
    frame, _, _, _ = load_year(2023)
    cross = pd.crosstab(frame.weather_conditions, frame.collision_severity).reindex(columns=[1, 2, 3], fill_value=0)
    chi, pvalue, _, _ = chi2_contingency(cross)
    n = int(cross.to_numpy().sum())
    rows = [{'weather_code': int(code), 'collisions': int(row.sum()), 'fatal': int(row[1]),
             'serious': int(row[2]), 'slight': int(row[3]), 'fatal_share_percent': round(float(row[1] / row.sum() * 100), 3)} for code, row in cross.iterrows()]
    months = frame.assign(month=pd.to_datetime(frame.date, format='%d/%m/%Y').dt.month).groupby('month').size()
    report = {'geography': 'Great Britain only', 'year': 2023, 'n': n, 'weather_rows': rows,
              'cramers_v': float(np.sqrt(chi / (n * min(cross.shape[0]-1, cross.shape[1]-1)))),
              'chi_square_p_value': float(pvalue), 'monthly_reported_collisions': {str(k): int(v) for k, v in months.items()},
              'interpretation': 'Association among police-reported injury collisions only. No weather exposure denominator; not a causal effect or a journey accident risk.',
              'karnataka_weather_analysis': 'Unavailable: local accident data are annual aggregates, not compatible dated collision records. Current weather is not historical weather.',
              'population_rates': 'Unavailable: no verified contemporaneous population denominators matched to the 38 police units.',
              'spatial_temporal': 'District yearly playback remains available; road-segment hotspot inference and cross-border dataset joins are not supported.'}
    output = ROOT / 'ml/reports/phase5/context-associations.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({'cramers_v':report['cramers_v'],'n':n,'population_rates':'blocked'},indent=2))

if __name__ == '__main__':run()
