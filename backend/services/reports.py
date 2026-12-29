"""Report generation for the API: structured JSON, printable HTML and downloadable PDF."""
from __future__ import annotations

import html
import io
from datetime import datetime, timezone

from . import data as D

DISCLAIMER = ('RoadLens is a student research project. It gives no guarantee of accident prevention or safe navigation. '
              'Numbers are yearly aggregates, not single-crash records.')


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def _table(headers, rows) -> dict:
    return {'headers': headers, 'rows': [[('' if c is None else str(c)) for c in r] for r in rows]}


def build(kind: str, unit: str | None = None) -> dict:
    if kind == 'severity':
        from .research import summary
        evidence = summary()
        severity = evidence['severity']
        selected = severity['test'][severity['selected_model']]
        return {**D.release(), 'research_version': evidence['research_version'],
                'title': 'Great Britain severity research - prediction disabled', 'kind': kind, 'generated_at': _now(),
                'period': '2023 training / 2024 validation / 2025 untouched test', 'sources': severity['source'],
                'sections': [
                    {'heading': 'Model comparison', 'table': _table(['Model', 'Validation macro-F1', 'Test macro-F1'],
                        [[name, f"{severity['validation'][name]['macro_f1']:.4f}", f"{row['macro_f1']:.4f}"] for name, row in severity['test'].items()])},
                    {'heading': 'Selected model per-class performance', 'table': _table(['Class', 'Precision', 'Recall', 'F1', 'Support'],
                        [[name, f"{row['precision']:.4f}", f"{row['recall']:.4f}", f"{row['f1-score']:.4f}", int(row['support'])] for name, row in selected['per_class'].items()])},
                    {'heading': 'Confusion matrix: observed rows / predicted columns', 'table': _table(['Observed / predicted', *severity['class_order']],
                        [[label, *row] for label, row in zip(severity['class_order'], selected['confusion_matrix'])])}],
                'methodology': severity['selection_rule'] + ' ' + severity['class_weighting'],
                'limitations': ' '.join(severity['limitations']) + ' ' + severity['deployment_review'],
                'disclaimer': 'Separate Great Britain accident-level research, not Karnataka count forecasting. No operational severity predictions are enabled.'}
    unit = unit or 'Bengaluru City'
    dep = D.deployed()
    reg = D.registry()
    k = D.kpis()
    rows = D.district_rows()
    title_map = {
        'karnataka': 'Karnataka accident summary, 2024',
        'bengaluru': 'Bengaluru accident summary',
        'compare': 'District comparison, 2024',
        'trend': 'Historical trend, 2020–2024',
        'model': 'Model evaluation report',
        'explain': f'Prediction explanation report: {unit}',
        'quality': 'Dataset quality report',
    }
    sections = []
    period = '2020–2024 recorded; 2025 forecast (untested)'
    sources = 'Karnataka State Police and Bengaluru Traffic Police via OpenCity; ml/artifacts'
    if kind == 'karnataka':
        sections.append({'heading': 'Key figures, 2024', 'table': _table(['Measure', '2024', 'Change vs 2023'], [
            ['Total crashes', f"{k['crashes']['value']:,}", f"{k['crashes']['change']:+.1f}%"],
            ['Fatal crashes', f"{k['fatal']['value']:,}", f"{k['fatal']['change']:+.1f}%"],
            ['People killed', f"{k['killed']['value']:,}", f"{k['killed']['change']:+.1f}%"],
            ['People injured', f"{k['injured']['value']:,}", f"{k['injured']['change']:+.1f}%"],
            ['Non-fatal crashes', f"{k['nonfatal']['value']:,}", f"{k['nonfatal']['change']:+.1f}%"],
        ])})
        top = sorted(rows, key=lambda r: -r['crashes2024'])[:8]
        sections.append({'heading': 'Top 8 units by recorded crashes, 2024', 'table': _table(
            ['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest', 'Forecast 2025 (preferred)', 'Lasso 2025'],
            [[i + 1, r['unit'], f"{r['crashes2024']:,}", f"{r['fatal2024']:,}", f"{r['killed2024']:,}",
              f"{r['risk']:.2f} ({r['band']})", f"{r['backtest2024']:,}", f"{r['forecast2025']:,}", f"{r['forecast2025Lasso']:,}"] for i, r in enumerate(top)])})
        sp = D.feature_summary(2024)
        for g, name in [('cause', 'Top causes, 2024'), ('junction', 'Junction types, 2024'), ('vehicle', 'Vehicle types, 2024')]:
            sections.append({'heading': name, 'table': _table(['Category', 'Crashes', 'Share'], [
                [x['label'], f"{x['accidents']:,}", f"{x['share']}% of {sp[g]['base']}"] for x in sp[g]['rows'][:5]])})
        period = '2024 recorded (2020–2024 for trend)'
    elif kind == 'bengaluru':
        blr = [r for r in rows if r['unit'] in ('Bengaluru City', 'Bengaluru Dist')]
        sections.append({'heading': 'Bengaluru units', 'table': _table(
            ['Unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest', 'Forecast 2025 (preferred)', 'Lasso 2025'],
            [[r['unit'], f"{r['crashes2024']:,}", f"{r['fatal2024']:,}", f"{r['killed2024']:,}", f"{r['risk']:.2f} ({r['band']})",
              f"{r['backtest2024']:,}", f"{r['forecast2025']:,}", f"{r['forecast2025Lasso']:,}"] for r in blr])})
        st = D.station_rows()[:10]
        sections.append({'heading': 'Top 10 stations by total crashes, 2018–2022 (not official blackspots)', 'table': _table(
            ['#', 'Station', 'Crashes 2018–2022', 'Fatal', 'People killed', 'Crashes 2022'],
            [[i + 1, s['station'], f"{s['total2018to2022']:,}", f"{s['fatal2018to2022']:,}", f"{s['killed2018to2022']:,}", s['crashes2022']] for i, s in enumerate(st)])})
        period = 'District totals 2020–2024; station totals 2018–2022'
    elif kind == 'compare':
        by = sorted(rows, key=lambda r: -r['crashes2024'])
        sel = by[:10] + list(reversed(by[-10:]))
        sections.append({'heading': 'Top 10 and bottom 10 units by recorded crashes, 2024', 'table': _table(
            ['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest'],
            [[i + 1, r['unit'], f"{r['crashes2024']:,}", f"{r['fatal2024']:,}", f"{r['killed2024']:,}", f"{r['risk']:.2f} ({r['band']})", f"{r['backtest2024']:,}"] for i, r in enumerate(sel)])})
        period = '2024 recorded; 2024 backtest'
    elif kind == 'trend':
        tr = D.trend()
        sections.append({'heading': 'Yearly totals, 2020–2024', 'table': _table(
            ['Year', 'Crashes', 'Fatal crashes', 'People killed', 'Non-fatal crashes', 'People injured'],
            [[t['year'], f"{t['crashes']:,}", t['fatal'], f"{t['killed']:,}", t['nonfatal'], t['injured']] for t in tr])})
        period = '2020–2024'
    elif kind == 'model':
        depm = dep['metrics_lasso_loo']
        basem = dep['metrics_baseline_loo']
        sections.append({'heading': '2024 leave-one-out backtest (38 units)', 'table': _table(['Model', 'MAE', 'RMSE', 'R²', 'MdAPE %', 'WAPE %', 'Bias'], [
            ['Naive baseline (same as 2023)', basem['MAE'], basem['RMSE'], basem['R2'], basem['MdAPE'], basem['WAPE'], basem['Bias']],
            ['Lasso (best trained)', depm['MAE'], depm['RMSE'], depm['R2'], depm['MdAPE'], depm['WAPE'], depm['Bias']],
        ])})
        ch = D.metrics().get('chronological', {})
        sections.append({'heading': 'Chronological rolling-origin test (inputs: total crashes, people killed)', 'table': _table(
            ['#', 'Model', '2022 MAE', '2023 MAE', '2024 MAE', '2024 RMSE', '2024 WAPE %', '2024 bias'],
            [[r.get('rank_test_2024', '—'), r['label'] + (' (preferred forecast)' if r.get('model') == 'naive-last-year' else ''),
              r.get('folds', {}).get('2022', {}).get('MAE'), r.get('folds', {}).get('2023', {}).get('MAE'),
              r.get('MAE', '—'), r.get('RMSE', '—'), r.get('WAPE', '—'), r.get('Bias', '—')] for r in ch.get('models', [])])})
        sections.append({'paragraph': f"Active forecast model: {reg.get('active_forecast')}. Explanation model: Lasso ({dep.get('version')}). "
                                     f"Preferred 2025 forecast total: {int(dep['forecast_2025_preferred_total']):,} crashes; Lasso research forecast: {int(dep['forecast_2025_lasso_total']):,} crashes. Both untested."})
        period = '2024 backtest; chronological test 2022–2024; forecast target 2025'
    elif kind == 'explain':
        d23 = D.districts_df(2023)
        if unit not in d23.index:
            raise ValueError('Unknown district/unit for explanation report.')
        r = d23.loc[unit]
        ex = dep['explain']
        inputs = {f: int(r[f]) for f in ex['features']}
        from ml.explain import decompose
        dec = decompose(ex, inputs)
        sections.append({'heading': f'Linear contributions, {unit} (2023 inputs)', 'table': _table(
            ['Input (2023 total)', 'Value', 'Coefficient', 'Contribution (crashes)'],
            [[f, f"{inputs[f]:,}", ex['coef'][j], dec['contributions'][j]] for j, f in enumerate(ex['features'])])})
        sections.append({'paragraph': f"Intercept {ex['intercept']}. Prediction {dec['prediction']:,.1f} crashes. This is the Lasso research model; the preferred 2025 forecast is the previous-year baseline (same as 2024)."})
        period = 'Input year 2023; target year 2024; model ' + str(dep.get('version'))
    else:  # quality
        from data_pipeline.quality import run as quality_run
        res = quality_run(write=False)
        sections.append({'paragraph': f"Tables checked: {res['summary']['tables']}; errors: {res['summary']['errors']}; warnings: {res['summary']['warnings']}. Missing values are reported, never zero-filled."})
        sections.append({'heading': 'Tables', 'table': _table(['Table', 'Rows', 'Errors', 'Warnings'], [
            [name, t.get('rows', 0), len(t['errors']), len(t['warnings'])] for name, t in res['tables'].items()])})
        period = 'All available data (2020–2024 district; 2018–2022 station; 2023–2024 features)'
    return {
        **D.release(),
        'title': title_map.get(kind, 'RoadLens report'),
        'kind': kind,
        'generated_at': _now(),
        'period': period,
        'sources': sources,
        'sections': sections,
        'methodology': 'Aggregates come from published KSP/BTP tables. The five-input Lasso explanation model uses previous-year totals. Its leave-one-unit-out backtest uses the 2023–2024 transition. Rolling-origin comparisons use only earlier transitions and two inputs available across the historical years. Details: ml/reports/MODEL_EVALUATION.md and docs/ARCHITECTURE.md.',
        'limitations': 'Yearly aggregates only; no population or vehicle counts; 2020–2022 rows lack the fatal/injured breakdown; the naive baseline beats every trained model and is the preferred forecast; R² is not accuracy; error bands are descriptive, not confidence intervals.',
        'disclaimer': DISCLAIMER,
    }


