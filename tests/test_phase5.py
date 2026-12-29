"""Phase 5 integrity tests; the small STATS19 fixture is actual OGL source data."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.severity.data import context_frame, load_year, FEATURES, FORBIDDEN, ROOT
from data_pipeline.intelligence import population_rate
from ml.research.forecast import transition

FIXTURE = ROOT / 'tests/fixtures/stats19-2023-context.csv'


def test_severity_features_ignore_outcomes_and_identifiers():
    rows = pd.read_csv(FIXTURE)
    before = context_frame(rows)
    changed = rows.assign(collision_severity=1, collision_index='do-not-use', number_of_casualties=999,
                          enhanced_severity_collision=1, collision_adjusted_severity_serious=1)
    pd.testing.assert_frame_equal(before, context_frame(changed))
    assert list(before.columns) == FEATURES
    assert not set(FORBIDDEN) & set(before.columns)


def test_external_validation_rejects_wrong_year_and_duplicate_ids(tmp_path):
    rows = pd.read_csv(FIXTURE)
    path = tmp_path / 'collisions-2023.csv'
    rows.to_csv(path, index=False)
    frame, _, _, report = load_year(2023, tmp_path)
    assert report['rows'] == 12
    rows.loc[1, 'collision_index'] = rows.loc[0, 'collision_index']
    rows.to_csv(path, index=False)
    with pytest.raises(ValueError, match='duplicate'):
        load_year(2023, tmp_path)
    frame.loc[0, 'collision_year'] = 2024
    frame.to_csv(path, index=False)
    with pytest.raises(ValueError, match='year'):
        load_year(2023, tmp_path)


def test_default_training_source_requires_reviewed_checksum(tmp_path, monkeypatch):
    import hashlib
    from ml.severity import data as module
    source = tmp_path / 'data/external/stats19/collisions-2023.csv'
    source.parent.mkdir(parents=True)
    source.write_bytes(FIXTURE.read_bytes())
    manifest = tmp_path / 'data/metadata/phase5/acquisition.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps([{'file': 'data/external/stats19/collisions-2023.csv', 'status': 'acquired',
                                     'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}]))
    monkeypatch.setattr(module, 'ROOT', tmp_path)
    assert module.load_year(2023)[3]['rows'] == 12
    source.write_bytes(source.read_bytes() + b'\n')
    with pytest.raises(ValueError, match='checksum'):
        module.load_year(2023)


def test_count_feature_engineering_cannot_see_target_year():
    frame = pd.read_csv(ROOT / 'files/karnataka_bengaluru_accidents_long.csv')
    frame = frame.loc[frame.scope == 'Karnataka district/unit'].copy()
    features, _, _ = transition(frame, 2024)
    frame.loc[frame.year >= 2024, ['total_crashes', 'killed']] = 999999
    after, _, _ = transition(frame, 2024)
    pd.testing.assert_frame_equal(features, after)


@pytest.mark.parametrize('changes', [{'population_year': 2011}, {'population_geography': 'census district'}, {'nonoverlapping': False}])
def test_population_denominators_require_compatible_units(changes):
    args = dict(count_year=2024, population_year=2024, count_geography='verified unit', population_geography='verified unit', nonoverlapping=True)
    args.update(changes)
    with pytest.raises(ValueError, match='same year'):
        population_rate(10, 100000, **args)


def test_evaluation_and_offline_snapshot_are_synchronized():
    from backend.services.research import summary
    evidence = summary()
    snapshot = (ROOT / 'files/roadlens-site/research-data.js').read_text(encoding='utf-8')
    assert json.loads(snapshot[snapshot.index('{'):].rstrip().rstrip(';')) == evidence
    assert evidence['severity']['prediction_enabled'] is False
    for item in evidence['severity']['test'].values():
        assert sum(map(sum, item['confusion_matrix'])) == evidence['severity']['split']['test']['rows']


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('ROADLENS_DB_PATH', str(tmp_path / 'phase5.db'))
    monkeypatch.setenv('ROADLENS_DEMO_MODE', '0')
    monkeypatch.setenv('ROADLENS_ENV', 'development')
    from backend.main import create_app
    from backend.security import limiter
    limiter.reset()
    with TestClient(create_app()) as app:
        yield app
    limiter.reset()


def test_research_api_never_enables_unvalidated_predictions(client):
    response = client.get('/api/research')
    assert response.status_code == 200
    data = response.json()
    assert data['severity']['geography'] == 'Great Britain only'
    assert data['forecast']['active_model_unchanged'] == 'naive-last-year'
    assert client.get('/api/severity/status').json()['prediction_enabled'] is False
    prediction = client.post('/api/severity/predict', json={'country': 'GB'})
    assert prediction.status_code == 503
    assert 'disabled' in prediction.json()['error']
    answer = client.post('/api/assistant/query', json={'question': 'What is the severity model macro-F1?'}).json()
    assert answer['intent'] == 'severity_research' and 'disabled' in answer['answer'] and '0.3308' in answer['answer']


def test_severity_report_has_correct_geography_and_pdf(client):
    body = {'kind': 'severity', 'format': 'json'}
    report = client.post('/api/reports/generate', json=body)
    assert report.status_code == 200
    data = report.json()
    assert 'Great Britain' in data['title'] and 'prediction disabled' in data['title']
    assert data['sources'].startswith('UK Department for Transport')
    assert data['research_version'].startswith('phase5-')
    pdf = client.post('/api/reports/generate', json={**body, 'format': 'pdf'})
    assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')
