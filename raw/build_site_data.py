"""Build the data files for the RoadLens dashboard site."""
import json, os, shutil, math, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import numpy as np
from sklearn.metrics import mean_absolute_error

from ml.predict import run_deployed_model
from ml.model_registry import load_registry, public_summary

SITE = 'files/roadlens-site'
os.makedirs(os.path.join(SITE, 'assets'), exist_ok=True)
os.makedirs(os.path.join(SITE, 'downloads'), exist_ok=True)

merged = pd.read_csv('files/karnataka_bengaluru_accidents_long.csv', dtype={'year': int})
feat = pd.read_csv('files/karnataka_accident_features_long.csv', dtype={'year': int})
comp = pd.read_csv('files/model_comparison_results.csv')
pred_file = pd.read_csv('files/model_predictions_2024.csv')

dist = merged[merged['scope'] == 'Karnataka district/unit'].copy()
stn = merged[merged['scope'] == 'Bengaluru station'].copy()
for c in ['fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes']:
    dist[c] = pd.to_numeric(dist[c], errors='coerce')

# ---------------- model outputs come from the ml/ package ----------------
# 2024 predictions are leave-one-out Lasso (each district predicted by a model
# trained on the other 37). The preferred 2025 forecast is the previous-year
# baseline because no trained model beats it in chronological evaluation
# (see ml/reports/MODEL_EVALUATION.md). The Lasso forecast is kept as the
# research model forecast and is what the explanation pages show.
dep = run_deployed_model(dist)
base = dep['features']
units = dep['units']
d24 = dist[dist['year'] == 2024].set_index('region')
d23 = dist[dist['year'] == 2023].set_index('region')
X23 = dep['X23'].to_numpy(dtype=float)
X24 = dep['X24'].to_numpy(dtype=float)
y24 = dep['y24']
pred = dep['pred_loo']
future_lasso = dep['future_lasso']
future_baseline = dep['future_baseline']
model = dep['model']
lasso = model.named_steps['model']
def _lower_metrics(m):
    return {'r2': m['R2'], 'mae': m['MAE'], 'rmse': m['RMSE'], 'medape': m['MdAPE'],
            'wape': m['WAPE'], 'bias': m['Bias']}
metrics_lasso = _lower_metrics(dep['metrics_lasso'])
metrics_base = _lower_metrics(dep['metrics_base'])
explain = dep['explain']
input_range = dep['input_range']
selected_forecast = 'naive-last-year'
print('LOO Lasso metrics', metrics_lasso)
print('Baseline metrics', metrics_base)

# save the leave-one-out predictions next to the other model outputs
pred_out = pd.DataFrame({
    'district': units,
    'actual_2024_crashes': y24,
    'pred_baseline_2023': X23[:, 0],
    'pred_best_model': np.round(pred, 1),
    'pred_lasso_forecast_2025': np.round(future_lasso, 1),
    'pred_preferred_forecast_2025': np.round(future_baseline, 1),
})
pred_out['error_best'] = (pred_out['pred_best_model'] - pred_out['actual_2024_crashes']).round(1)
pred_out.to_csv('files/model_predictions_2024.csv', index=False)

# keep the comparison table in line with the ml evaluation run
if os.path.exists('files/model_comparison_results.csv'):
    comp = pd.read_csv('files/model_comparison_results.csv')

# risk score: percentile rank of predicted crashes (0 = lowest, 1 = highest)
order = pred.argsort().argsort()
risk = order / (len(pred) - 1)
order25 = future_baseline.argsort().argsort()
risk25 = order25 / (len(future_baseline) - 1)
def band(r):
    return 'High' if r >= 0.70 else ('Medium' if r >= 0.40 else 'Low')

# feature breakdowns per unit (2023, the model's input year)
f23 = feat[feat['year'] == 2023]
f24 = feat[feat['year'] == 2024]
groups = ['cause', 'junction', 'vehicle']
grp_totals = {g: f23[f23['feature_group'] == g].groupby('feature_label')['accidents'].sum() for g in groups}
state_grp = {g: (grp_totals[g] / grp_totals[g].sum()).sort_values(ascending=False) for g in groups}

def top_factors(unit):
    out = {}
    for g in groups:
        t = f23[(f23['region'] == unit) & (f23['feature_group'] == g)].set_index('feature_label')['accidents'].astype(float)
        total = t.sum()
        t = (t / total * 100).sort_values(ascending=False) if total else t
        out[g] = [{'label': k, 'share': round(float(v), 1)} for k, v in t.head(3).items()]
    return out