def render_html(report: dict) -> str:
    esc = html.escape
    parts = [f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{esc(report['title'])}</title>",
             "<style>body{font-family:system-ui,Arial,sans-serif;margin:32px;color:#1b1f24}h1{font-size:22px}h2{font-size:16px;margin-top:22px}table{border-collapse:collapse;width:100%;margin:8px 0;font-size:12px}th,td{border:1px solid #c9d1d9;padding:5px 7px;text-align:left}th{background:#f2f5f8}.meta{color:#555;font-size:12px}.small{font-size:11px;color:#555}</style></head><body>",
             f"<div class='meta'>RoadLens — Predict. Visualize. Prevent.</div><h1>{esc(report['title'])}</h1>",
             f"<div class='meta'><b>Generated:</b> {esc(report['generated_at'])} &middot; <b>Period:</b> {esc(report['period'])} &middot; <b>Source:</b> {esc(report['sources'])}</div>"]
    for s in report['sections']:
        if s.get('heading'):
            parts.append(f"<h2>{esc(s['heading'])}</h2>")
        if s.get('paragraph'):
            parts.append(f"<p>{esc(s['paragraph'])}</p>")
        if s.get('table'):
            t = s['table']
            parts.append('<table><thead><tr>' + ''.join(f'<th>{esc(h)}</th>' for h in t['headers']) + '</tr></thead><tbody>')
            for r in t['rows']:
                parts.append('<tr>' + ''.join(f'<td>{esc(c)}</td>' for c in r) + '</tr>')
            parts.append('</tbody></table>')
    parts.append(f"<h2>Methodology</h2><p>{esc(report['methodology'])}</p><h2>Limitations</h2><p>{esc(report['limitations'])}</p><p class='small'>{esc(report['disclaimer'])}</p></body></html>")
    return ''.join(parts)


