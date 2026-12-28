# RoadLens — Optional External Integrations (design only, not enabled)

Weather integration is now available; see [Weather and Traffic](WEATHER_TRAFFIC.md). The following original adapter plan predates that implementation. RoadLens does not show live traffic or road conditions. Weather remains separate from accident models. This page records the adapter design and the rules for adding them later.

## Rules

1. An integration is optional and off by default. Core features never depend on it.
2. No paid API without the owner's approval. No scraping that breaks a provider's terms.
3. Every adapter records: provider, licence, coverage, update frequency, retrieval time, and whether the value is live, cached, historical or unavailable.
4. Live variables are not presented as model inputs unless a trained and validated model includes them.
5. Unavailable data is shown as "unavailable", never estimated or invented.
6. Provider rate limits and attribution are respected.

## Adapter interface (proposed)

```python
class ExternalAdapter:
    id: str
    kind: str            # weather | traffic | road | population | vehicles | accidents
    licence: str
    coverage: str
    def status(self) -> dict: ...          # configured, available, fetched_at, mode (live/cached/historical/unavailable)
    def fetch(self, params: dict) -> dict: ...   # validated, cached, rate-limited
```

An adapter registry endpoint (future): `GET /api/integrations` returns each adapter's status without secrets. Fetched values would be cached in SQLite with a timestamp and source string.

## Candidate sources (to verify licence and access before use)

| Need | Candidate | Notes |
|---|---|---|
| Newer accident statistics | Karnataka State Police annual "Road Accidents in Karnataka" reports; OpenCity dataset | Preferred path to extend 2024 data. Only published PDFs/tables have been used so far. Check the latest release and terms. |
| Updated Bengaluru station data | Bengaluru Traffic Police | Current data end in 2022. |
| Population by district | Census of India / Karnataka official projections | Needed for per-lakh rates; must note census year and projection method. |
| Vehicle registrations | Ministry of Road Transport and Highways (VAHAN dashboard), Karnataka Transport Department | State/district aggregates where published. |
| Road network | OpenStreetMap (ODbL) | Attribution required. Road-class joins would allow road-segment analysis only with reliable crash locations, which the project does not have. |
| Weather | India Meteorological Department (historical), or optional provider API with key | Not in the trained model. Any use must be clearly marked as external context. |
| Traffic congestion | Provider traffic API (usually paid) | Not used, not in the model. Needs approval and a paid key. |

## What is deliberately not done

- No route-level safety score or navigation advice: the data has no road-segment crash records.
- No 3D map or deck.gl/MapLibre migration: current Leaflet rendering meets the needs.
- No live traffic layer presented as risk truth.