def all_factors(unit, fdf):
    out = {}
    for g in groups:
        t = fdf[(fdf['region'] == unit) & (fdf['feature_group'] == g)].set_index('feature_label')['accidents'].astype(float)
        total = t.sum()
        t = (t / total * 100).sort_values(ascending=False) if total else t
        out[g] = [{'label': k, 'share': round(float(v), 1)} for k, v in t.items() if v > 0]
    return out

dyear = {y: dist[dist['year'] == y].set_index('region') for y in range(2020, 2025)}

TOTAL_2024 = int(d24['total_crashes'].sum())
TOTAL_2023 = int(d23['total_crashes'].sum())
KILLED_2024 = int(d24['killed'].sum()); KILLED_2023 = int(d23['killed'].sum())
FATAL_2024 = int(d24['fatal_crashes'].sum()); FATAL_2023 = int(d23['fatal_crashes'].sum())
NONFATAL_2024 = int(d24['non_fatal_crashes'].sum()); NONFATAL_2023 = int(d23['non_fatal_crashes'].sum())
INJURED_2024 = int(d24['injured'].sum()); INJURED_2023 = int(d23['injured'].sum())

def pct(a, b):
    return round((a - b) / b * 100, 1)

districts = []
for i, u in enumerate(units):
    r24 = d24.loc[u]; r23 = d23.loc[u]
    unit_trend = []
    for y in range(2020, 2025):
        if u not in dyear[y].index or pd.isna(dyear[y].loc[u, 'total_crashes']):
            unit_trend.append({'year': y, 'crashes': None, 'killed': None})
            continue
        ry = dyear[y].loc[u]
        unit_trend.append({'year': y, 'crashes': int(ry['total_crashes']),
                           'killed': int(ry['killed']) if pd.notna(ry['killed']) else None})
    districts.append({
        'unit': u,
        'crashes2024': int(r24['total_crashes']),
        'crashes2023': int(r23['total_crashes']),
        'killed2024': int(r24['killed']),
        'killed2023': int(r23['killed']),
        'fatal2024': int(r24['fatal_crashes']),
        'fatal2023': int(r23['fatal_crashes']),
        'nonfatal2024': int(r24['non_fatal_crashes']),
        'nonfatal2023': int(r23['non_fatal_crashes']),
        'injured2024': int(r24['injured']),
        'injured2023': int(r23['injured']),
        'predicted2024': round(float(pred[i]), 1),
        'predicted2023': round(float(X23[i, 0]), 1),
        'risk': round(float(risk[i]), 3),
        'band': band(risk[i]),
        'predicted2025': round(float(future_baseline[i]), 1),
        'predicted2025Lasso': round(float(future_lasso[i]), 1),
        'risk2025': round(float(risk25[i]), 3),
        'band2025': band(risk25[i]),
        'trend': unit_trend,
        'factors': top_factors(u),
        'factors2024': all_factors(u, f24),
    })
districts.sort(key=lambda d: -d['risk'])
for i, d in enumerate(sorted(districts, key=lambda x: -x['crashes2024'])):
    d['rankCrashes'] = i + 1
for i, d in enumerate(districts):
    d['rankRisk'] = i + 1
for d in districts:
    d['stateShare'] = round(d['crashes2024'] / TOTAL_2024 * 100, 2)

# ---------------- trend ----------------
years = list(range(2020, 2025))
trend = []
for y in years:
    sub = dist[dist['year'] == y]
    trend.append({
        'year': y,
        'crashes': int(sub['total_crashes'].sum()),
        'killed': int(sub['killed'].sum()),
        'fatal': int(sub['fatal_crashes'].sum()) if sub['fatal_crashes'].notna().any() else None,
        'nonfatal': int(sub['non_fatal_crashes'].sum()) if sub['non_fatal_crashes'].notna().any() else None,
        'injured': int(sub['injured'].sum()) if sub['injured'].notna().any() else None,
    })

