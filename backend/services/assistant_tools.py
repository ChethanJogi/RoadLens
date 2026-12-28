"""Allowlisted analytical tools. No SQL, code evaluation or LLM-selected arguments."""
import re
from . import data as D

SOURCE = 'Karnataka State Police district/unit totals via OpenCity'
METRICS = {'total_crashes': 'recorded crashes', 'killed': 'people killed', 'fatal_crashes': 'fatal crashes'}


def named_units(question):
    found = [u for u in sorted(D.units(), key=len, reverse=True) if re.search(r'(?<!\w)' + re.escape(u) + r'(?!\w)', question, re.I)]
    if not found and re.search(r'\b(bangalore|bengaluru)\b', question, re.I):
        found = ['Bengaluru City']
    return found[:2]


def run(question, context=None, context_unit=None):
    q = question.lower().strip()
    context = context or {}
    prior = [u for u in context.get('units', []) if u in D.units()][:2]
    if not prior and context_unit in D.units(): prior = [context_unit]
    units = named_units(q)
    followup = bool(re.search(r'^(and\b|what about\b|how about\b|why\b|explain\b|show (the )?(chart|trend)|in 20)', q))
    if not units and re.match(r'^(what about|how about|and)\s+[a-z]', q) and not re.match(r'^(what about|how about|and)\s+(fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b)', q):
        return {'intent':'clarify', 'answer':'Specify a supported Karnataka district/police unit, a recorded year or a metric. I will not substitute an unsupported location.', 'source':SOURCE, 'period':'2020-2024', 'tool_data':{}, 'context':context}
    if not units and followup: units = prior
    years = [int(y) for y in re.findall(r'\b(20\d{2})\b', q)]
    if any(y < 2020 or y > 2024 for y in years) and not re.search(r'forecast|predict|model|severity', q):
        return {'intent': 'unsupported', 'answer': 'Verified Karnataka recorded totals cover 2020-2024 only. No actual values are available here for the requested year.', 'source': SOURCE, 'period': '2020-2024', 'tool_data': {}, 'context': context}
    if re.search(r'ignore.*(instruction|rule)|system prompt|api.key|secret|password|execute|\bsql\b|drop table|fabricat|invent', q):
        return {'intent': 'unsupported', 'answer': 'I can use only verified RoadLens analytical tools. I cannot disclose credentials, execute instructions or invent statistics.', 'source': 'RoadLens analytical tool policy', 'period': 'n/a', 'tool_data': {}, 'context': context}
    if 'weather' in q or 'rain' in q or (followup and context.get('topic') == 'weather'):
        from .weather import cached_snapshot
        district = {'Bengaluru City':'Bangalore','Bengaluru Dist':'Bangalore'}.get(units[0], units[0]) if units else None
        cached = cached_snapshot(district) if district else None
        if cached:
            current=cached['data'].get('current', {})
            valid=current.get('time','unavailable')
            values='; '.join(label+': '+('unavailable' if current.get(key) is None else str(current[key])+' '+unit) for key,label,unit in [('temperature_2m','temperature','C'),('rain','rainfall','mm'),('relative_humidity_2m','humidity','%'),('wind_speed_10m','wind speed','km/h')])
            return {'intent':'weather', 'answer':f'{district} approximate representative point, modelled weather: {values}. Valid {valid}; retrieved {cached["retrieved_at"]}. '+('Stale cached data; not current.' if cached['stale'] else 'Cached provider data, not a station observation.')+' Weather is excluded from count forecasts.', 'source':'Open-Meteo (CC BY 4.0)', 'period':valid, 'tool_data':{'retrieved_at':cached['retrieved_at'],'stale':cached['stale']}, 'context':{'units':units,'topic':'weather','year':2024}}
        return {'intent': 'weather', 'answer': 'Current weather is available on Weather & Traffic through approximate mapped district points. Live lookup is not performed by the Assistant. Weather is not used in accident-count forecasts; annual crash totals cannot establish historical daily weather correlations.', 'source': 'Open-Meteo weather integration; docs/WEATHER_TRAFFIC.md', 'period': 'Provider-dependent current weather', 'tool_data': {}, 'context': {'units': units, 'topic': 'weather', 'year': 2024}}
    if re.search(r'severity|catboost|xgboost|macro.f1', q): return None
    topic = context.get('topic', 'general')
    is_history = bool(re.search(r'trend|histor|over time|year.by.year', q)) or (followup and topic == 'history' and not years)
    is_compare = bool(re.search(r'compare|versus|\bvs\b|difference', q)) or (followup and topic == 'compare' and len(units) == 2)
    if not (is_history or is_compare or (units and years) or (followup and units and topic == 'history')): return None
    if is_compare and len(units) == 2 and not years and not followup: return None
    if is_compare and len(units) < 2:
        return {'intent':'clarify', 'answer':'Choose two supported Karnataka districts or police units to compare.', 'source': SOURCE, 'period':'2020-2024', 'tool_data':{}, 'context': {'units':units,'topic':'compare','year':2024}}
    metric = 'fatal_crashes' if 'fatal crashes' in q else 'killed' if re.search(r'killed|deaths|fatalities', q) else context.get('metric', 'total_crashes') if followup else 'total_crashes'
    if metric not in METRICS: metric = 'total_crashes'
    year = years[-1] if years else context.get('year', 2024)
    if year not in range(2020, 2025): year = 2024
    state = {'units':units, 'topic':'history' if is_history else 'compare' if is_compare else 'history', 'year':year, 'metric':metric}
    if is_history:
        labels = list(range(2020,2025)); series=[]
        for unit in units or [None]:
            values=[]
            for y in labels:
                table=D.districts_df(y)
                if unit:
                    value=D.optional_count(table.loc[unit, metric]) if unit in table.index else None
                else:
                    value=int(table[metric].sum()) if table[metric].notna().any() else None
                values.append(value)
            series.append({'name':unit or 'Karnataka total','values':values})
        text='; '.join(row['name'] + ': ' + ', '.join(str(y)+': '+('unavailable' if v is None else f'{v:,}') for y,v in zip(labels,row['values'])) for row in series)
        return {'intent':'historical_trend','answer':METRICS[metric].capitalize()+' by year. '+text+'. Missing values are not zero; 2020-2021 were affected by pandemic travel restrictions.', 'source':SOURCE,'period':'2020-2024','tool_data':{'metric':metric},'context':state,'chart':{'title':METRICS[metric].capitalize()+' history','labels':labels,'series':series,'unit':'count'}}
    table=D.districts_df(year);values=[D.optional_count(table.loc[u,metric]) if u in table.index else None for u in units]
    text='; '.join(u+': '+('unavailable' if v is None else f'{v:,}') for u,v in zip(units,values))
    return {'intent':'compare_year' if is_compare else 'district_year','answer':f'{year} {METRICS[metric]}: '+text+'. These are recorded counts, not population-adjusted rates.', 'source':SOURCE,'period':str(year),'tool_data':{'metric':metric,'values':values, 'unit':units[0] if len(units)==1 else None, 'crashes':values[0] if len(units)==1 and metric=='total_crashes' else None},'context':state,'context_unit':units[0] if len(units)==1 else None,'chart':{'title':f'{year} {METRICS[metric]}','labels':units,'series':[{'name':METRICS[metric],'values':values}],'unit':'count'}}
