import pytest

from data_pipeline.station_import import inspect_csv


HEADER = b'Zone,Sub-division,Station,2025-Non Fatal,2025-Fatal crashes,2025-Total crashes\n'


def test_station_import_reconciles_and_preserves_missing_person_counts():
    rows, summary = inspect_csv(HEADER + b'East,Example,Fixture Station,8,2,10\n,,Total,8,2,10\n', 2025)
    assert len(rows) == summary['stations'] == 1
    assert summary['totals']['total_crashes'] == 10 and summary['source_aggregate_present']
    assert summary['missing_person_counts'] == {'killed': 1, 'injured': 1}
    assert 'killed' not in rows[0]


@pytest.mark.parametrize('body', [
    b'East,Example,Fixture Station,8,2,11\n',
    b'East,Example,Fixture Station,8,2,10\nWest,Other,fixture station,8,2,10\n',
    b'East,Example,Fixture Station,8,2,10\n,,Total,8,3,11\n',
])
def test_station_import_rejects_conflicting_rows(body):
    with pytest.raises(ValueError):
        inspect_csv(HEADER + body, 2025)