# ---------------- stations ----------------
coords = json.load(open('raw/geo/station_coords.json'))
sgrp = stn.groupby('region').agg(
    total=('total_crashes', 'sum'), fatal=('fatal_crashes', 'sum'),
    nonfatal=('non_fatal_crashes', 'sum'), killed=('killed', 'sum'),
).reset_index()
s22 = stn[stn['year'] == 2022].set_index('region')
s21 = stn[stn['year'] == 2021].set_index('region')
stn_year = {int(y): g.set_index('region') for y, g in stn.groupby('year')}
sm = sgrp.set_index('region')
station_totals = []
stations = []
for name, row in sm.iterrows():
    c = coords.get(name, {})
    if c.get('lat') is None and name == 'U.Gate':
        c = {'lat': 12.9795, 'lon': 77.6155}  # approximate: Ulsoor Gate
    if c.get('lat') is None:
        continue
    prev = float(s21.loc[name, 'total_crashes']) if name in s21.index else None
    cur = float(s22.loc[name, 'total_crashes']) if name in s22.index else None
    st_trend = []
    for y in range(2018, 2023):
        yt = stn_year.get(y)
        if yt is not None and name in yt.index:
            r = yt.loc[name]
            st_trend.append({'year': y, 'crashes': int(r['total_crashes']),
                             'fatal': int(r['fatal_crashes']) if pd.notna(r['fatal_crashes']) else None,
                             'killed': int(r['killed']) if pd.notna(r['killed']) else None,
                             'injured': int(r['injured']) if pd.notna(r['injured']) else None})
    stations.append({
        'name': name,
        'lat': c['lat'], 'lon': c['lon'],
        'total': int(row['total']), 'fatal': int(row['fatal']),
        'nonfatal': int(row['nonfatal']), 'killed': int(row['killed']),
        'y2022': int(cur) if cur is not None else None,
        'y2021': int(prev) if prev is not None else None,
        'change_pct': round((cur - prev) / prev * 100, 1) if prev else None,
        'trend': st_trend,
    })
station_totals = sum(s['total'] for s in stations)
stations.sort(key=lambda s: -s['total'])
st_max = stations[0]['total']
for s in stations:
    s['share'] = round(s['total'] / st_max, 3)
    s['cityShare'] = round(s['total'] / station_totals * 100, 1)

