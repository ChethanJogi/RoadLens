"""Data quality checks for the RoadLens CSV files (thin wrapper).

Run from the project root:  python3 raw/data_quality.py
Logic lives in data_pipeline/. Writes docs/DATA_QUALITY_REPORT.md,
data/metadata/quality_report.json, data/metadata/dataset_versions.json, data/metadata/sources.json.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data_pipeline.quality import run  # noqa: E402

if __name__ == '__main__':
    res = run(write=True)
    print(f"tables: {res['summary']['tables']}  errors: {res['summary']['errors']}  warnings: {res['summary']['warnings']}")
    for name, t in res['tables'].items():
        print(f"- {name}: {t.get('rows', 0)} rows, errors={len(t['errors'])}, warnings={len(t['warnings'])}")
    raise SystemExit(0 if res['summary']['ok'] else 1)
