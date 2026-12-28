"""Run the RoadLens data pipeline: validate, features, metadata, quality report.

    python3 -m data_pipeline            # data checks + processed features + metadata
    python3 -m data_pipeline --all      # also run ml training and rebuild the site data

The site data build itself lives in raw/build_site_data.py (kept for compatibility).
"""
from __future__ import annotations

import subprocess
import sys

from .features import write_processed
from .quality import run


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    res = run(write=True)
    print(f"data quality: {res['summary']}")
    for name, t in res['tables'].items():
        for e in t['errors']:
            print(f"  ERROR {name}: {e}")
    if not res['summary']['ok']:
        return 1
    out = write_processed()
    print('processed features:', out)
    if '--all' in argv:
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for cmd in ([sys.executable, '-m', 'ml.train'], [sys.executable, 'raw/build_site_data.py']):
            print('running', ' '.join(cmd))
            r = subprocess.run(cmd, cwd=root)
            if r.returncode != 0:
                return r.returncode
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
