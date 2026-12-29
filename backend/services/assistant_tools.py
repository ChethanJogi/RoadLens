"""Allowlisted analytical tools for the RoadLens Assistant.

No SQL, code evaluation, open-ended dataset lookup or LLM-selected arguments.
"""
from __future__ import annotations

import re

from . import data as D

SOURCE = 'Karnataka State Police district/unit totals via OpenCity'
METRICS = {'total_crashes': 'recorded crashes', 'killed': 'people killed', 'fatal_crashes': 'fatal crashes'}
LATEST_YEAR = 2024
FIRST_YEAR = 2020
FORECAST_YEAR = 2025
UNSUPPORTED_LOCATIONS = ('london', 'england', 'scotland', 'wales', 'great britain', 'united kingdom',
                         'uk', 'pune', 'mumbai', 'delhi', 'new york', 'paris', 'chennai', 'hyderabad')


def named_units(question: str) -> list[str]:
    found = [u for u in sorted(D.units(), key=len, reverse=True)
             if re.search(r'(?<!\w)' + re.escape(u) + r'(?!\w)', question, re.I)]
    if not found and re.search(r'\b(bangalore|bengaluru)\b', question, re.I):
        found = ['Bengaluru City']
    return found[:2]


def _requested_location(question: str) -> str | None:
    """Find an explicit unknown place after a location preposition, when present."""
    q = question.strip()
    for place in UNSUPPORTED_LOCATIONS:
        if re.search(r'(?<!\w)' + re.escape(place) + r'(?!\w)', q, re.I):
            return place
    for match in re.finditer(r'\b(?:for|in|at|around)\s+([A-Za-z][A-Za-z .\'-]{0,48})', q, re.I):
        candidate = re.split(r'\b(?:from|between|during|over|year|trend|historical|recorded|crashes?|accidents?|forecast|predict(?:ion)?|in|for)\b|[,;?]', match.group(1), maxsplit=1, flags=re.I)[0].strip(' .-')
        words = candidate.split()
        if len(words) > 3:
            candidate = ' '.join(words[:3])
        normalized = candidate.casefold()
        if not candidate or normalized in {'karnataka', 'india', 'the state', 'the district', 'districts', 'all districts', 'each district'}:
            continue
        if re.fullmatch(r'20\d{2}(?:\s*(?:to|through|-)\s*20\d{2})?', candidate):
            continue
        if any(word in normalized for word in ('last year', 'next year', 'latest year', 'current year')):
            continue
        if candidate in D.units() or re.search(r'\b(bengaluru|bangalore)\b', candidate, re.I):
            continue
        return candidate
    return None


def _year_range(question: str, years: list[int]) -> tuple[int, int] | None:
    patterns = (
        r'\bfrom\s+(20\d{2})\s+(?:to|through|until|up\s+to)\s+(20\d{2})\b',
        r'\bbetween\s+(20\d{2})\s+and\s+(20\d{2})\b',
        r'\b(20\d{2})\s*(?:-|–|—)\s*(20\d{2})\b',
    )
    for pattern in patterns:
        match = re.search(pattern, question, re.I)
        if match:
            return int(match[1]), int(match[2])
    if len(years) >= 2:
        return years[0], years[-1]
    return None


def _unsupported_year(year: int, *, forecast: bool) -> dict:
    if forecast:
        message = (f'RoadLens has recorded Karnataka totals for {FIRST_YEAR}–{LATEST_YEAR} and one untested forecast target, '
                   f'{FORECAST_YEAR}. It cannot provide a {year} forecast. Forecasts are not actual recorded counts.')
    else:
        message = (f'Verified recorded Karnataka totals cover {FIRST_YEAR}–{LATEST_YEAR}. '
                   f'No actual recorded count for {year} is available in this release.')
    return {'intent': 'unsupported', 'answer': message, 'source': SOURCE,
            'period': f'{FIRST_YEAR}-{LATEST_YEAR}; forecast target {FORECAST_YEAR}',
            'tool_data': {}, 'context': {'units': [], 'topic': 'forecast' if forecast else 'history', 'year': LATEST_YEAR}}


