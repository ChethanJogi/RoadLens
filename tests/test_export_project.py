from zipfile import ZipFile

import pytest

from scripts.export_project import export


def test_clean_export_is_repeatable_and_excludes_local_state(tmp_path):
    root = tmp_path / 'project'
    public = ['.env.example', 'README.md', 'requirements.lock.txt', 'backend/main.py', 'files/roadlens-site/index.html',
              'data/raw/source.csv', 'ml/artifacts/registry.json']
    private = ['.env', '.env.production', '.venv/site.py', 'backend/__pycache__/old.py', 'backend/local.tmp.py',
               'backend/private_key.py', 'data/roadlens.db', 'data/roadlens.db-wal', 'data/uploads/secret.csv',
               'ml/artifacts/credentials.json', 'docs/temp/notes.md', 'raw/btp_station_2020_2022.csv',
               'files/roadlens-site/node_modules/vendor.js', 'roadlens-maintenance-qa/private.py',
               'scripts/localenv/pyvenv.cfg', 'scripts/localenv/lib/installed.py']
    for name in public + private:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name, encoding='utf-8')
    output = tmp_path / 'export.zip'
    assert export(root, output) == len(public)
    with ZipFile(output) as archive:
        assert sorted(archive.namelist()) == sorted(public)
        assert archive.testzip() is None
    second = tmp_path / 'second.zip'
    export(root, second)
    assert output.read_bytes() == second.read_bytes()
    with pytest.raises(FileExistsError):
        export(root, output)
