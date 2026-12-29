"""Source registry, dataset versions and data freshness metadata."""
from __future__ import annotations

import json
import os
import shutil

from .validate import FILES_DIR, RAW_DIR, ROOT, relative_path, sha256, table_path

METADATA_DIR = os.path.join(ROOT, 'data', 'metadata')

SOURCES = {
    'dataset_version': 'roadlens-data-2026.12',
    'note': 'All figures are published yearly aggregates. No record was invented, imputed or combined across incompatible definitions.',
    'sources': [
        {
            'id': 'ksp-district-totals',
            'name': 'Karnataka district/unit road accident totals (crashes, deaths) 2020-2023; 2024 totals',
            'publisher': 'Karnataka State Police (KSP), Road Accidents in Karnataka reports',
            'accessed_via': 'OpenCity.in dataset "Road Accidents in Karnataka" and KSP annual reports (raw/ksp_2023.pdf, raw/ksp_2024.pdf)',
            'url': 'https://data.opencity.in/dataset/road-accidents-in-karnataka',
            'retrieved': '2026-12-26',
            'license': 'Other (Public Domain), as listed by the OpenCity dataset page; verified 2026-12-28. Credit Karnataka State Police and OpenCity.',
            'coverage': 'Karnataka districts and police units (38 rows per year; Vijayanagara from 2022)',
            'period': '2020-2024',
            'definitions': 'total_crashes = fatal_crashes + non_fatal_crashes; killed = people killed; injured = people injured. 2020-2022 rows have only total_crashes and killed.',
            'files': ['karnataka_bengaluru_accidents_long.csv', 'karnataka_bengaluru_accidents_with_features.csv'],
        },
        {
            'id': 'btp-station-totals',
            'name': 'Bengaluru Traffic Police station-wise road accident totals 2018-2022',
            'publisher': 'Bengaluru Traffic Police (BTP)',
            'accessed_via': 'OpenCity.in',
            'url': 'https://data.opencity.in/dataset/bengaluru-road-crashes-data',
            'retrieved': '2026-12-26',
            'license': 'Other (Public Domain), as listed by OpenCity Bengaluru Road Crashes Data; verified 2026-12-28. Credit Bengaluru Traffic Police and OpenCity.',
            'coverage': '44 Bengaluru traffic police station areas, 5 zones',
            'period': '2018-2022',
            'definitions': 'Station-area aggregates. Not exact crash coordinates and not official road-segment blackspots.',
            'files': ['btp_station_2018_2020.csv', 'btp_station_2021_2022.csv'],
        },
        {
            'id': 'ksp-feature-tables',
            'name': 'Cause, junction type and vehicle type tables by district, 2023 and 2024',
            'publisher': 'Karnataka State Police (KSP) report annexures',
            'accessed_via': 'OpenCity.in and KSP reports',
            'url': 'https://data.opencity.in/dataset/road-accidents-in-karnataka',
            'retrieved': '2026-12-26',
            'license': 'Other (Public Domain), as listed by OpenCity Road Accidents in Karnataka; verified 2026-12-28. Credit Karnataka State Police and OpenCity.',
            'coverage': 'District/unit level, 19 categories per year',
            'period': '2023-2024 (only these two years are available)',
            'definitions': 'Cause and vehicle counts use all crashes as base; vehicle types can overlap. Junction counts cover only crashes with a recorded junction type. Same-year features are not model inputs.',
            'files': ['karnataka_accident_features_long.csv'],
        },
        {
            'id': 'district-source-extract',
            'name': 'Original merged district source extract 2020-2023',
            'publisher': 'KSP via OpenCity (compiled extract)',
            'accessed_via': 'Project source extract',
            'url': 'https://data.opencity.in/dataset/road-accidents-in-karnataka',
            'retrieved': '2026-12-26',
            'license': 'Same as KSP source above.',
            'coverage': 'District rows with 2020-2023 crashes and deaths',
            'period': '2020-2023',
            'definitions': 'Raw wide extract kept for reproducibility of files/karnataka_district_2020_2023.csv.',
            'files': ['karnataka_district_2020_2023.csv'],
        },
        {
            'id': 'boundaries',
            'name': 'Karnataka district boundaries (2011 Census set, 30 districts)',
            'publisher': 'datta07/INDIAN-SHAPEFILES',
            'accessed_via': 'GitHub',
            'url': 'https://github.com/datta07/INDIAN-SHAPEFILES',
            'retrieved': '2026-12-26',
            'license': 'MIT; upstream INDIAN-SHAPEFILES/LICENSE verified 2026-12-28. See THIRD_PARTY_NOTICES.md.',
            'coverage': '30 district polygons. Vijayanagara is inside Ballari.',
            'period': '2011 boundaries',
            'definitions': 'District polygons for display only. City units share the parent district polygon.',
            'files': ['raw/geo/ka_districts.geojson -> files/roadlens-site/geo.js'],
        },
        {
            'id': 'points',
            'name': 'Approximate station and district locality points',
            'publisher': 'OpenStreetMap contributors (geocoded place centres)',
            'accessed_via': 'Project geocoding script raw/geo/geocode_stations.py',
            'url': 'https://www.openstreetmap.org/copyright',
            'retrieved': '2026-12-26',
            'license': 'OpenStreetMap data is (c) OpenStreetMap contributors, ODbL.',
            'coverage': '44 station points and district area centres',
            'period': 'n/a',
            'definitions': 'Approximate locality centres, not exact station, junction or crash coordinates.',
            'files': ['raw/geo/station_coords.json', 'raw/geo/ka_districts.geojson'],
        },
    ],
    'not_available': [
        'District population counts: needed for per-capita rates; not in the available files. No rate is shown.',
        'Vehicle registration counts by district: not available.',
        'Official road-segment blackspot lists: not available; the site does not claim to show blackspots.',
        'Live traffic and road conditions are unavailable. Optional modelled weather is available separately; no weather enters accident models.',
        'No Karnataka accident-level severity dataset is available. Great Britain STATS19 research is evaluated separately; severity predictions remain disabled.',
        'District totals for 2025 or later are not included or validated in this release. No 2025+ actuals are invented.',
    ],
    'raw_notes': [
        'raw/btp_station_2020_2022.csv is an HTML challenge page from a failed download, not data. It is ignored by the pipeline.',
    ],
}