# ---------------- district polygon mapping + slim geo ----------------
poly_map = {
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
dmap = {d['unit']: d for d in districts}
poly_info = {}
POLY_NUM = ['crashes2024', 'crashes2023', 'killed2024', 'killed2023', 'fatal2024', 'fatal2023',
            'nonfatal2024', 'nonfatal2023', 'injured2024', 'injured2023']
for u, p in poly_map.items():
    if p is None or u not in dmap:
        continue
    info = poly_info.setdefault(p, {'units': [], **{k: 0 for k in POLY_NUM},
                                    'predicted2024': 0.0, 'risk': 0.0,
                                    'predicted2025': 0.0, 'predicted2025Lasso': 0.0, 'risk2025': 0.0,
                                    'trend': {str(y): 0 for y in range(2020, 2025)}})
    d = dmap[u]
    info['units'].append(u)
    for k in POLY_NUM:
        info[k] += d[k]
    for row in d['trend']:
        if row['crashes'] is not None:
            info['trend'][str(row['year'])] += row['crashes']
    info['predicted2024'] = round(info['predicted2024'] + d['predicted2024'], 1)
    info['predicted2025'] = round(info['predicted2025'] + d['predicted2025'], 1)
    info['predicted2025Lasso'] = round(info['predicted2025Lasso'] + d['predicted2025Lasso'], 1)
    info['risk'] = max(info['risk'], d['risk'])
    info['risk2025'] = max(info['risk2025'], d['risk2025'])
for p, info in poly_info.items():
    info['band'] = band(info['risk'])
    info['band2025'] = band(info['risk2025'])
    info['trend'] = [{'year': int(y), 'crashes': v} for y, v in sorted(info['trend'].items())]
    info['stateShare'] = round(info['crashes2024'] / TOTAL_2024 * 100, 2)
    info['units'].sort(key=lambda u: -dmap[u]['risk'])
poly_rank = sorted(poly_info.items(), key=lambda kv: -kv[1]['crashes2024'])
for i, (p, info) in enumerate(poly_rank):
    info['rankCrashes'] = i + 1
poly_rank_risk = sorted(poly_info.items(), key=lambda kv: -kv[1]['risk'])
for i, (p, info) in enumerate(poly_rank_risk):
    info['rankRisk'] = i + 1

# slim geojson, round coords
geo_path = 'raw/geo/ka_districts.geojson'
if os.path.isfile(geo_path):
    with open(geo_path, encoding='utf-8') as f:
        geo = json.load(f)
else:
    # Use the shipped 2011 boundaries when the source checkout is unavailable.
    with open(os.path.join(SITE, 'geo.js'), encoding='utf-8') as f:
        snapshot = f.read().strip()
    prefix = 'window.KA_DISTRICTS = '
    if not snapshot.startswith(prefix) or not snapshot.endswith(';'):
        raise ValueError('Invalid district boundaries in the shipped geo.js')
    geo = json.loads(snapshot[len(prefix):-1])
def rnd(o):
    if isinstance(o, float):
        return round(o, 4)
    if isinstance(o, list):
        return [rnd(v) for v in o]
    if isinstance(o, dict):
        return {k: rnd(v) for k, v in o.items()}
    return o
features = []
centers = {}
for f in geo['features']:
    name = f['properties'].get('dtname') or f['properties']['name']
    geom = rnd(f['geometry'])
    features.append({'type': 'Feature', 'properties': {'name': name}, 'geometry': geom})
    # rough centroid: average of all coordinates (good enough for a dot)
    pts = []
    def collect(o):
        if isinstance(o, list) and o and isinstance(o[0], (int, float)):
            pts.append(o)
        elif isinstance(o, list):
            for x in o: collect(x)
    collect(geom['coordinates'])
    arr = np.array(pts)
    centers[name] = {'lat': round(float(arr[:, 1].mean()), 4), 'lon': round(float(arr[:, 0].mean()), 4)}
slim = {'type': 'FeatureCollection', 'features': features}

# hotspots: every High-risk district area
hotspots = []
for p, info in sorted(poly_info.items(), key=lambda kv: -kv[1]['risk']):
    if info['band'] == 'High' and p in centers:
        hotspots.append({'name': p, 'lat': centers[p]['lat'], 'lon': centers[p]['lon'],
                         'risk': round(info['risk'], 3), 'band': info['band'],
                         'predicted': info['predicted2024'], 'crashes2024': info['crashes2024'],
                         'units': info['units']})

# model comparison kept only for clarity
comp = comp.copy()
for c in ['MAE', 'RMSE', 'median_abs_pct_error', 'WAPE', 'bias']:
    if c in comp.columns:
        comp[c] = pd.to_numeric(comp[c], errors='coerce').round(1)
if 'R2' in comp.columns:
    comp['R2'] = pd.to_numeric(comp['R2'], errors='coerce').round(2)
comparison = json.loads(comp.sort_values('MAE', na_position='last').to_json(orient='records'))

# chronological evaluation and registry summary from ml/artifacts
try:
    _ml_metrics = json.load(open('ml/artifacts/metrics.json'))
    chrono = _ml_metrics.get('chronological', {})
except Exception:
    chrono = {}
chrono_rows = []
for r in chrono.get('models', []):
    chrono_rows.append({
        'model': r.get('label', r.get('model')), 'id': r.get('model'),
        'MAE': r.get('MAE'), 'RMSE': r.get('RMSE'), 'R2': r.get('R2'),
        'MdAPE': r.get('MdAPE'), 'WAPE': r.get('WAPE'), 'Bias': r.get('Bias'),
        'pooled_MAE': r.get('pooled_MAE'),
        'folds': {y: (v or {}).get('MAE') for y, v in (r.get('folds') or {}).items()},
        'note': r.get('status'),
    })
try:
    registry = public_summary(load_registry())
except Exception:
    registry = {}

# coefficients of the deployed explanation model (from ml/explain.py)
coefs = [{'feature': f, 'coef': round(float(c), 2)} for f, c in zip(explain['features'], explain['coef'])]

# state 2024 feature splits. Each group is shown against its own base:
# cause and vehicle counts are shares of all 43,062 crashes; junction counts are
# shares of crashes with a recorded junction type (the junction table is not complete).
def split(group, base_total, base_label):
    t = feat[(feat['year'] == 2024) & (feat['feature_group'] == group)].groupby('feature_label')['accidents'].sum().sort_values(ascending=False)
    tot = t.sum()
    return {'base': base_label, 'baseTotal': int(base_total), 'rows': [
        {'label': k, 'accidents': int(v), 'share': round(float(v / base_total * 100), 1),
         'shareGroup': round(float(v / tot * 100), 1)} for k, v in t.items()]}
splits = {
    'cause': split('cause', TOTAL_2024, 'all crashes'),
    'junction': split('junction', int(feat[(feat['year'] == 2024) & (feat['feature_group'] == 'junction')]['accidents'].sum(numeric_only=True)), 'junction crashes'),
    'vehicle': split('vehicle', TOTAL_2024, 'all crashes'),
}

# compact tables for the Dataset Explorer page (rows as arrays, NaN -> None)
def clean_rows(df, cols):
    out = []
    for rec in df[cols].itertuples(index=False, name=None):
        out.append([None if (isinstance(v, float) and math.isnan(v)) else (int(v) if hasattr(v, 'item') and not isinstance(v, str) else v) for v in rec])
    return out

def build_explorer():
    t = merged[merged['scope'] == 'Karnataka district/unit'].copy()
    s = merged[merged['scope'] == 'Bengaluru station'].copy()
    f = feat[['region', 'year', 'feature_group', 'feature_label', 'accidents', 'killed']].copy()
    p = pred_out[['district', 'actual_2024_crashes', 'pred_baseline_2023', 'pred_best_model', 'error_best',
                  'pred_lasso_forecast_2025', 'pred_preferred_forecast_2025']].copy()
    return {
        'totals': {
            'name': 'District & unit totals', 'period': '2020-2024', 'source': 'Karnataka State Police via OpenCity',
            'cols': ['region', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes'],
            'rows': clean_rows(t.sort_values(['region', 'year']), ['region', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes']),
        },
        'stations': {
            'name': 'Bengaluru station totals', 'period': '2018-2022', 'source': 'Bengaluru Traffic Police via OpenCity',
            'cols': ['region', 'zone', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes'],
            'rows': clean_rows(s.sort_values(['region', 'year']), ['region', 'zone', 'year', 'fatal_crashes', 'killed', 'non_fatal_crashes', 'injured', 'total_crashes']),
        },
        'features': {
            'name': 'Feature table (cause, junction, vehicle)', 'period': '2023-2024', 'source': 'KSP Road Accidents in Karnataka reports via OpenCity',
            'cols': ['region', 'year', 'feature_group', 'feature_label', 'accidents', 'killed'],
            'rows': clean_rows(f.sort_values(['year', 'region', 'feature_group', 'feature_label']), ['region', 'year', 'feature_group', 'feature_label', 'accidents', 'killed']),
        },
        'predictions': {
            'name': '2024 backtest and 2025 forecast', 'period': '2024-2025', 'source': 'Lasso leave-one-out backtest; 2025 forecast from ml/ registry (preferred = previous-year baseline)',
            'cols': ['district', 'actual_2024_crashes', 'pred_baseline_2023', 'pred_best_model', 'error_best',
                     'pred_lasso_forecast_2025', 'pred_preferred_forecast_2025'],
            'rows': clean_rows(p.sort_values('district'), ['district', 'actual_2024_crashes', 'pred_baseline_2023', 'pred_best_model', 'error_best',
                     'pred_lasso_forecast_2025', 'pred_preferred_forecast_2025']),
        },
    }

data = {
    'kpis': {
        'crashes': {'value': TOTAL_2024, 'change': pct(TOTAL_2024, TOTAL_2023)},
        'fatal': {'value': FATAL_2024, 'change': pct(FATAL_2024, FATAL_2023)},
        'killed': {'value': KILLED_2024, 'change': pct(KILLED_2024, KILLED_2023)},
        'injured': {'value': INJURED_2024, 'change': pct(INJURED_2024, INJURED_2023)},
        'nonfatal': {'value': NONFATAL_2024, 'change': pct(NONFATAL_2024, NONFATAL_2023)},
    },
    'trend': trend,
    'districts': districts,
    'polyInfo': poly_info,
    'polyCenters': centers,
    'stations': stations,
    'hotspots': hotspots,
    'explorer': build_explorer(),
    'model': {
        'name': 'Lasso regression',
        'version': 'v1.0-lasso-2023-2024',
        'alpha': round(float(lasso.alpha_), 4),
        'train': {
            'units': int(len(units)), 'featureYear': 2023, 'targetYear': 2024,
            'features': len(base), 'cv': 5, 'seed': 42,
            'pipeline': 'StandardScaler -> LassoCV(cv=5, random_state=42)',
            'featuresList': ['total_crashes', 'killed', 'injured', 'fatal_crashes', 'non_fatal_crashes'],
        },
        'inputs': 'last-year totals (crashes, killed, injured, fatal, non-fatal)',
        **{k: metrics_lasso[k] for k in ['r2', 'mae', 'rmse', 'medape']},
        'baseline': metrics_base,
        'eval': 'leave-one-out: each district predicted by a model trained on the other 37',
        'forecast2025': {
            'total': round(float(future_baseline.sum()), 0),
            'model': 'Same as last year (previous-year baseline)',
            'note': 'Preferred forecast: next year = last recorded year (2024). No trained model beats this rule in chronological testing. Untested: this release has no comparable 2025 district totals.',
        },
        'forecast2025Lasso': {
            'total': round(float(future_lasso.sum()), 0),
            'model': 'Lasso regression (research model)',
            'note': 'Lasso trained on 2023 to 2024 pairs and applied to 2024 totals. Untested forecast, not a backtest.',
        },
        'preferred': {
            'id': selected_forecast,
            'name': 'Same as last year (previous-year baseline)',
            'method': 'predict next year = previous year total',
            'reason': 'Chronological rolling-origin test: the baseline has the lowest MAE on the 2024 test year; no trained model beats it.',
        },
        'chronological': {
            'split': chrono.get('split', ''),
            'inputs': ['total_crashes', 'killed'],
            'inputsNote': '2020-2022 rows have only total crashes and people killed; fatal, non-fatal and injured counts start in 2023.',
            'selected': chrono.get('selected_forecast_model', selected_forecast),
            'models': chrono_rows,
        },
        'inputRange': input_range,
        'registry': registry,
        'note': '2024 predictions are leave-one-out. The simple rule "same as last year" is still the best result. Lasso is the best trained model; it is the model used for explanations and the What-If Simulator.',
        'coefs': coefs,
        'explain': explain,
        'fullModelMae': round(float(mean_absolute_error(y24, model.predict(X23))), 1),
        'comparison': comparison,
    },
    'meta': {
        'latestDataYear': 2024,
        'stationDataYears': '2018-2022',
        'forecastTargetYear': 2025,
        'dataVersion': 'roadlens-data-2026.12',
        'modelSelected': selected_forecast,
    },
    'splits': splits,
    'sources': {
        'district': 'Karnataka State Police (KSP) reports via OpenCity, 2020-2024',
        'station': 'Bengaluru Traffic Police station tables via OpenCity, 2018-2022',
        'boundaries': 'Karnataka district boundaries (2011 Census set, 30 districts) via datta07/INDIAN-SHAPEFILES',
        'points': 'Station and district points are approximate OpenStreetMap locations',
    },
}

with open(os.path.join(SITE, 'data.js'), 'w') as f:
    f.write('window.DASH_DATA = ' + json.dumps(data, separators=(',', ':')) + ';\n')
with open(os.path.join(SITE, 'geo.js'), 'w') as f:
    f.write('window.KA_DISTRICTS = ' + json.dumps(slim, separators=(',', ':')) + ';\n')

# copy charts and downloads
if os.path.isdir('files/charts'):
    for png in os.listdir('files/charts'):
        if png.endswith('.png'):
            shutil.copy(os.path.join('files/charts', png), os.path.join(SITE, 'assets', png))
for f in ['karnataka_bengaluru_accidents_long.csv', 'karnataka_bengaluru_accidents_with_features.csv',
          'karnataka_accident_features_long.csv', 'model_comparison_results.csv',
          'model_predictions_2024.csv', 'accident_charts.pdf']:
    shutil.copy(os.path.join('files', f), os.path.join(SITE, 'downloads', f))

print('units', len(units), 'districts', len(districts), 'polygons', len(features), 'stations', len(stations))
print('KPIs', data['kpis'])
print('pred range', round(pred.min(), 1), round(pred.max(), 1))
print('2025 preferred forecast total', data['model']['forecast2025']['total'], 'lasso', data['model']['forecast2025Lasso']['total'])
print('splits', {g: (s['base'], s['baseTotal'], s['rows'][0]) for g, s in splits.items()})
print('bands', pd.Series([d['band'] for d in districts]).value_counts().to_dict())
print('hotspots', [(h['name'], h['risk']) for h in hotspots])
print('files sizes:', {f: os.path.getsize(os.path.join(SITE, f)) for f in ['data.js', 'geo.js']})
