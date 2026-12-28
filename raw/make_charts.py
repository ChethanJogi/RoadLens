"""Build the chart set from the merged accident files."""
import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

OUT = 'files/charts'
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    'font.family': 'DejaVu Sans',
    'font.size': 11,
    'axes.titlesize': 13,
    'axes.titleweight': 'bold',
    'axes.labelsize': 11,
    'axes.edgecolor': '#B0BEC5',
    'axes.spines.top': False,
    'axes.spines.right': False,
    'axes.grid': True,
    'grid.color': '#E0E0E0',
    'grid.linewidth': 0.8,
    'figure.facecolor': 'white',
    'savefig.bbox': 'tight',
})
PALETTE = ['#1f4e79', '#2e86ab', '#5fa8d3', '#f4a261', '#e76f51', '#2a9d8f', '#8ab17d']

df = pd.read_csv('files/karnataka_bengaluru_accidents_long.csv', dtype={'year': int})
feat = pd.read_csv('files/karnataka_accident_features_long.csv', dtype={'year': int})
dist = df[df['scope'] == 'Karnataka district/unit']
stn = df[df['scope'] == 'Bengaluru station']

charts = []

def save(fig, name, pdf):
    fig.savefig(os.path.join(OUT, name), dpi=200)
    pdf.savefig(fig)
    charts.append(name)
    plt.close(fig)

def add_note(fig, text):
    fig.text(0.01, 0.01, text, fontsize=8.5, color='#555555', ha='left', va='bottom')

pdf = PdfPages('files/accident_charts.pdf')

# ------------------------------------------------------------------
# 1. Karnataka crash and death trend, 2020-2024
# ------------------------------------------------------------------
trend = dist.groupby('year')[['total_crashes', 'killed']].sum()
fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
fig.suptitle('Karnataka: road crash trend, 2020-2024', fontsize=15, fontweight='bold', y=1.02)

ax = axes[0]
bars = ax.bar(trend.index.astype(str), trend['total_crashes'], color=PALETTE[0], width=0.62)
for b, v in zip(bars, trend['total_crashes']):
    ax.text(b.get_x() + b.get_width() / 2, v + 600, f'{int(v):,}', ha='center', fontsize=9.5, fontweight='bold')
ax.set_title('Total crashes')
ax.set_ylabel('Number of crashes')
ax.set_ylim(0, trend['total_crashes'].max() * 1.18)
ax.grid(axis='x', visible=False)

ax = axes[1]
ax.plot(trend.index.astype(str), trend['killed'], marker='o', color=PALETTE[4], linewidth=2.6, markersize=8)
for x, v in zip(range(len(trend)), trend['killed']):
    ax.annotate(f'{int(v):,}', (x, v), textcoords='offset points', xytext=(0, 11), ha='center', fontsize=9.5, fontweight='bold')
ax.set_title('People killed')
ax.set_ylabel('Number killed')
ax.set_ylim(trend['killed'].min() * 0.85, trend['killed'].max() * 1.12)
ax.grid(axis='x', visible=False)

add_note(fig, 'Source: KSP reports via OpenCity, district/unit totals. 2020 was lower because of COVID-19 travel limits.')
fig.tight_layout()
save(fig, '01_karnataka_crash_trend.png', pdf)

# ------------------------------------------------------------------
# 2. Coastal districts trend
# ------------------------------------------------------------------
coastal = ['Uttara Kannada', 'Udupi', 'Dakshina Kannada', 'Mangaluru City']
c = dist[dist['region'].isin(coastal)]
piv_cr = c.pivot(index='year', columns='region', values='total_crashes')[coastal]
piv_kl = c.pivot(index='year', columns='region', values='killed')[coastal]

fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True)
fig.suptitle('Coastal Karnataka: crashes and deaths by district, 2020-2024', fontsize=15, fontweight='bold', y=1.03)
for i, unit in enumerate(coastal):
    axes[0].plot(piv_cr.index.astype(str), piv_cr[unit], marker='o', color=PALETTE[i], linewidth=2.3, label=unit)
    axes[1].plot(piv_kl.index.astype(str), piv_kl[unit], marker='o', color=PALETTE[i], linewidth=2.3, label=unit)
axes[0].set_title('Total crashes')
axes[0].set_ylabel('Number of crashes')
axes[1].set_title('People killed')
axes[1].set_ylabel('Number killed')
for ax in axes:
    ax.grid(axis='x', visible=False)
