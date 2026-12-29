"""Data pipeline reproducibility and validation tests."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

from data_pipeline.features import build_district_features
from data_pipeline.validate import relative_path, sha256, validate_all, validate_table
from data_pipeline.schema import TABLES

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_all_tables_validate_without_errors():
    res = validate_all()
    assert res['summary']['ok'] is True
    assert res['summary']['errors'] == 0
    long_t = res['tables']['karnataka_bengaluru_accidents_long.csv']
    assert long_t['rows'] == 410
    assert long_t['checks']['duplicate_keys'] == 0
    assert long_t['checks']['sum_consistency_violations'] == 0
    assert long_t['checks']['rows_without_full_breakdown'] == 112
    assert set(long_t['years']) == {2018, 2019, 2020, 2021, 2022, 2023, 2024}


def test_region_names_and_known_variant_reported():
    res = validate_all()
    cross = {c['check']: c for c in res['cross_checks']}
    assert any('region names match' in k for k in cross)
    names = [c for c in res['cross_checks'] for k in c['check'].split(':') if 'Kalaburagi city' in k]
    assert names, 'the zero-count name variant must be reported, not silently merged'


def test_feature_lags_use_only_past_years():
    df = build_district_features()
    b = df[df['region'] == 'Bagalkot'].sort_values('year').reset_index(drop=True)
    assert pd.isna(b.loc[0, 'prev_total_crashes'])
    for i in range(1, len(b)):
        if b.loc[i, 'prev_year'] == b.loc[i, 'year'] - 1:
            assert b.loc[i, 'prev_total_crashes'] == b.loc[i - 1, 'total_crashes']
    # 2020-2022 rows do not have fatal breakdown: features must stay NaN, not zero
    older = df[df['year'] == 2021]
    assert older['fatal_crashes'].isna().all()


def test_bad_rows_are_rejected(tmp_path):
    p = tmp_path / 'bad.csv'
    p.write_text('scope,region,year,total_crashes\nKarnataka district/unit,A,2023,-5\n', encoding='utf-8')
    res = validate_table(str(p), TABLES['karnataka_bengaluru_accidents_long.csv'])
    assert res['errors'], 'negative values and missing required columns must produce errors'


def test_csv_hash_is_independent_of_checkout_line_endings(tmp_path):
    lf = tmp_path / 'source.csv'
    crlf = tmp_path / 'copy.csv'
    lf.write_bytes(b'a,b\n1,2\n')
    crlf.write_bytes(b'a,b\r\n1,2\r\n')
    assert sha256(str(lf)) == sha256(str(crlf))


def test_relative_path_does_not_require_shared_windows_drive(tmp_path, monkeypatch):
    from data_pipeline import validate
    monkeypatch.setattr(validate, 'ROOT', r'D:\RoadLens')
    assert relative_path(str(tmp_path / 'bad.csv')) == 'external/bad.csv'


def test_metadata_files_exist_with_hashes():
    meta = os.path.join(ROOT, 'data', 'metadata')
    for name in ('sources.json', 'dataset_versions.json', 'quality_report.json'):
        assert os.path.exists(os.path.join(meta, name)), name
    versions = json.load(open(os.path.join(meta, 'dataset_versions.json'), encoding='utf-8'))
    assert versions['latest_data_year'] == 2024
    assert len(versions['files']) == 6
    assert all(len(f['sha256']) == 64 for f in versions['files'])
    sources = json.load(open(os.path.join(meta, 'sources.json'), encoding='utf-8'))
    assert len(sources['sources']) >= 4
    assert any('population' in x for x in sources['not_available'])


def test_pipeline_outputs_are_repeatable(tmp_path, monkeypatch):
    from data_pipeline import features, metadata, quality, validate

    output = tmp_path / 'metadata'
    raw = tmp_path / 'raw'
    report = tmp_path / 'quality.md'
    processed = tmp_path / 'features.csv'
    monkeypatch.setattr(metadata, 'METADATA_DIR', str(output))
    monkeypatch.setattr(metadata, 'RAW_DIR', str(raw))
    monkeypatch.setattr(metadata, 'ROOT', str(tmp_path))
    monkeypatch.setattr(quality, 'REPORT_MD', str(report))
    monkeypatch.setattr(features, 'OUT_CSV', str(processed))

    def rebuild():
        assert quality.run()['summary']['ok']
        features.write_processed()
        return {p.relative_to(tmp_path).as_posix(): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()}

    assert rebuild() == rebuild()
    assert 'generated_at' not in json.loads((output / 'quality_report.json').read_text(encoding='utf-8'))
    assert 'generated_at' not in json.loads((output / 'dataset_versions.json').read_text(encoding='utf-8'))
    assert b'\r\n' not in processed.read_bytes()
    assert Path(validate.table_path('karnataka_bengaluru_accidents_long.csv')).parent.name == 'files'
