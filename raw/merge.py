import csv

rows = []

# 1) Karnataka district-wise (2020-2023)
with open('raw/karnataka_district_2020_2023.csv', newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        name = (r['District'] or '').strip()
        if not name or name.upper() == 'TOTAL':
            continue
        for y in ('2020', '2021', '2022', '2023'):
            rows.append({
                'scope': 'Karnataka district/unit',
                'region': name,
                'zone': '',
                'year': y,
                'fatal_crashes': '',
                'killed': r[f'Deaths {y}'].strip(),
                'non_fatal_crashes': '',
                'injured': '',
                'total_crashes': r[f'Road Crashes {y}'].strip(),
                'source': 'Karnataka State Police (OpenCity)',
            })

# 2) Bengaluru station-wise 2018-2020
with open('raw/btp_station_2018_2020.csv', newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        st = (r['Station'] or '').strip()
        if not st or st.lower() == 'grand total':
            continue
        for y in ('2018', '2019', '2020'):
            rows.append({
                'scope': 'Bengaluru station',
                'region': st,
                'zone': (r['Zone'] or '').strip(),
                'year': y,
                'fatal_crashes': r[f'{y} - Fatal'].strip(),
                'killed': r[f'{y} - Killed'].strip(),
                'non_fatal_crashes': r[f'{y} - Non-Fatal'].strip(),
                'injured': r[f'{y} - Injured'].strip(),
                'total_crashes': r[f'{y} - Total Cases'].strip(),
                'source': 'Bengaluru Traffic Police (OpenCity)',
            })

# 3) Bengaluru station-wise 2021-2022
with open('raw/btp_station_2021_2022.csv', newline='', encoding='utf-8-sig') as f:
    for r in csv.DictReader(f):
        st = (r['Station'] or '').strip()
        if not st or st.lower() == 'grand total':
            continue
        for y in ('2021', '2022'):
            rows.append({
                'scope': 'Bengaluru station',
                'region': st,
                'zone': (r['Zone'] or '').strip(),
                'year': y,
                'fatal_crashes': r[f'{y} - Fatal'].strip(),
                'killed': r[f'{y} - Killed'].strip(),
                'non_fatal_crashes': r[f'{y} - Non-Fatal'].strip(),
                'injured': r[f'{y} - Injured'].strip(),
                'total_crashes': r[f'{y} - Total Cases'].strip(),
                'source': 'Bengaluru Traffic Police (OpenCity)',
            })

fields = ['scope', 'region', 'zone', 'year', 'fatal_crashes', 'killed',
          'non_fatal_crashes', 'injured', 'total_crashes', 'source']

rows.sort(key=lambda x: (x['scope'], x['region'], x['year']))

with open('files/karnataka_bengaluru_accidents_long.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)

print('rows:', len(rows))
print('district rows:', sum(1 for r in rows if r['scope'].startswith('Karnataka')))
print('station rows:', sum(1 for r in rows if r['scope'] == 'Bengaluru station'))
print('years:', sorted({r['year'] for r in rows}))