axes[1].legend(frameon=False, fontsize=9.5, loc='upper left')
add_note(fig, 'Dakshina Kannada, Udupi and Uttara Kannada are the coastal districts. Mangaluru City is shown separately as a city unit.')
fig.tight_layout()
save(fig, '02_coastal_districts.png', pdf)

# ------------------------------------------------------------------
# 3. Top Bengaluru police stations, 2018-2022
# ------------------------------------------------------------------
top = stn.groupby('region')[['fatal_crashes', 'non_fatal_crashes', 'total_crashes']].sum().sort_values('total_crashes', ascending=False).head(12).iloc[::-1]
fig, ax = plt.subplots(figsize=(10.5, 6.2))
y = np.arange(len(top))
ax.barh(y, top['non_fatal_crashes'], color=PALETTE[2], height=0.68, label='Non-fatal crashes')
ax.barh(y, top['fatal_crashes'], left=top['non_fatal_crashes'], color=PALETTE[4], height=0.68, label='Fatal crashes')
for yi, tot in zip(y, top['total_crashes']):
    ax.text(tot + 15, yi, f'{int(tot):,}', va='center', fontsize=9.5, fontweight='bold')
ax.set_yticks(y)
ax.set_yticklabels(top.index, fontsize=10.5)
ax.set_xlabel('Total crashes, 2018-2022')
ax.set_title('Bengaluru: top 12 traffic police stations by total crashes, 2018-2022', fontsize=14, pad=12)
ax.set_xlim(0, top['total_crashes'].max() * 1.12)
ax.grid(axis='y', visible=False)
ax.legend(frameon=False, loc='lower right')
add_note(fig, 'Source: Bengaluru Traffic Police station-wise tables via OpenCity, summed over 2018-2022. A station covers its local road area, not the whole city.')
fig.tight_layout()
save(fig, '03_top_bengaluru_stations.png', pdf)

# ------------------------------------------------------------------
# 4. Cause / junction / vehicle splits, 2024
# ------------------------------------------------------------------
f24 = feat[feat['year'] == 2024]
TOTAL_CRASHES_2024 = dist[dist['year'] == 2024]['total_crashes'].sum()
groups = [
    ('cause', 'Cause of crash — share of all crashes', PALETTE[0]),
    ('junction', 'Junction type — share of junction crashes', PALETTE[5]),
    ('vehicle', 'Vehicle type — share of all crashes', PALETTE[3]),
]
fig, axes = plt.subplots(1, 3, figsize=(16, 5.4), gridspec_kw={'width_ratios': [1, 1, 1.15]})
fig.suptitle('Karnataka: what causes crashes and where they happen, 2024', fontsize=15, fontweight='bold', y=1.03)
for ax, (grp, title, color) in zip(axes, groups):
    t = f24[f24['feature_group'] == grp].groupby('feature_label')['accidents'].sum().sort_values()
    # cause and vehicle counts are shares of all crashes; junction counts are
    # shares of crashes with a recorded junction type (that table is not complete)
    base = t.sum() if grp == 'junction' else TOTAL_CRASHES_2024
    share = t / base * 100
    y = np.arange(len(t))
    ax.barh(y, t.values, color=color, height=0.68)
    ax.set_yticks(y)
    ax.set_yticklabels(t.index, fontsize=9.5)
    ax.set_xscale('log')
    ax.set_xlim(10, t.max() * 4)
    for yi, (v, s) in enumerate(zip(t.values, share.values)):
        ax.text(v * 1.12, yi, f'{int(v):,} ({s:.1f}%)', va='center', fontsize=9)
    ax.set_title(title, fontsize=12)
    ax.set_xlabel('Accidents (log scale)')
    ax.grid(axis='y', visible=False)

add_note(fig, 'Cause and vehicle counts are shares of all 43,062 crashes, 2024. Junction counts are shares of the 9,527 crashes with a recorded junction type. '
              '"Vehicle type" counts each type named in a crash, so the sum is more than the number of crashes. Bars use a log scale. Source: KSP 2024 report annexures.')
fig.tight_layout()
save(fig, '04_cause_junction_vehicle_2024.png', pdf)

pdf.close()
print('Wrote', len(charts), 'charts:')
for ch in charts:
    print(' -', os.path.join(OUT, ch))
print(' - files/accident_charts.pdf')
