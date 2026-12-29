"""Reacquire reviewed Phase 5 official inputs using pinned hashes.

python -m data_pipeline.acquire_external --source stats19
Blocked OpenCity resources remain candidates, not automatically integrated data.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/metadata/phase5/acquisition.json'
ALLOWED_HOSTS = {'data.dft.gov.uk', 'assets.publishing.service.gov.uk', 'data.opencity.in', 'newdata.opencity.in'}


def acquire(record):
    from urllib.parse import urlsplit
    relative = Path(record['file'])
    path = (ROOT / relative).resolve()
    if not path.is_relative_to((ROOT / 'data/external').resolve()) or urlsplit(record['url']).hostname not in ALLOWED_HOSTS:
        raise ValueError('Unapproved source or destination')
    expected = record.get('sha256')
    if path.exists():
        if expected and hashlib.sha256(path.read_bytes()).hexdigest() == expected:
            return 'already verified'
        raise ValueError('Existing input differs; preserve it for review rather than overwrite')
    with urlopen(Request(record['url'], headers={'User-Agent': 'RoadLens academic research'}), timeout=45) as response:
        if urlsplit(response.url).hostname not in ALLOWED_HOSTS:
            raise ValueError('Unapproved download redirect')
        content = response.read(60_000_001)
    if len(content) > 60_000_000 or b'<html' in content[:1024].lower() or b'<!doctype' in content[:1024].lower():
        raise ValueError('Size limit or HTML challenge; not validated data')
    if expected and hashlib.sha256(content).hexdigest() != expected:
        raise ValueError('Publisher file changed; hash mismatch requires a new review')
    if not expected:
        raise ValueError('Candidate has no approved checksum; review separately before acquisition')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(content)
    return 'downloaded and verified'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', choices=['stats19', 'bengaluru'], default='stats19')
    args = parser.parse_args()
    for record in json.loads(MANIFEST.read_text(encoding='utf-8')):
        if '/' + args.source + '/' not in record['file']:
            continue
        try:
            print(record['file'] + ': ' + acquire(record))
        except (OSError, ValueError) as error:
            print(record['file'] + ': unavailable - ' + str(error))
            raise SystemExit(1)

if __name__ == '__main__':
    main()
