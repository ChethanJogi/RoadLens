"""Read-only Open-Meteo adapter; no weather enters accident models."""
import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
from threading import Lock
from urllib.parse import urlencode
from urllib.request import urlopen
from fastapi import HTTPException
from backend.config import settings

_lock = Lock()
_cache = {}

@lru_cache(maxsize=1)
def locations():
    text = Path(settings.static_dir, 'geo.js').read_text(encoding='utf-8')
    geo = json.loads(text[text.index('{'):].rstrip().rstrip(';'))
    result = {}
    for feature in geo['features']:
        def points(value):
            if isinstance(value[0], (int, float)):
                yield value
            else:
                for child in value:
                    yield from points(child)
        coords = list(points(feature['geometry']['coordinates']))
        # Bounding-box midpoint is a reproducible representative point, not an observation station.
        lon = (min(p[0] for p in coords) + max(p[0] for p in coords)) / 2
        lat = (min(p[1] for p in coords) + max(p[1] for p in coords)) / 2
        result[feature['properties']['name']] = {'latitude': round(lat, 4), 'longitude': round(lon, 4)}
    return result

def weather(district):
    if district not in locations():
        raise HTTPException(404, 'Unknown mapped district')
    if os.environ.get('ROADLENS_WEATHER_ENABLED', '0' if settings.production else '1') != '1':
        raise HTTPException(503, 'Weather integration is disabled. Enable only for permitted noncommercial use.')
    with _lock:
        now = time.monotonic()
        old = _cache.get(district)
        if old and old[1] and now - old[0] < 900:
            return {**old[1], 'cached': True}
        # Serialize outbound calls and cache failures to avoid retry storms.
        if old and now - old[0] < 60:
            raise HTTPException(503, 'Weather provider unavailable; retry after one minute')
        params = {**locations()[district], 'timezone': 'Asia/Kolkata', 'forecast_days': 7,
                  'past_days': 7, 'current': 'temperature_2m,relative_humidity_2m,rain,wind_speed_10m',
                  'hourly': 'visibility', 'daily': 'temperature_2m_max,temperature_2m_min,rain_sum'}
        try:
            with urlopen('https://api.open-meteo.com/v1/forecast?' + urlencode(params), timeout=12) as response:
                data = json.loads(response.read(2_000_000))
            if not isinstance(data.get('current'), dict) or not isinstance(data.get('daily'), dict):
                raise ValueError('Incomplete provider response')
            payload = {'district': district, 'location': locations()[district], 'source': 'Open-Meteo',
                       'source_url': 'https://open-meteo.com/', 'license': 'CC BY 4.0',
                       'retrieved_at': datetime.now(timezone.utc).isoformat(), 'cached': False,
                       'location_note': 'Approximate district bounding-box midpoint; model grid data, not a station observation or district average.',
                       'traffic': {'available': False, 'reason': 'No verified credential-free congestion source integrated.'},
                       'data': data}
            _cache[district] = (now, payload)
            return payload
        except (OSError, ValueError, KeyError):
            if old and old[1]:
                return {**old[1], 'cached': True, 'stale': True, 'warning': 'Provider unavailable; showing previously retrieved weather.'}
            _cache[district] = (now, None)
            raise HTTPException(503, 'Weather provider unavailable; retry after one minute')


def cached_snapshot(district):
    """Assistant-only cache read: never contacts the provider."""
    with _lock:
        item = _cache.get(district)
        if not item or not item[1]: return None
        return {**item[1], 'cached': True, 'stale': time.monotonic() - item[0] >= 900}