def snapshot_raw() -> list[dict]:
    """Copy the 6 source CSVs into data/raw once (immutable snapshot) and record hashes."""
    os.makedirs(RAW_DIR, exist_ok=True)
    out = []
    names = ['karnataka_bengaluru_accidents_long.csv', 'karnataka_bengaluru_accidents_with_features.csv',
             'karnataka_accident_features_long.csv', 'karnataka_district_2020_2023.csv',
             'btp_station_2018_2020.csv', 'btp_station_2021_2022.csv']
    for n in names:
        src = os.path.join(FILES_DIR, n)
        dst = os.path.join(RAW_DIR, n)
        if os.path.exists(src):
            if (not os.path.exists(dst)) or sha256(dst) != sha256(src):
                shutil.copy2(src, dst)
            out.append({'file': relative_path(dst), 'rows_source': relative_path(src), 'sha256': sha256(dst)})
    return out


def write_metadata(validation: dict | None = None) -> dict:
    os.makedirs(METADATA_DIR, exist_ok=True)
    snap = snapshot_raw()
    versions = {
        'dataset_version': SOURCES['dataset_version'],
        'latest_data_year': 2024,
        'station_data_years': '2018-2022',
        'feature_years': '2023-2024',
        'forecast_target_year': 2025,
        'files': snap,
        'outputs': [
            {'file': n, 'sha256': sha256(table_path(n)), 'rows': int(sum(1 for _ in open(table_path(n), encoding='utf-8')) - 1)}
            for n in ['model_comparison_results.csv', 'model_predictions_2024.csv'] if os.path.exists(table_path(n))
        ],
    }
    with open(os.path.join(METADATA_DIR, 'sources.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(SOURCES, f, indent=2)
        f.write('\n')
    with open(os.path.join(METADATA_DIR, 'dataset_versions.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(versions, f, indent=2)
        f.write('\n')
    if validation is not None:
        with open(os.path.join(METADATA_DIR, 'quality_report.json'), 'w', encoding='utf-8', newline='\n') as f:
            json.dump(validation, f, indent=2)
            f.write('\n')
    return versions
