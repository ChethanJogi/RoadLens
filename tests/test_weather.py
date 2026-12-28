"""Weather adapter tests use mocked provider data, never live fabricated observations."""
import json
from io import BytesIO
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from backend.services import weather as W

@pytest.fixture(autouse=True)
def reset_weather(monkeypatch):
    W._cache.clear()
    monkeypatch.setenv('ROADLENS_WEATHER_ENABLED', '1')
    yield
    W._cache.clear()

def test_locations_and_validation():
    assert 'Bangalore' in W.locations()
    assert all(11 < p['latitude'] < 19 and 74 < p['longitude'] < 79 for p in W.locations().values())
    with pytest.raises(HTTPException) as error:
        W.weather('untrusted host')
    assert error.value.status_code == 404

@pytest.mark.parametrize('uptime', [100, 10000])
def test_cache_and_outage(monkeypatch, uptime):
    monkeypatch.setattr(W, 'time', SimpleNamespace(monotonic=lambda: uptime))
    calls = []
    def fetch(url, timeout):
        calls.append(url)
        return BytesIO(json.dumps({'current': {'temperature_2m': None}, 'daily': {}}).encode())
    monkeypatch.setattr(W, 'urlopen', fetch)
    first = W.weather('Bangalore')
    assert not first['cached']
    assert W.weather('Bangalore')['cached']
    assert len(calls) == 1
    W._cache['Bangalore'] = (uptime - 901, first)
    def fail(*args, **kwargs):
        raise OSError('offline')
    monkeypatch.setattr(W, 'urlopen', fail)
    assert W.weather('Bangalore')['stale']
    W._cache.clear()
    with pytest.raises(HTTPException) as error:
        W.weather('Bangalore')
    assert error.value.status_code == 503
    with pytest.raises(HTTPException):
        W.weather('Bangalore')

def test_disabled(monkeypatch):
    monkeypatch.setenv('ROADLENS_WEATHER_ENABLED', '0')
    with pytest.raises(HTTPException) as error:
        W.weather('Bangalore')
    assert error.value.status_code == 503
