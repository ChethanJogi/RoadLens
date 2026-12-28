"""RoadLens data pipeline package.

Run everything:  python3 -m data_pipeline
Modules:
    schema.py     table schemas and expected ranges
    validate.py   schema, duplicate, missing, numeric and temporal checks
    features.py   leakage-safe derived features (lags, year-over-year change)
    metadata.py   source registry, dataset versions and file hashes
    quality.py    writes docs/DATA_QUALITY_REPORT.md and data/metadata/quality_report.json
"""