def render_pdf(report: dict) -> bytes | None:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except Exception:
        return None
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                            title=report['title'], author='RoadLens')
    styles = getSampleStyleSheet()
    small = styles['BodyText'].clone('small'); small.fontSize = 8.5; small.leading = 11
    cell = small.clone('table_cell')
    cell.fontSize, cell.leading = 7.5, 9.5
    story = [Paragraph('RoadLens — Predict. Visualize. Prevent.', small), Spacer(1, 4),
             Paragraph(html.escape(report['title']), styles['Title']),
             Paragraph(html.escape(f"Generated: {report['generated_at']} · Period: {report['period']} · Source: {report['sources']}"), small), Spacer(1, 8)]
    for s in report['sections']:
        if s.get('heading'):
            story.append(Paragraph(html.escape(s['heading']), styles['Heading2']))
        if s.get('paragraph'):
            story.append(Paragraph(html.escape(s['paragraph']), small))
        if s.get('table'):
            t = s['table']
            data = [t['headers']] + t['rows']
            column_weights = [min(32, max(10, max(len(str(value)) for value in column))) for column in zip(*data)]
            widths = [doc.width * weight / sum(column_weights) for weight in column_weights]
            tbl = Table([[Paragraph(html.escape(str(c)), cell) for c in row] for row in data],
                        colWidths=widths, repeatRows=1)
            tbl.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e8edf2')),
                ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#9aa5b1')),
                ('FONTSIZE', (0, 0), (-1, -1), 7.5),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
            ]))
            story.append(tbl)
            story.append(Spacer(1, 6))
    story += [Paragraph('Methodology', styles['Heading2']), Paragraph(html.escape(report['methodology']), small),
              Paragraph('Limitations', styles['Heading2']), Paragraph(html.escape(report['limitations']), small),
              Spacer(1, 6), Paragraph(html.escape(report['disclaimer']), small)]
    doc.build(story)
    return buf.getvalue()
