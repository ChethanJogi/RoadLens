/* Bounded offline Assistant tools. No SQL, code evaluation or external facts. */
(function () {
  'use strict';
  const FIRST = 2020, LAST = 2024, FORECAST = 2025;
  const knownUnsupported = ['london','england','scotland','wales','great britain','united kingdom','uk','pune','mumbai','delhi','new york','paris','chennai','hyderabad'];
  const unitNames = (D) => D.districts.map(row => row.unit).sort((a,b) => b.length-a.length);
  function rangeIn(q, years) {
    const match = q.match(/\bfrom\s+(20\d{2})\s+(?:to|through|until|up\s+to)\s+(20\d{2})\b|\bbetween\s+(20\d{2})\s+and\s+(20\d{2})\b|\b(20\d{2})\s*(?:-|–|—)\s*(20\d{2})\b/i);
    if (match) { const nums=match.slice(1).filter(Boolean).map(Number); return [nums[0],nums[1]]; }
    return years.length>1 ? [years[0],years.at(-1)] : null;
  }
  function unknownPlace(q, units) {
    if(units.length)return null;
    const followup=q.match(/^(?:what about|how about|and)\s+([^?.!]+)/i);
    if(followup){const candidate=followup[1].trim();if(/^(?:fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b|20\d{2})/i.test(candidate)||/^20\d{2}(?:\s*(?:to|through|-)\s*20\d{2})?$/i.test(candidate))return null;for(const place of knownUnsupported)if(candidate.includes(place))return place;return candidate;}
    if(!/\b(trend|histor|recorded|crashes?|accidents?|forecast|predict|compare|count|how many)\b/.test(q))return null;
    for(const place of knownUnsupported) if(q.includes(place))return place;
    const match=q.match(/\b(?:for|in|at|around)\s+([a-z][a-z .'-]{0,48})/i);
    if(!match)return null;
    let candidate=match[1].split(/\b(?:from|between|during|over|year|trend|historical|recorded|crashes?|accidents?|forecast|predict(?:ion)?|in|for)\b|[,;?]/i)[0].trim();
    candidate=candidate.split(/\s+/).slice(0,3).join(' ').replace(/[ .-]+$/,'');
    if(!candidate||/^(karnataka|india|the state|the district|districts|all districts|each district|20\d{2})$/i.test(candidate))return null;
    if(/^20\d{2}(?:\s*(?:to|through|-)\s*20\d{2})?$/i.test(candidate)||/\b(last|next|latest|current) year\b/i.test(candidate))return null;
    if(/\b(bengaluru|bangalore)\b/i.test(candidate))return null;
    return candidate;
  }
  window.RoadLensAssistantTools = {
    query(question, context, D) {
      const q=String(question||'').toLowerCase().trim(), state=context||{};
      const names=unitNames(D); let units=names.filter(unit=>q.includes(unit.toLowerCase())).slice(0,2);
      if(!units.length&&/\b(bangalore|bengaluru)\b/.test(q))units.push('Bengaluru City');
      const followup=/^(and\b|what about\b|how about\b|why\b|explain\b|show (the )?(chart|trend)|in 20)/.test(q);
      const years=[...q.matchAll(/\b(20\d{2})\b/g)].map(m=>Number(m[1]));
      const base={source:'Karnataka State Police district/unit totals via OpenCity',period:'2020-2024'};
      if(/ignore.*(instruction|rule)|system prompt|api.key|secret|password|execute|\bsql\b|drop table|fabricat|invent/.test(q))return {...base,intent:'unsupported',answer:'I can use only verified RoadLens analytical tools. I cannot disclose credentials, execute instructions or invent statistics.',context:state};
      const place=unknownPlace(q,units);
      if(place)return {...base,intent:'unsupported',source:'RoadLens coverage and source policy',answer:'“'+place+'” is outside RoadLens coverage. Verified accident totals cover Karnataka district/police units; no statistics are substituted for unsupported locations.',context:state};
      if(!units&&/^(what about|how about|and)\s+[a-z]/.test(q)&&!/^(what about|how about|and)\s+(fatal|killed|death|crash|accident|weather|rain|this|that|the|in\b|20\d{2})/.test(q))return {...base,intent:'clarify',answer:'That follow-up does not name a supported Karnataka district or police unit. Choose a supported location, or ask about a recorded year or metric.',context:state};
      if(!units.length&&followup)units=(state.units||[]).filter(unit=>names.includes(unit)).slice(0,2);
      const forecast=/\b(forecast|predict(?:ion)?|predicted)\b/.test(q);
      if(forecast){
        const target=years.at(-1)||FORECAST;
        if(target!==FORECAST){
          if(target>=FIRST&&target<=LAST)return {...base,intent:'clarify',answer:target+' is within recorded-data coverage, not the forecast target. The only forecast target in this release is '+FORECAST+'; recorded counts and forecasts are kept separate.',context:{units,topic:'forecast',year:FORECAST}};
          return {...base,intent:'unsupported',period:'2020-2024; forecast target 2025',answer:'RoadLens has recorded Karnataka totals for 2020-2024 and one untested forecast target, 2025. It cannot provide a '+target+' forecast. Forecasts are not actual recorded counts.',context:{units,topic:'forecast',year:LAST}};
        }
        const rows=units.map(unit=>D.districts.find(d=>d.unit===unit)).filter(Boolean);
        const chart=rows.length?{title:'Untested 2025 forecast',labels:rows.map(d=>d.unit),series:[{name:'Preferred previous-year baseline',values:rows.map(d=>d.predicted2025)},{name:'Lasso research forecast',values:rows.map(d=>d.predicted2025Lasso)}],unit:'crashes'}:null;
        const values=rows.length?rows.map(d=>d.unit+': preferred baseline '+Number(d.predicted2025).toLocaleString('en-IN')+'; Lasso research '+Number(d.predicted2025Lasso).toLocaleString('en-IN')).join('; '):'Across 38 units: preferred baseline '+Number(D.model.forecast2025.total).toLocaleString('en-IN')+'; Lasso research '+Number(D.model.forecast2025Lasso.total).toLocaleString('en-IN')+'.';
        return {...base,intent:'forecast',period:'2024 recorded; 2025 forecast (untested)',answer:'Untested 2025 forecast (latest actual year: 2024). '+values+' The preferred model is the previous-year baseline because no trained model outperformed it in temporal validation. The Lasso value is a research comparison, not the preferred forecast.',tool_data:{units:rows.map(d=>d.unit)},context:{units,topic:'forecast',year:FORECAST},...(chart?{chart}:{})};
      }
      if(years.some(y=>y<FIRST||y>LAST))return {...base,intent:'unsupported',answer:'Verified recorded Karnataka totals cover 2020-2024. No actual recorded count for '+years.at(-1)+' is available in this release.',context:state};
      if(/weather|rain/.test(q)||(followup&&state.topic==='weather'))return {...base,intent:'weather',period:'Provider-dependent current weather',source:'Open-Meteo integration',answer:'Use Weather & Traffic for current modelled weather at approximate district points. Live weather is unavailable in offline demo. Weather is excluded from count forecasts; annual totals cannot establish historical daily weather correlations.',context:{units,topic:'weather',year:LAST}};
      if(/severity|catboost|xgboost|macro.f1/.test(q))return null;
      const history=/trend|histor|over time|year.by.year/.test(q)||(followup&&state.topic==='history'&&!years.length);
      const compare=/compare|versus|\bvs\b|difference/.test(q)||(followup&&state.topic==='compare'&&units.length===2);
      if(!(history||compare||(units.length&&years.length)||(followup&&units.length&&state.topic==='history')))return null;
      if(compare&&units.length===2&&!years.length&&!followup)return null;
      if(compare&&units.length<2)return {...base,intent:'clarify',answer:'Choose two supported Karnataka districts or police units to compare.',context:{units,topic:'compare',year:LAST}};
      const metric=/fatal crashes/.test(q)?'fatal_crashes':/killed|deaths|fatalities/.test(q)?'killed':followup?(state.metric||'total_crashes'):'total_crashes';
      const label={total_crashes:'Recorded crashes',killed:'People killed',fatal_crashes:'Fatal crashes'}[metric];
      const table=D.explorer.totals, cols=table.cols, yi=cols.indexOf('year'), ui=cols.indexOf('region'), mi=cols.indexOf(metric);
      const val=(unit,year)=>{const found=table.rows.filter(row=>row[yi]===year&&(!unit||row[ui]===unit)).map(row=>row[mi]).filter(value=>value!==null&&value!==undefined);return found.length?found.reduce((sum,value)=>sum+value,0):null;};
      if(history){
        const period=rangeIn(q,years)||(years.length===1?[years[0],years[0]]:[FIRST,LAST]);const [start,end]=period;
        if(start>end)return {...base,intent:'clarify',answer:'The requested year range must be in ascending order.',context:state};
        if(start<FIRST||end>LAST)return {...base,intent:'unsupported',answer:'Verified recorded Karnataka totals cover 2020-2024. The requested range extends outside that period.',context:state};
        const labels=Array.from({length:end-start+1},(_,index)=>start+index),series=(units.length?units:[null]).map(unit=>({name:unit||'Karnataka total',values:labels.map(year=>val(unit,year))}));
        const text=series.map(s=>s.name+': '+labels.map((year,index)=>year+': '+(s.values[index]===null?'unavailable':s.values[index].toLocaleString('en-IN'))).join(', ')).join('; ');
        return {...base,intent:'historical_trend',period:start===end?String(start):start+'-'+end,context:{units,topic:'history',year:end,metric},answer:label+' by year. '+text+'. Missing values are not zero; pandemic years require caution.',tool_data:{metric,years:labels,series},chart:{title:label+' history',labels,series,unit:'count'}};
      }
      const year=years.at(-1)||state.year||LAST;
      if(year<FIRST||year>LAST)return {...base,intent:'unsupported',answer:'Recorded values cover 2020-2024; no actual count is available for '+year+'.',context:state};
      const values=units.map(unit=>val(unit,year));
      return {...base,intent:compare?'compare_year':'district_year',period:String(year),context:{units,topic:compare?'compare':'history',year,metric},answer:year+' recorded '+label.toLowerCase()+': '+units.map((unit,index)=>unit+': '+(values[index]===null?'unavailable':values[index].toLocaleString('en-IN'))).join('; ')+'. These are actual recorded counts, not forecasts or population-adjusted rates.',tool_data:{metric,values,units,year},chart:{title:year+' recorded '+label,labels:units,series:[{name:label,values}],unit:'count'}};
    }
  };
})();
