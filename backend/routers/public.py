"""Public read-only API plus predict, explain, simulate, assistant and reports."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import HTMLResponse

from ..config import settings
from ..db import get_state, now_iso
from ..deps import client_ip
from ..schemas import AssistantReport, AssistantQuery, ExplainRequest, PredictRequest, ReportRequest, SimulateRequest
from ..security import limiter
from ..services import assistant as assistant_service
from ..services import data as D
from ..services import model_service, reports

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
router = APIRouter(prefix='/api')


def _limit(request: Request, bucket: str, limit: int = 60, window: int = 60) -> None:
    key = bucket + ':' + client_ip(request)
    if not limiter.allow(key, limit, window):
        raise HTTPException(status_code=429, detail='Too many requests. Try again later.',
                            headers={'Retry-After': str(max(1, limiter.retry_after(key, window)))})


@router.get('/health')
def health():
    reg = D.registry()
    return {
        'status': 'ok', 'service': 'RoadLens API', 'time': now_iso(),
        'data_version': D.DATA_VERSION,
        'latest_data_year': 2024, 'forecast_target_year': 2025,
        'mode': 'demo' if settings.demo_mode else 'standard',
        'environment': settings.env,
        'active_forecast_model': reg.get('active_forecast'),
        'explanation_model': reg.get('explanation_model'),
        'artifacts_present': os.path.exists(os.path.join(D.ARTIFACTS, 'registry.json')) and os.path.exists(os.path.join(D.ARTIFACTS, 'deployed.json')),
    }


@router.get('/ready')
def readiness():
    """Check application dependencies without creating a replacement database."""
    try:
        uri = Path(settings.db_path).resolve().as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=0.5)) as conn:
            conn.execute('SELECT 1 FROM users LIMIT 1').fetchone()
        if not D.registry().get('active_forecast') or not D.deployed():
            raise ValueError('Forecast artifacts unavailable')
    except (OSError, sqlite3.Error, ValueError):
        raise HTTPException(status_code=503, detail='Service temporarily unavailable') from None
    return {'status': 'ready'}


@router.get('/datasets')
def datasets():
    meta_dir = os.path.join(ROOT, 'data', 'metadata')
    out = {'datasets': [], 'versions': {}, 'not_available': []}
    for name, key in [('sources.json', 'sources'), ('dataset_versions.json', 'versions')]:
        p = os.path.join(meta_dir, name)
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                data = json.load(f)
            if key == 'sources':
                out['datasets'] = data.get('sources', [])
                out['not_available'] = data.get('not_available', [])
            else:
                out['versions'] = data
    return out


@router.get('/datasets/quality')
def datasets_quality():
    p = os.path.join(ROOT, 'data', 'metadata', 'quality_report.json')
    if not os.path.exists(p):
        raise HTTPException(status_code=503, detail='Quality report not built. Run python3 -m data_pipeline')
    with open(p, encoding='utf-8') as f:
        return json.load(f)


@router.get('/analytics/overview')
def overview():
    dep = D.deployed()
    reg = D.registry()
    preferred = reg.get('active_forecast')
    return {
        'data_version': D.DATA_VERSION,
        'model_version': dep['version'],
        'preferred_forecast': preferred,
        'latest_data_year': 2024, 'forecast_target_year': 2025,
        'kpis': D.kpis(), 'trend': D.trend(),
        'model': {
            'preferred_forecast': preferred,
            'explanation_model': {'id': 'lasso-2023-2024', 'version': dep.get('version')},
            'forecast_2025_preferred_total': dep.get('forecast_2025_preferred_total'),
            'forecast_2025_lasso_total': dep.get('forecast_2025_lasso_total'),
            'metrics_loo_lasso': dep.get('metrics_lasso_loo'),
            'metrics_loo_baseline': dep.get('metrics_baseline_loo'),
        },
        'sources': {
            'district': 'Karnataka State Police reports via OpenCity, 2020-2024',
            'station': 'Bengaluru Traffic Police station tables via OpenCity, 2018-2022',
        },
    }


@router.get('/datasets/explorer/{key}')
def explorer(key: str):
    try:
        table = D.explorer_table(key)
    except KeyError:
        raise HTTPException(status_code=404, detail='Explorer dataset unavailable.') from None
    return {**D.release(), **table}


@router.get('/analytics/trends')
def trends(scope: str = 'karnataka'):
    if scope == 'karnataka':
        return {'scope': scope, 'period': '2020-2024', 'series': D.trend()}
    if scope == 'bengaluru':
        df = D.long_df()
        df = df[df['scope'] == 'Bengaluru station']
        out = []
        for y in sorted(df['year'].unique()):
            sub = df[df['year'] == y]
            out.append({'year': int(y), 'crashes': int(sub['total_crashes'].sum()),
                        'fatal': int(sub['fatal_crashes'].sum()) if sub['fatal_crashes'].notna().any() else None,
                        'killed': int(sub['killed'].sum()) if sub['killed'].notna().any() else None})
        return {'scope': scope, 'period': '2018-2022', 'series': out}
    raise HTTPException(status_code=400, detail='scope must be karnataka or bengaluru')


@router.get('/analytics/districts')
def districts(year: int = 2024):
    if year != 2024:
        df = D.districts_df(year)
        rows = []
        for unit, row in df.sort_index().iterrows():
            rows.append({'unit': unit, 'crashes': D.optional_count(row['total_crashes']),
                         'killed': D.optional_count(row['killed'])})
        return {'year': year, 'note': 'Missing historical counts are null. An empty list means this year is unavailable.',
                'rows': rows}
    return {'year': 2024, 'rows': D.district_rows(),
            'sources': 'KSP district/unit totals 2020-2024; model artifacts ml/artifacts'}


@router.get('/maps/districts')
def map_districts():
    return {'period': '2024 recorded; 2024 backtest; 2025 forecast (preferred)',
            'note': 'District/unit aggregates mapped to 2011 district polygons. City units share the parent district polygon.',
            'rows': D.polygon_rows()}


@router.get('/maps/stations')
def map_stations():
    return {'period': '2018-2022', 'note': 'Bengaluru police station areas. Points are approximate locality centres, not exact station or crash coordinates. Not official blackspots.',
            'rows': D.station_rows()}


@router.get('/models')
def models():
    reg = D.registry()
    models_out = []
    for mid, m in reg.get('models', {}).items():
        models_out.append({'id': mid, **{k: v for k, v in m.items() if k not in ('folds', 'artifact')}})
    return {'active_forecast': reg.get('active_forecast'), 'explanation_model': reg.get('explanation_model'),
            'updated': reg.get('updated'), 'forecast_history': reg.get('forecast_history', []), 'models': models_out}


@router.get('/models/metrics')
def models_metrics():
    return D.metrics()


@router.post('/predict')
def predict(req: PredictRequest, request: Request):
    _limit(request, 'predict', 120)
    out = model_service.predict(req.model_dump())
    if not out.get('ok'):
        raise HTTPException(status_code=422, detail={'message': 'Prediction not possible', 'errors': out.get('errors', [])})
    return out


@router.post('/explain')
def explain(req: ExplainRequest, request: Request):
    _limit(request, 'explain', 120)
    out = model_service.explain(req.model_dump())
    if not out.get('ok'):
        raise HTTPException(status_code=422, detail={'message': 'Explanation not possible', 'errors': out.get('errors', [])})
    return out


@router.post('/simulate')
def simulate(req: SimulateRequest, request: Request):
    _limit(request, 'simulate', 120)
    out = model_service.simulate(req.model_dump())
    if not out.get('ok'):
        raise HTTPException(status_code=422, detail={'message': 'Scenario validation failed', 'errors': out.get('errors', []), 'warnings': out.get('warnings', [])})
    return out


@router.post('/assistant/query')
def assistant_query(req: AssistantQuery, request: Request):
    _limit(request, 'assistant', 30)
    return assistant_service.answer(req.question, req.context_unit, req.context.model_dump() if req.context else None)


@router.post('/reports/generate')
def report_generate(req: ReportRequest, request: Request):
    _limit(request, 'reports', 30)
    try:
        rep = reports.build(req.kind, req.unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if req.format == 'json':
        return rep
    html_text = reports.render_html(rep)
    if req.format == 'html':
        return HTMLResponse(html_text)
    pdf = reports.render_pdf(rep)
    if pdf is None:
        raise HTTPException(status_code=501, detail='PDF engine (reportlab) is not installed. Use format=html and print to PDF.')
    return Response(content=pdf, media_type='application/pdf',
                    headers={'Content-Disposition': f'attachment; filename="roadlens-{req.kind}-report.pdf"'})


@router.get('/notice')
def notice():
    return {'text': get_state('notice', '')}


@router.get('/weather/locations')
def weather_locations():
    from ..services.weather import locations
    return {'locations': locations(), 'traffic_available': False}


@router.get('/weather')
def district_weather(request: Request, district: str):
    from ..services.weather import weather
    _limit(request, 'weather', 30)
    return weather(district)


@router.get('/research')
def research_summary():
    from ..services.research import summary
    return summary()


@router.get('/severity/status')
def severity_status():
    from ..services.research import summary
    report = summary()
    return {'research_version': report['research_version'], **report['severity']}


@router.post('/severity/predict')
def severity_predict(request: Request):
    _limit(request, 'severity', 20)
    raise HTTPException(503, 'Severity prediction is disabled: weak minority-class performance and no validated Karnataka model. See /api/severity/status for the research evaluation.')


@router.post('/assistant/report')
def assistant_report(req: AssistantReport, request: Request):
    _limit(request, 'assistant-reports', 20)
    result = assistant_service.answer(req.question, req.context_unit, req.context.model_dump() if req.context else None, use_provider=False)
    report = {**result['versions'], 'title':'RoadLens verified analytical report', 'kind':'assistant',
              'generated_at':now_iso(), 'period':result['period'], 'sources':result['source'],
              'methodology':'Allowlisted deterministic analytical tools; no provider output supplies report facts.',
              'limitations':result['uncertainty'], 'disclaimer':'Research support, not a guarantee of safety or a causal intervention estimate.',
              'sections':[{'heading':'Question','paragraph':req.question}, {'heading':'Verified analysis','paragraph':result['answer']}]}
    if result.get('chart'):
        chart=result['chart']
        report['sections'].append({'heading':chart['title'], 'table':{'headers':['Label',*[row['name'] for row in chart['series']]],
            'rows':[[str(label),*[str(row['values'][i]) if row['values'][i] is not None else 'Unavailable' for row in chart['series']]] for i,label in enumerate(chart['labels'])]}})
    report['sections'].append({'heading':'Versions and citations','paragraph':json.dumps(result['versions'],sort_keys=True)+'; '+ '; '.join(c['url'] for c in result['citations'])})
    if req.format=='json':return report
    if req.format=='html':return HTMLResponse(reports.render_html(report))
    pdf=reports.render_pdf(report)
    if pdf is None:raise HTTPException(501,'PDF engine unavailable')
    return Response(pdf,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="roadlens-analysis.pdf"'})
