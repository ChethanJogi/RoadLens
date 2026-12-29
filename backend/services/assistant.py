"""Data-grounded RoadLens Assistant: deterministic answers from verified data, with an
optional LLM layer that may only rephrase the computed tool results."""
from __future__ import annotations

import re

from . import data as D
from . import llm


def _find_unit(question: str) -> str | None:
    q = question.lower()
    best, best_len = None, 0
    for u in D.units():
        if u.lower() in q and len(u) > best_len:
            best, best_len = u, len(u)
    return best


def _fmt(v) -> str:
    if v is None:
        return '—'
    return f'{int(round(v)):,}'


def deterministic(question: str, context_unit: str | None = None) -> dict:
    q = question.lower().strip()
    if re.search(r'\b(severity|catboost|xgboost|macro.f1)\b', q):
        from .research import summary
        evidence = summary()
        sev = evidence['severity']
        metrics = sev['test'][sev['selected_model']]
        return {'intent': 'severity_research',
                'answer': f"Separate Great Britain severity research: {sev['selected_model']} was selected using 2024 validation. "
                          f"On the untouched 2025 test, macro-F1 is {metrics['macro_f1']:.4f}, fatal precision is {metrics['per_class']['Fatal']['precision']:.2%}, "
                          f"and serious recall is {metrics['per_class']['Serious']['recall']:.2%}. Severity predictions are disabled. "
                          "This model is not validated for Karnataka, is not accident-count forecasting, and does not estimate the chance of an accident.",
                'source': sev['source'], 'period': 'GB 2023 train / 2024 validation / 2025 test',
                'tool_data': {'research_version': evidence['research_version'], 'severity': metrics}}
    units = D.units()
    if re.search(r'\bstations?\b', q) and re.search(r'\b(top|most|highest|rank)\b', q):
        fatal = bool(re.search(r'\bfatal\b', q))
        metric = 'fatal2018to2022' if fatal else 'total2018to2022'
        rows = sorted(D.station_rows(), key=lambda row: (-row[metric], row['station']))[:5]
        label = 'fatal crashes' if fatal else 'recorded crashes'
        text = f'Top 5 station areas by {label}, 2018–2022: ' + '; '.join(
            f"{row['station']} {_fmt(row[metric])}" for row in rows)
        return {'intent': 'top_stations', 'answer': text + '. Locations on the map are approximate locality centres.',
                'source': 'Bengaluru Traffic Police station totals via OpenCity', 'period': '2018–2022',
                'tool_data': {'top': rows}}
    year_match = re.search(r'\b(202[0-4])\b', q)
    unit = _find_unit(q)
    if not unit and year_match and context_unit in units and re.search(r'\b(what about|how many|this district|that district|crashes|accidents|fatalities|killed)\b', q):
        unit = context_unit
    if year_match and unit and not re.search(r'\b(compare|versus|vs|forecast|predict|model|2025)\b', q):
        year = int(year_match[1])
        row = D.districts_df(year).loc[unit]
        crashes, killed = (D.optional_count(row[field]) for field in ('total_crashes', 'killed'))
        text = (f'{unit}, {year}: {_fmt(crashes)} recorded crashes and {_fmt(killed)} people killed.'
                if crashes is not None and killed is not None else f'Recorded totals for {unit} in {year} are unavailable.')
        return {'intent': 'district_year', 'answer': text, 'source': 'Karnataka State Police totals via OpenCity',
                'period': str(year), 'tool_data': {'unit': unit, 'crashes': crashes, 'killed': killed}}
    if re.search(r'\b(compare|versus|vs\.?|difference)\b', q):
        found = []
        for u in sorted(units, key=lambda x: -len(x)):
            if u.lower() in q and not any(u.lower() in f.lower() for f in found):
                found.append(u)
        if len(found) >= 2:
            rows = {r['unit']: r for r in D.district_rows()}
            a, b = rows[found[0]], rows[found[1]]
            text = (f"2024 recorded crashes: {a['unit']} {_fmt(a['crashes2024'])}, {b['unit']} {_fmt(b['crashes2024'])}. "
                    f"Fatal crashes: {_fmt(a['fatal2024'])} vs {_fmt(b['fatal2024'])}. "
                    f"Preferred forecast 2025 (same as 2024): {_fmt(a['forecast2025'])} vs {_fmt(b['forecast2025'])}. "
                    f"Lasso research forecast 2025: {_fmt(a['forecast2025Lasso'])} vs {_fmt(b['forecast2025Lasso'])}. "
                    f"Risk score (percentile rank, not a probability): {a['risk']:.2f} ({a['band']}) vs {b['risk']:.2f} ({b['band']}). "
                    "These are counts, not rates: the data has no population figures.")
            return {'intent': 'compare', 'answer': text, 'source': 'Karnataka State Police district/unit totals via OpenCity, 2020–2024; model artifacts ml/artifacts',
                    'period': '2024 recorded; 2025 forecast (untested)',
                    'tool_data': {'units': [a, b]}}
    if re.search(r'\b(most accidents|most crashes|highest|top districts|top 5|top five|rank)\b', q):
        rows = sorted(D.district_rows(), key=lambda r: -r['crashes2024'])[:5]
        text = 'Top 5 units by recorded crashes in 2024: ' + '; '.join(
            f"{i}. {r['unit']} {_fmt(r['crashes2024'])} ({r['band']} risk)" for i, r in enumerate(rows, 1)) + '.'
        return {'intent': 'top_districts', 'answer': text, 'source': 'Karnataka State Police district/unit totals via OpenCity, 2020–2024',
                'period': '2024', 'tool_data': {'top': rows}}
    if re.search(r'\b(forecast|2025|next year|predict(ed)? total)\b', q) and not _find_unit(q):
        dep = D.deployed()
        k = D.kpis()
        text = (f"Preferred forecast for 2025 across 38 units: {_fmt(dep['forecast_2025_preferred_total'])} crashes. "
                f"That is the previous-year baseline (same as 2024, when {_fmt(k['crashes']['value'])} crashes were recorded), kept because no trained model beats it. "
                f"The Lasso research model forecast is {_fmt(dep['forecast_2025_lasso_total'])} crashes. "
                "Both are untested: this release has no comparable 2025 district totals. Latest data year: 2024.")
        return {'intent': 'forecast', 'answer': text, 'source': 'KSP totals 2020–2024; ml/artifacts/registry.json', 'period': '2024 recorded; 2025 forecast (untested)',
                'tool_data': {'forecast_2025_preferred': dep['forecast_2025_preferred_total'], 'forecast_2025_lasso': dep['forecast_2025_lasso_total']}}
    if re.search(r'\b(model|best|perform|metric|mae|rmse|r2|r²|baseline|accuracy)\b', q):
        dep = D.deployed()
        m = dep['metrics_lasso_loo']
        b = dep['metrics_baseline_loo']
        ch = D.metrics().get('chronological', {})
        base = next((r for r in ch.get('models', []) if r.get('model') == 'naive-last-year'), {})
        trained = [r for r in ch.get('models', []) if r.get('model') not in ('naive-last-year', 'historical-mean', 'unit-linear-trend') and r.get('MAE') is not None]
        best = min(trained, key=lambda r: r['MAE']) if trained else None
        text = (f"2024 leave-one-out backtest: baseline (same as 2023) MAE {b['MAE']}, RMSE {b['RMSE']}, median error {b['MdAPE']}%; "
                f"Lasso MAE {m['MAE']}, RMSE {m['RMSE']}, median error {m['MdAPE']}%, R² {m['R2']}. "
                f"In the chronological rolling-origin test (test year 2024) the baseline MAE is {base.get('MAE', '—')} and the best trained model is "
                f"{best['label'] + ' with MAE ' + str(best['MAE']) if best else 'not available'}. No trained model beats the baseline, so the preferred forecast is the baseline. "
                f"R² {m['R2']} is not accuracy.")
        return {'intent': 'model', 'answer': text, 'source': 'ml/reports/MODEL_EVALUATION.md; files/model_comparison_results.csv',
                'period': '2024 backtest; chronological test 2022–2024', 'tool_data': {'loo_lasso': m, 'loo_baseline': b, 'chronological_baseline': base, 'chronological_best_trained': best}}
    if unit:
        r = {x['unit']: x for x in D.district_rows()}[unit]
        f = D.feature_df()
        f24 = f[(f['year'] == 2024) & (f['region'] == unit)]
        factors = {}
        for g in ['cause', 'junction', 'vehicle']:
            t = f24[f24['feature_group'] == g].groupby('feature_label')['accidents'].sum()
            tot = t.sum()
            top = t.sort_values(ascending=False).head(1)
            factors[g] = {'label': str(top.index[0]), 'share': round(float(top.iloc[0] / tot * 100), 1)} if tot else None
        summary = [f"{name}: {factor['label']} ({factor['share']}%)" for name, factor in factors.items() if factor]
        text = (f"{unit}: recorded 2024 crashes {_fmt(r['crashes2024'])} (2023: {_fmt(r['crashes2023'])}); fatal crashes {_fmt(r['fatal2024'])}; people killed {_fmt(r['killed2024'])}. "
                f"2024 Lasso backtest {_fmt(r['backtest2024'])} (error {r['backtestError']:+.1f}). "
                f"Preferred forecast 2025 (same as 2024): {_fmt(r['forecast2025'])}; Lasso research forecast 2025: {_fmt(r['forecast2025Lasso'])}; both untested. "
                f"Risk score {r['risk']:.2f} ({r['band']} band among 38 units; relative rank, not a probability). "
                + ('Top 2024 categories: ' + '; '.join(summary) + '. ' if summary else '')
                + 'Latest data year: 2024; forecast target: 2025.')
        return {'intent': 'unit_summary', 'answer': text, 'source': 'KSP district/unit totals and 2024 feature tables via OpenCity; ml/artifacts',
                'period': '2020–2024 recorded; 2025 forecast (untested)', 'tool_data': {'unit': r, 'factors': factors}}
    if re.search(r'\b(limit|limitation|caveat|gap|missing|coverage|data source|dataset|quality)\b', q):
        text = ('Data limits: yearly district/unit totals 2020–2024 and Bengaluru station totals 2018–2022 only; no single-crash records; '
                'no population or vehicle counts; feature tables for 2023–2024 only; 2020–2022 rows have only crashes and people killed; '
                'Vijayanagara starts in 2022; no official road-segment blackspots; no live traffic; optional modelled weather is available on the Weather & Traffic page and is excluded from accident forecasts. '
                'Model limits: 38 units, one-year steps; the previous-year baseline beats every trained model; R² is not accuracy; error bands are descriptive, not confidence intervals.')
        return {'intent': 'limits', 'answer': text, 'source': 'docs/KNOWN_LIMITATIONS.md; docs/DATA_QUALITY_REPORT.md', 'period': '2020–2024', 'tool_data': {}}
    return {'intent': 'fallback',
            'answer': 'I can answer fixed question types only, from the data in this project: top districts by crashes, compare two units, summary for one unit, 2025 forecast, which model performs best, and data limits. Try: "Compare Udupi and Dakshina Kannada" or "Give a summary for Tumakuru".',
            'source': 'RoadLens deterministic assistant', 'period': 'n/a', 'tool_data': {}}


