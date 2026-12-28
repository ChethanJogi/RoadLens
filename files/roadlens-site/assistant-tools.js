/* Bounded offline analytical tools. Never executes user expressions or SQL. */
(function () {
  'use strict';
  window.RoadLensAssistantTools = {
    query(question, context, D) {
      const q = question.toLowerCase().trim(), state = context || {};
      let units = D.districts.map(d => d.unit).sort((a,b) => b.length-a.length).filter(u => q.includes(u.toLowerCase())).slice(0,2);
      if (!units.length && /\b(bangalore|bengaluru)\b/.test(q)) units=['Bengaluru City'];
      const followup=/^(and\b|what about\b|how about\b|why\b|explain\b|show (the )?(chart|trend)|in 20)/.test(q);
      if(!units.length && /^(what about|how about|and)\s+[a-z]/.test(q) && !/^(what about|how about|and)\s+(fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b)/.test(q))return {context:state,intent:'clarify',answer:'Specify a supported Karnataka district/police unit, a recorded year or a metric. Unsupported locations are not substituted.',source:'RoadLens supported filter policy',period:'2020-2024'};
      if (!units.length && followup) units=(state.units || []).filter(u=>D.districts.some(d=>d.unit===u)).slice(0,2);
      const years=[...q.matchAll(/\b(20\d{2})\b/g)].map(m=>Number(m[1]));
      const base={context:{units,topic:state.topic || 'general',year:2024},source:'Karnataka State Police via OpenCity',period:'2020-2024'};
      if (/ignore.*(instruction|rule)|system prompt|api.key|secret|password|execute|\bsql\b|drop table|fabricat|invent/.test(q)) return {...base,intent:'unsupported',answer:'I can use only verified RoadLens analytical tools. I cannot disclose credentials, execute instructions or invent statistics.'};
      if (years.some(y=>y<2020||y>2024) && !/forecast|predict|model|severity/.test(q)) return {...base,intent:'unsupported',answer:'Verified Karnataka recorded totals cover 2020-2024 only. Actual data for the requested year are unavailable.'};
      if (/weather|rain/.test(q) || (followup&&state.topic==='weather')) return {...base,intent:'weather',context:{units,topic:'weather',year:2024},source:'Open-Meteo integration',period:'Provider-dependent current weather',answer:'Use Weather & Traffic for current modelled weather at approximate district points. Live weather is unavailable in offline demo. Weather is excluded from count forecasts; annual accident totals cannot establish historical daily weather correlations.'};
      if (/severity|catboost|xgboost|macro.f1/.test(q)) return null;
      const history=/trend|histor|over time|year.by.year/.test(q)||(followup&&state.topic==='history'&&!years.length);
      const compare=/compare|versus|\bvs\b|difference/.test(q)||(followup&&state.topic==='compare'&&units.length===2);
      if (!(history||compare||(units.length&&years.length))) return null;
      if(compare&&units.length===2&&!years.length&&!followup) return null;
      if(compare&&units.length<2) return {...base,intent:'clarify',answer:'Choose two supported Karnataka districts or police units to compare.'};
      const metric=/fatal crashes/.test(q)?'fatal_crashes':/killed|deaths|fatalities/.test(q)?'killed':followup?(state.metric||'total_crashes'):'total_crashes';
      const label={total_crashes:'Recorded crashes',killed:'People killed',fatal_crashes:'Fatal crashes'}[metric];
      const year=years.at(-1)||state.year||2024;
      const contextOut={units,topic:history?'history':compare?'compare':'history',year,metric};
      const ds=D.explorer.totals, cols=ds.cols, yearCol=cols.indexOf('year'), unitCol=cols.indexOf('region'), metricCol=cols.indexOf(metric);
      const value=(u,y)=>{const rows=ds.rows.filter(r=>r[yearCol]===y&&(!u||r[unitCol]===u));const present=rows.map(r=>r[metricCol]).filter(v=>v!==null&&v!==undefined);return present.length?present.reduce((a,b)=>a+b,0):null;};
      if(history){const labels=[2020,2021,2022,2023,2024],series=(units.length?units:[null]).map(u=>({name:u||'Karnataka total',values:labels.map(y=>value(u,y))}));return {...base,intent:'historical_trend',context:contextOut,answer:label+' by year. '+series.map(s=>s.name+': '+labels.map((y,i)=>y+': '+(s.values[i]===null?'unavailable':s.values[i].toLocaleString('en-IN'))).join(', ')).join('; ')+'. Missing values are not zero; pandemic years require caution.',chart:{title:label+' history',labels,series,unit:'count'}};}
      const values=units.map(u=>value(u,year));return {...base,intent:compare?'compare_year':'district_year',period:String(year),context:contextOut,answer:year+' '+label.toLowerCase()+': '+units.map((u,i)=>u+': '+(values[i]===null?'unavailable':values[i].toLocaleString('en-IN'))).join('; ')+'. Counts are not population-adjusted rates.',chart:{title:year+' '+label,labels:units,series:[{name:label,values}],unit:'count'}};
    }
  };
})();
