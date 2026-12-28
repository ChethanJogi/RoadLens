import csv, re
import pdfplumber

def norm(s):
    return re.sub(r'\s+', ' ', (s or '').strip())

# ---------- Category name cleanup ----------
CAUSE_MAP = {
    'Over Speeding': 'overspeeding',
    'Drunken Driving/ Consumption of Alcohon & Drug': 'drunken_driving',
    'Driving on Wrong Side': 'wrong_side',
    'Jumping Red Light': 'jumping_red_light',
    'Use of Mobile Phone': 'mobile_phone',
}
JUNCTION_MAP = {
    'T - Junction': 't_junction',
    'Y - Junction': 'y_junction',
    'Four Arm Junction': 'four_arm_junction',
    'Staggered Junction': 'staggered_junction',
    'Round About Junction': 'roundabout_junction',
}
VEHICLE_MAP = {
    'Motorised Two Wheeler': 'motorised_two_wheeler',
    'Autorickshaw': 'autorickshaw',
    'Car/Jeep/Van/Taxi': 'car_jeep_van_taxi',
    'Bus': 'bus',
    'Truck/Lorry': 'truck_lorry',
    'E-Rickshaw': 'e_rickshaw',
    'Bicycle': 'bicycle',
    'Pedastrain': 'pedestrian',
    'Pedestrian': 'pedestrian',
    'Others': 'others',
}
LABEL = {
    'overspeeding': 'Over speeding', 'drunken_driving': 'Drunken driving',
    'wrong_side': 'Driving on wrong side', 'jumping_red_light': 'Jumping red light',
    'mobile_phone': 'Use of mobile phone',
    't_junction': 'T-Junction', 'y_junction': 'Y-Junction',
    'four_arm_junction': 'Four arm junction', 'staggered_junction': 'Staggered junction',
    'roundabout_junction': 'Round about junction',
    'motorised_two_wheeler': 'Motorised two wheeler', 'autorickshaw': 'Autorickshaw',
    'car_jeep_van_taxi': 'Car/Jeep/Van/Taxi', 'bus': 'Bus', 'truck_lorry': 'Truck/Lorry',
    'e_rickshaw': 'E-Rickshaw', 'bicycle': 'Bicycle', 'pedestrian': 'Pedestrian',
    'others': 'Others',
}
REGION_FIX = {'Vijayanagar': 'Vijayanagara'}

def fix_region(n):
    n = norm(n)
    return REGION_FIX.get(n, n)

def parse_annex(pdf, pages, group, bsize, name_map):
    rows = []
    for pg in pages:
        tbl = pdf.pages[pg - 1].extract_tables()[0]
        hi = next(i for i, r in enumerate(tbl)
                  if any((c or '').strip().upper() == 'SL NO' for c in r))
        hdr = tbl[hi]
        starts = [j for j, c in enumerate(hdr) if j >= 2 and norm(c)]
        for r in tbl[hi + 1:]:
            c0 = norm(r[0]).upper()
            c1 = norm(r[1])
            if not (c0.isdigit() and c1):
                continue  # skip header remnants and TOTAL row
            for s in starts:
                raw_name = norm(hdr[s])
                key = name_map[raw_name]
                vals = [(r[s + k] or '').strip() for k in range(bsize)]
                rows.append({
                    'region': fix_region(c1),
                    'feature_group': group,
                    'feature_key': key,
                    'accidents': int(vals[0]),
                    'killed': int(vals[1]),
                    'grievously_injured': int(vals[2]),
                    'minor_injured': int(vals[3]),
                    'total_injured': int(vals[4]) if bsize == 5 else '',
                })
    return rows

def parse_annex1(pdf, page, year):
    """District totals: fatal cases, killed, non-fatal cases, injured."""
    tbl = pdf.pages[page - 1].extract_tables()[0]
    out = {}
    for r in tbl[1:]:
        name = fix_region(norm(r[1]))
        if not name:
            continue
        out[name] = {
            'fatal_crashes': int(r[2]), 'killed': int(r[3]),
            'non_fatal_crashes': int(r[4]), 'injured': int(r[5]),
            'total_crashes': int(r[2]) + int(r[4]),
        }
    return out

pdf23 = pdfplumber.open('raw/ksp_2023.pdf')
pdf24 = pdfplumber.open('raw/ksp_2024.pdf')

features = []
specs = [
    ('2023', pdf23, [74, 75, 76], 'junction', 5, JUNCTION_MAP),
    ('2023', pdf23, [82, 83, 84, 85, 86], 'vehicle', 4, VEHICLE_MAP),
    ('2023', pdf23, [101, 102, 103, 104, 105], 'cause', 5, CAUSE_MAP),
    ('2024', pdf24, [80, 81, 82], 'junction', 5, JUNCTION_MAP),
    ('2024', pdf24, [88, 89, 90, 91, 92], 'vehicle', 4, VEHICLE_MAP),
    ('2024', pdf24, [107, 108, 109, 110, 111], 'cause', 5, CAUSE_MAP),
]
for year, pdf, pgs, grp, bs, nmap in specs:
    for row in parse_annex(pdf, pgs, grp, bs, nmap):
        row['year'] = year
        features.append(row)

# ---------- Long feature file ----------
fl_fields = ['scope', 'region', 'year', 'feature_group', 'feature', 'feature_label',
             'accidents', 'killed', 'grievously_injured', 'minor_injured',
             'total_injured', 'source']
