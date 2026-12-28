"""One-command rebuild of RoadLens data, model and site data.

    python3 scripts/run_pipeline.py

Steps:
  1. data_pipeline: validate tables, build processed features, write metadata and quality report.
  2. ml.train: evaluate models, save artifacts, registry, evaluation report.
  3. raw/build_site_data.py: write files/roadlens-site/data.js, geo.js, downloads.
Run from any folder; paths are resolved from the repository root.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def step(cmd):
    print('\n== ' + ' '.join(cmd))
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit(r.returncode)


def main():
    step([sys.executable, '-m', 'data_pipeline'])
    step([sys.executable, '-m', 'ml.train'])
    step([sys.executable, 'raw/build_site_data.py'])
    print('\nPipeline finished.')


if __name__ == '__main__':
    main()