def _historical_values(units: list[str], metric: str, start: int, end: int) -> tuple[list[int], list[dict]]:
    labels = list(range(start, end + 1))
    series = []
    for unit in units or [None]:
        values = []
        for year in labels:
            table = D.districts_df(year)
            if unit:
                value = D.optional_count(table.loc[unit, metric]) if unit in table.index else None
            else:
                value = int(table[metric].sum()) if table[metric].notna().any() else None
            values.append(value)
        series.append({'name': unit or 'Karnataka total', 'values': values})
    return labels, series


def run(question: str, context: dict | None = None, context_unit: str | None = None) -> dict | None:
    q = question.lower().strip()
    context = context or {}
    prior = [u for u in context.get('units', []) if u in D.units()][:2]
    if not prior and context_unit in D.units():
        prior = [context_unit]
    units = named_units(question)
    followup = bool(re.match(r'^(and\b|what about\b|how about\b|why\b|explain\b|show (the )?(chart|trend)|in 20)', q))
    years = [int(y) for y in re.findall(r'\b(20\d{2})\b', q)]
    location_query = bool(re.search(r'\b(trend|histor|recorded|crashes?|accidents?|forecast|predict|compare|count|how many)\b', q))
    unknown_location = _requested_location(question) if location_query and not units else None
    if unknown_location:
        return {'intent': 'unsupported',
                'answer': f'“{unknown_location}” is outside RoadLens coverage. The verified accident totals cover Karnataka district/police units; no statistics are substituted for unsupported locations.',
                'source': 'RoadLens coverage and source policy', 'period': f'{FIRST_YEAR}-{LATEST_YEAR}',
                'tool_data': {}, 'context': context}
    if (not units and re.match(r'^(?:what about|how about|and)\s+[a-z]', q)
            and not re.match(r'^(?:what about|how about|and)\s+(?:fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b|20\d{2})', q)):
        return {'intent': 'clarify', 'answer': 'That follow-up does not name a supported Karnataka district or police unit. Choose a supported location, or ask about a recorded year or metric.',
                'source': 'RoadLens supported filter policy', 'period': f'{FIRST_YEAR}-{LATEST_YEAR}', 'tool_data': {}, 'context': context}
    if not units and followup:
        units = prior

    # Prompt injection and unsupported administrative operations are rejected before any provider call.
    if re.search(r'ignore.*(instruction|rule)|system prompt|api.key|secret|password|execute|\bsql\b|drop table|fabricat|invent', q):
        return {'intent': 'unsupported', 'answer': 'I can use only verified RoadLens analytical tools. I cannot disclose credentials, execute instructions or invent statistics.',
                'source': 'RoadLens analytical tool policy', 'period': 'n/a', 'tool_data': {}, 'context': context}

    range_pair = _year_range(q, years)
    forecast = bool(re.search(r'\b(forecast|predict(?:ion)?|predicted)\b', q))
    if forecast:
        requested = years[-1] if years else FORECAST_YEAR
        if requested != FORECAST_YEAR:
            if FIRST_YEAR <= requested <= LATEST_YEAR:
                return {'intent': 'clarify',
                        'answer': f'{requested} is within the recorded-data period ({FIRST_YEAR}–{LATEST_YEAR}), not the forecast target. The only forecast target in this release is {FORECAST_YEAR}; recorded counts and forecasts are kept separate.',
                        'source': SOURCE, 'period': f'{FIRST_YEAR}-{LATEST_YEAR}', 'tool_data': {},
                        'context': {'units': units, 'topic': 'forecast', 'year': FORECAST_YEAR}}
            return _unsupported_year(requested, forecast=True)
        rows = D.district_rows()
        if units:
            selected = [row for row in rows if row['unit'] in units]
            if not selected:
                return {'intent': 'unsupported', 'answer': 'No forecast is available for that location in the Karnataka release.',
                        'source': SOURCE, 'period': str(FORECAST_YEAR), 'tool_data': {}, 'context': context}
            values = [row['forecast2025'] for row in selected]
            lasso = [row['forecast2025Lasso'] for row in selected]
            text = '; '.join(f"{row['unit']}: preferred baseline {value:,.0f}; Lasso research {research:,.0f}"
                             for row, value, research in zip(selected, values, lasso))
            total = sum(values)
            tool_data = {'units': units, 'preferred_values': values, 'lasso_values': lasso, 'preferred_total': total}
            chart = {'title': f'Untested {FORECAST_YEAR} forecast', 'labels': units,
                     'series': [{'name': 'Preferred previous-year baseline', 'values': values},
                                {'name': 'Lasso research forecast', 'values': lasso}], 'unit': 'crashes'}
        else:
            deployed = D.deployed()
            preferred = deployed['forecast_2025_preferred_total']
            lasso_total = deployed['forecast_2025_lasso_total']
            text = f'Across 38 units, preferred previous-year baseline: {preferred:,.0f}; Lasso research forecast: {lasso_total:,.0f}.'
            tool_data = {'preferred_total': preferred, 'lasso_total': lasso_total}
            chart = None
        return {'intent': 'forecast', 'answer': f'Untested {FORECAST_YEAR} forecast (latest actual year: {LATEST_YEAR}). {text} '
                'The preferred model is the previous-year baseline because no trained model outperformed it in temporal validation. '
                'The Lasso value is a research comparison, not the preferred forecast.',
                'source': SOURCE + '; ml/artifacts/registry.json', 'period': f'{LATEST_YEAR} recorded; {FORECAST_YEAR} forecast (untested)',
                'tool_data': tool_data, 'context': {'units': units, 'topic': 'forecast', 'year': FORECAST_YEAR},
                **({'chart': chart} if chart else {})}

    if any(y < FIRST_YEAR or y > LATEST_YEAR for y in years):
        return _unsupported_year(years[-1], forecast=False)
    if not units and re.match(r'^(what about|how about|and)\s+[a-z]', q) and not re.match(
            r'^(what about|how about|and)\s+(fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b)', q):
        return {'intent': 'clarify', 'answer': 'Specify a supported Karnataka district/police unit, a recorded year or a metric. Unsupported locations are not substituted.',
                'source': 'RoadLens supported filter policy', 'period': f'{FIRST_YEAR}-{LATEST_YEAR}', 'tool_data': {}, 'context': context}

    if 'weather' in q or 'rain' in q or (followup and context.get('topic') == 'weather'):
        from .weather import cached_snapshot
        district = {'Bengaluru City': 'Bangalore', 'Bengaluru Dist': 'Bangalore'}.get(units[0], units[0]) if units else None
        cached = cached_snapshot(district) if district else None
        if cached:
            current = cached['data'].get('current', {})
            valid = current.get('time', 'unavailable')
            values = '; '.join(label + ': ' + ('unavailable' if current.get(key) is None else str(current[key]) + ' ' + unit)
                               for key, label, unit in [('temperature_2m', 'temperature', 'C'), ('rain', 'rainfall', 'mm'),
                                                       ('relative_humidity_2m', 'humidity', '%'), ('wind_speed_10m', 'wind speed', 'km/h')])
            return {'intent': 'weather', 'answer': f'{district} approximate representative point, modelled weather: {values}. Valid {valid}; retrieved {cached["retrieved_at"]}. '
                    + ('Stale cached data; not current.' if cached['stale'] else 'Cached provider data, not a station observation.')
                    + ' Weather is excluded from count forecasts.', 'source': 'Open-Meteo (CC BY 4.0)', 'period': valid,
                    'tool_data': {'retrieved_at': cached['retrieved_at'], 'stale': cached['stale']},
                    'context': {'units': units, 'topic': 'weather', 'year': LATEST_YEAR}}
        return {'intent': 'weather', 'answer': 'Current weather is available on Weather & Traffic through approximate mapped district points. Live lookup is not performed by the Assistant. Weather is not used in accident-count forecasts; annual crash totals cannot establish historical daily weather correlations.',
                'source': 'Open-Meteo weather integration; docs/WEATHER_TRAFFIC.md', 'period': 'Provider-dependent current weather',
                'tool_data': {}, 'context': {'units': units, 'topic': 'weather', 'year': LATEST_YEAR}}
    if re.search(r'\b(severity|catboost|xgboost|macro.f1)\b', q):
        return None

    topic = context.get('topic', 'general')
    is_history = bool(re.search(r'trend|histor|over time|year.by.year', q)) or (followup and topic == 'history' and not years)
    is_compare = bool(re.search(r'compare|versus|\bvs\b|difference', q)) or (followup and topic == 'compare' and len(units) == 2)
    if not (is_history or is_compare or (units and years) or (followup and units and topic == 'history')):
        return None
    if is_compare and len(units) == 2 and not years and not followup:
        return None
    if is_compare and len(units) < 2:
        return {'intent': 'clarify', 'answer': 'Choose two supported Karnataka districts or police units to compare.', 'source': SOURCE,
                'period': f'{FIRST_YEAR}-{LATEST_YEAR}', 'tool_data': {},
                'context': {'units': units, 'topic': 'compare', 'year': LATEST_YEAR}}

    metric = 'fatal_crashes' if 'fatal crashes' in q else 'killed' if re.search(r'killed|deaths|fatalities', q) else context.get('metric', 'total_crashes') if followup else 'total_crashes'
    if metric not in METRICS:
        metric = 'total_crashes'
    if is_history:
        if range_pair:
            start, end = range_pair
            if start > end:
                return {'intent': 'clarify', 'answer': 'The requested year range must be in ascending order.', 'source': SOURCE,
                        'period': f'{FIRST_YEAR}-{LATEST_YEAR}', 'tool_data': {}, 'context': context}
        elif years:
            start = end = years[-1]
        else:
            start, end = FIRST_YEAR, LATEST_YEAR
        if start < FIRST_YEAR or end > LATEST_YEAR:
            return _unsupported_year(start if start < FIRST_YEAR else end, forecast=False)
        labels, series = _historical_values(units, metric, start, end)
        text = '; '.join(row['name'] + ': ' + ', '.join(str(year) + ': ' + ('unavailable' if value is None else f'{value:,}')
                          for year, value in zip(labels, row['values'])) for row in series)
        period = f'{start}-{end}' if start != end else str(start)
        state = {'units': units, 'topic': 'history', 'year': end, 'metric': metric}
        return {'intent': 'historical_trend', 'answer': METRICS[metric].capitalize() + ' by year. ' + text
                + '. Missing values are not zero; 2020–2021 were affected by pandemic travel restrictions.',
                'source': SOURCE, 'period': period, 'tool_data': {'metric': metric, 'years': labels, 'series': series},
                'context': state, 'chart': {'title': METRICS[metric].capitalize() + ' history', 'labels': labels,
                                             'series': series, 'unit': 'count'}}

    year = years[-1] if years else context.get('year', LATEST_YEAR)
    if year not in range(FIRST_YEAR, LATEST_YEAR + 1):
        return _unsupported_year(year, forecast=False)
    table = D.districts_df(year)
    values = [D.optional_count(table.loc[unit, metric]) if unit in table.index else None for unit in units]
    text = '; '.join(unit + ': ' + ('unavailable' if value is None else f'{value:,}') for unit, value in zip(units, values))
    state = {'units': units, 'topic': 'compare' if is_compare else 'history', 'year': year, 'metric': metric}
    return {'intent': 'compare_year' if is_compare else 'district_year',
            'answer': f'{year} recorded {METRICS[metric]}: ' + text + '. These are actual recorded counts, not forecasts or population-adjusted rates.',
            'source': SOURCE, 'period': str(year),
            'tool_data': {'metric': metric, 'values': values, 'units': units, 'year': year,
                          'unit': units[0] if len(units) == 1 else None,
                          'crashes': values[0] if len(units) == 1 and metric == 'total_crashes' else None},
            'context': state, 'context_unit': units[0] if len(units) == 1 else None,
            'chart': {'title': f'{year} recorded {METRICS[metric]}', 'labels': units,
                      'series': [{'name': METRICS[metric], 'values': values}], 'unit': 'count'}}