with open('files/karnataka_accident_features_long.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fl_fields)
    w.writeheader()
    for r in sorted(features, key=lambda x: (x['year'], x['feature_group'], x['region'], x['feature_key'])):
        w.writerow({
            'scope': 'Karnataka district/unit',
            'region': r['region'],
            'year': r['year'],
            'feature_group': r['feature_group'],
            'feature': r['feature_key'],
            'feature_label': LABEL[r['feature_key']],
            'accidents': r['accidents'],
            'killed': r['killed'],
            'grievously_injured': r['grievously_injured'],
            'minor_injured': r['minor_injured'],
            'total_injured': r['total_injured'],
            'source': f"Karnataka State Police, Road Accidents in Karnataka {r['year']} report",
        })

# ---------- District totals 2023 / 2024 from Annexure-1 ----------
tot23 = parse_annex1(pdf23, 41, '2023')
tot24 = parse_annex1(pdf24, 47, '2024')

# ---------- Base rows: district from CSV ----------
base = []
with open('raw/karnataka_district_2020_2023.csv', newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        name = fix_region(r['District'])
        if not name or name.upper() == 'TOTAL':
            continue
        for y in ('2020', '2021', '2022', '2023'):
            rec = {
                'scope': 'Karnataka district/unit', 'region': name, 'zone': '', 'year': y,
                'fatal_crashes': '', 'killed': r[f'Deaths {y}'].strip(),
                'non_fatal_crashes': '', 'injured': '', 'total_crashes': r[f'Road Crashes {y}'].strip(),
                'source': 'Karnataka State Police (OpenCity)',
            }
            if y == '2023' and name in tot23:
                t = tot23[name]
                rec['fatal_crashes'] = t['fatal_crashes']
                rec['killed'] = t['killed']
                rec['non_fatal_crashes'] = t['non_fatal_crashes']
                rec['injured'] = t['injured']
                rec['total_crashes'] = t['total_crashes']
            base.append(rec)

# 2024 district rows
for name, t in tot24.items():
    base.append({
        'scope': 'Karnataka district/unit', 'region': name, 'zone': '', 'year': '2024',
        'fatal_crashes': t['fatal_crashes'], 'killed': t['killed'],
        'non_fatal_crashes': t['non_fatal_crashes'], 'injured': t['injured'],
        'total_crashes': t['total_crashes'],
        'source': 'Karnataka State Police, Road Accidents in Karnataka 2024 report',
    })

# ---------- Bengaluru station rows ----------
for fn, years in [('raw/btp_station_2018_2020.csv', ('2018', '2019', '2020')),
                  ('raw/btp_station_2021_2022.csv', ('2021', '2022'))]:
    with open(fn, newline='', encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            st = norm(r['Station'])
            if not st or st.lower() == 'grand total':
                continue
            for y in years:
                base.append({
                    'scope': 'Bengaluru station', 'region': st, 'zone': norm(r['Zone']), 'year': y,
                    'fatal_crashes': r[f'{y} - Fatal'].strip(), 'killed': r[f'{y} - Killed'].strip(),
                    'non_fatal_crashes': r[f'{y} - Non-Fatal'].strip(), 'injured': r[f'{y} - Injured'].strip(),
                    'total_crashes': r[f'{y} - Total Cases'].strip(),
                    'source': 'Bengaluru Traffic Police (OpenCity)',
                })

base_fields = ['scope', 'region', 'zone', 'year', 'fatal_crashes', 'killed',
               'non_fatal_crashes', 'injured', 'total_crashes', 'source']
base.sort(key=lambda x: (x['scope'], x['region'], x['year']))

with open('files/karnataka_bengaluru_accidents_long.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=base_fields)
    w.writeheader()
    w.writerows(base)

# ---------- Wide feature lookup ----------
feat_cols = []
groups = [('cause', CAUSE_MAP), ('junction', JUNCTION_MAP), ('vehicle', VEHICLE_MAP)]
for grp, nmap in groups:
    for k in nmap.values():
        if k not in [c[0] for c in feat_cols]:
            feat_cols.append((k, grp))
# de-duplicate preserving order
seen = set(); cols = []
for k, g in feat_cols:
    if k in seen: continue
    seen.add(k); cols.append((k, g))

lookup = {}
for r in features:
    lookup.setdefault((r['region'], r['year']), {})[r['feature_key']] = r

wide_fields = base_fields + [f"{g}_{k}_accidents" for k, g in cols] + [f"{g}_{k}_killed" for k, g in cols]
with open('files/karnataka_bengaluru_accidents_with_features.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=wide_fields)
    w.writeheader()
    for rec in base:
        out = dict(rec)
        lk = lookup.get((rec['region'], rec['year']), {})
        for k, g in cols:
            out[f"{g}_{k}_accidents"] = lk[k]['accidents'] if k in lk else ''
            out[f"{g}_{k}_killed"] = lk[k]['killed'] if k in lk else ''
        w.writerow(out)

print('feature long rows:', len(features))
print('base rows:', len(base), '| district:', sum(1 for r in base if r['scope'].startswith('Karnataka')), '| station:', sum(1 for r in base if r['scope'] == 'Bengaluru station'))
print('wide rows:', len(base), 'cols:', len(wide_fields))
print('feature cols:', len(cols))
print('2024 district total accidents:', sum(v['total_crashes'] for v in tot24.values()))
print('2024 district total killed:', sum(v['killed'] for v in tot24.values()))
print('2023 district total accidents:', sum(v['total_crashes'] for v in tot23.values()))
