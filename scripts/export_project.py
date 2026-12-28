"""Build a clean RoadLens source ZIP without packaging local runtime state."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent.parent
ROOT_FILES = (
    '.github/workflows/ci.yml', '.dockerignore', '.env.example', '.gitattributes', '.gitignore', 'AGENTS.md', 'CHANGELOG.md', 'Dockerfile',
    'LICENSE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'docker-compose.yml', 'pytest.ini', 'requirements.txt', 'requirements.lock.txt', 'requirements-research.lock.txt',
)
SOURCE_TREES = {
    'backend': {'.py'}, 'data_pipeline': {'.py'}, 'scripts': {'.py', '.ps1'},
    'tests': {'.py', '.mjs', '.csv', '.json'}, 'docs': {'.md', '.png'}, 'ml': {'.py', '.json', '.md', '.joblib', '.png'},
    'raw': {'.py', '.csv', '.json', '.geojson'}, 'data/metadata': {'.json'},
    'data/raw': {'.csv'}, 'data/processed': {'.csv'}, 'files': {'.csv', '.pdf', '.png'},
    'files/roadlens-site': {'.html', '.css', '.js', '.csv', '.pdf', '.png', '.jpg', '.gif', '.svg'},
}
SKIP_DIRS = {'__pycache__', 'cache', 'caches', 'env', 'node_modules', 'scratch', 'temp', 'tmp', 'uploads', 'venv'}
SKIP_NAMES = {'raw/btp_station_2020_2022.csv', 'files/roadlens-site/assets/incident-city.jpg',
              'files/roadlens-site/assets/incident-coast.jpg', 'files/roadlens-site/assets/incident-highway.jpg'}  # Failed download, documented in the source metadata.


def linked(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def has_link(root: Path, name: str) -> bool:
    relative = Path(name)
    return any(linked(root / part) for part in (relative, *relative.parents))


def source_files(root: Path) -> list[Path]:
    selected = set()
    for name in ROOT_FILES:
        path = root / name
        if path.is_file() and not has_link(root, name):
            selected.add(path)
    for name, extensions in SOURCE_TREES.items():
        start = root / name
        if has_link(root, name):
            continue
        for folder, dirs, files in os.walk(start):
            base = Path(folder)
            # The top-level files pass covers the public datasets and project images.
            if name == 'files':
                dirs[:] = []
            else:
                dirs[:] = [d for d in dirs if not skip_name(d) and d.casefold() not in SKIP_DIRS
                           and not linked(base / d) and not (base / d / 'pyvenv.cfg').is_file()]
            for filename in files:
                path = base / filename
                if (path.suffix.lower() in extensions and not skip_name(filename) and not linked(path)
                        and path.relative_to(root).as_posix() not in SKIP_NAMES):
                    selected.add(path)
    return sorted(selected)


def skip_name(name: str) -> bool:
    lowered = name.casefold()
    return (lowered.startswith(('.', '~', 'tmp', 'temp'))
            or any(term in lowered for term in ('credential', 'secret', 'private_key', 'access_token', '.bak.', '.log.', '.tmp.', '.backup.')))


def export(root: Path, output: Path) -> int:
    entries = source_files(root)
    stream = output.open('xb')
    try:
        with stream, ZipFile(stream, mode='w') as archive:
            for path in entries:
                entry = ZipInfo(path.relative_to(root).as_posix())
                archive.writestr(entry, path.read_bytes(), compress_type=ZIP_DEFLATED)
    except BaseException:
        output.unlink()
        raise
    return len(entries)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'roadlens-project.zip', help='New ZIP path')
    args = parser.parse_args()
    try:
        count = export(ROOT, args.output)
    except OSError as exc:
        parser.exit(1, f'Export failed: {exc}\n')
    print(f'Exported {count} files to {args.output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