def answer(question: str, context_unit: str | None = None, context: dict | None = None, use_provider: bool = True) -> dict:
    from .assistant_tools import run, named_units
    base = run(question, context, context_unit) or deterministic(question, context_unit)
    out = dict(base)
    units = named_units(question)
    out.setdefault('context', {'units': units or ([context_unit] if context_unit in D.units() else []),
                              'topic': 'severity' if base['intent'] == 'severity_research' else 'model' if base['intent'] == 'model' else 'compare' if base['intent']=='compare' else 'general', 'year': 2024})
    unit = base['tool_data'].get('unit')
    out.setdefault('context_unit', unit.get('unit') if isinstance(unit, dict) else unit)
    if base['intent'] == 'compare':
        rows=base['tool_data']['units']
        out['chart']={'title':'Recorded crashes, 2024','labels':[row['unit'] for row in rows], 'series':[{'name':'Recorded crashes','values':[row['crashes2024'] for row in rows]}],'unit':'count'}
    out['versions'] = D.release()
    if base['tool_data'].get('research_version'): out['versions']['research_version']=base['tool_data']['research_version']
    out['uncertainty'] = ('GB severity research is not validated for Karnataka; scores are uncalibrated and predictions remain disabled.'
                          if base['intent'] == 'severity_research' else 'Forecasts are untested estimates. Error bands are descriptive plus/minus RMSE, not confidence intervals. Recorded totals are counts, not individual accident probabilities.')
    source_url = ('https://www.gov.uk/government/statistical-data-sets/road-safety-open-data' if base['intent'] == 'severity_research'
                  else 'https://open-meteo.com/' if base['intent'] == 'weather' else 'https://data.opencity.in/dataset/road-accidents-in-karnataka')
    if base['intent']=='top_stations': source_url='https://data.opencity.in/dataset/bengaluru-road-crashes-data'
    if base['intent']=='model': source_url='https://github.com/ChethanJogi/RoadLens/blob/main/ml/reports/MODEL_EVALUATION.md'
    out['citations'] = [] if base['intent'] in ('unsupported','fallback','clarify') else [{'title':base['source'], 'url':source_url, 'coverage':base['period']}]
    out['followups'] = ['Show historical trend for ' + (units[0] if units else context_unit or 'Udupi'), 'Which model performs best?', 'Explain Severity Research']
    out['llm_used'] = False
    out['provider_status'] = 'disabled'
    if use_provider and llm.configured() and base['intent'] not in ('fallback', 'unsupported', 'clarify'):
        try:
            generated = llm.summarize(base)
            out['provider_status'] = 'grounded-summary' if generated else 'invalid-output-fallback'
            if generated:
                out['provider_summary'] = generated
                out['llm_used'] = True
        except Exception:
            out['provider_status'] = 'unavailable-fallback'
    return out
