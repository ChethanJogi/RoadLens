/* RoadLens 2.0 pages: comparison, risk, XAI, what-if, ML lab, assistant, explorer, reports, settings.
   Uses the local snapshot in offline demo mode. */
(function () {
  'use strict';

  function init(api) {
    const D = api.D, unitMap = api.unitMap, fmt = api.fmt, esc = api.esc, pctChg = api.pctChg;
    const MODEL_VER = D.model.version || 'v1.0-lasso-2023-2024';
    const FEAT_LABELS = ['Crashes in 2023', 'People killed in 2023', 'People injured in 2023', 'Fatal crashes in 2023', 'Non-fatal crashes in 2023'];
    const SRC_TOTALS = 'Karnataka State Police district/unit totals via OpenCity, 2020–2024';
    const SRC_STATIONS = 'Bengaluru Traffic Police station tables via OpenCity, 2018–2022';
    const SRC_FEATURES = 'KSP Road Accidents in Karnataka report tables via OpenCity, 2023–2024';
    const META = D.meta || { latestDataYear: 2024, forecastTargetYear: 2025, stationDataYears: '2018–2022' };
    const FRESH = 'Latest data year: ' + META.latestDataYear + ' · Forecast target: ' + META.forecastTargetYear + ' (untested, no ' + META.forecastTargetYear + ' district totals in this release)';
    function median(values) {
      const a = values.slice().sort((x, y) => x - y);
      if (!a.length) return NaN;
      const m = Math.floor(a.length / 2);
      return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2;
    }
    function forecastNote() {
      const L = D.model.forecast2025Lasso || {};
      return 'Forecast ' + META.forecastTargetYear + ': the <b>preferred</b> forecast is the previous-year baseline (same as ' + META.latestDataYear + '), kept because no trained model beats it in chronological testing. The Lasso research model forecast (' + fmt(L.total) + ' crashes in total) is shown where the Lasso model is discussed.';
    }

    function bandTag(b) { return `<span class="tag ${String(b).toLowerCase()}">${esc(b)}</span>`; }
    function byCrash() { return D.districts.slice().sort((a, b) => b.crashes2024 - a.crashes2024); }
    function chgTxt(d) { const p = pctChg(d.crashes2024, d.crashes2023); return p === null ? '—' : (p > 0 ? '+' : '') + p + '%'; }
    function topFactor(d, g) {
      const f = d.factors2024 && Object.keys(d.factors2024).length ? d.factors2024 : d.factors;
      return (f && f[g] && f[g][0]) || { label: '—', share: 0 };
    }
    /* exact linear arithmetic of the full-data Lasso model: full = intercept + sum(coef * (x - mean) / scale) */
    function contribOf(v) {
      const e = D.model.explain;
      const x = [v.crashes, v.killed, v.injured, v.fatal, v.nonfatal];
      const contrib = e.features.map((f, j) => e.coef[j] * (x[j] - e.mean[j]) / e.scale[j]);
      return { e, x, contrib, full: e.intercept + contrib.reduce((a, b) => a + b, 0) };
    }
    function contribRowsHtml(contrib, labels = FEAT_LABELS) {
      const maxAbs = Math.max(1, ...contrib.map(Math.abs));
      return contrib.map((c, j) => {
        const zero = Math.abs(c) < 0.5;
        const w = Math.min(100, Math.abs(c) / maxAbs * 100);
        const val = zero ? 'no effect' : (c > 0 ? '+' : '−') + fmt(Math.abs(c)) + ' crashes';
        return `<div class="xai-row"><span class="xai-lbl">${esc(labels[j])}</span><b class="${zero ? 'zero' : c > 0 ? 'pos' : 'neg'}">${val}</b><div class="xai-track"><i class="${c >= 0 ? 'pos' : 'neg'}" style="width:${zero ? 0 : Math.max(2, w)}%"></i></div></div>`;
      }).join('');
    }

    let researchPromise;
    function loadResearch() {
      if (!researchPromise) researchPromise = (api.server ? api.server.get('/api/research') : Promise.resolve(window.ROADLENS_RESEARCH)).then(data => {
        if (!data || !data.severity) throw new Error('Research snapshot unavailable.');
        if (api.server && data.research_version !== window.ROADLENS_RESEARCH?.research_version) throw new Error('Research versions differ. Rebuild the research snapshot and reload.');
        return data;
      }).catch(error => { researchPromise = null; throw error; });
      return researchPromise;
    }
    const f4 = value => Number(value).toFixed(4);
    function severityEvidenceHtml(data) {
      const sev = data.severity, selected = sev.test[sev.selected_model];
      return `<p>Research version: ${esc(data.research_version)}. ${esc(sev.source)}. <a href="${esc(sev.source_url)}" target="_blank" rel="noopener">Official source and data guide</a>.</p>
        <p>${esc(sev.license)} Training ${sev.split.training.year}: ${fmt(sev.split.training.rows)} collisions; validation ${sev.split.validation.year}: ${fmt(sev.split.validation.rows)}; test ${sev.split.test.year}: ${fmt(sev.split.test.rows)}.</p>
        <p>${esc(sev.selection_rule)} ${esc(sev.class_weighting)} Scores are uncalibrated after class weighting. No individual predictions or severity What-If calculations are enabled.</p>
        <h3>Model comparison (macro-F1, not accuracy)</h3><div class="table-wrap" tabindex="0" role="region" aria-label="Severity model metrics"><table><thead><tr><th>Model</th><th>Validation macro-F1</th><th>Test macro-F1</th><th>Fatal recall</th><th>Serious recall</th><th>Slight recall</th></tr></thead><tbody>${Object.entries(sev.test).map(([name, row]) => `<tr><td>${esc(name)}${name === sev.selected_model ? ' (selected on validation)' : ''}</td><td>${f4(sev.validation[name].macro_f1)}</td><td>${f4(row.macro_f1)}</td>${sev.class_order.map(label => `<td>${f4(row.per_class[label].recall)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
        <h3>Selected model: ${esc(sev.selected_model)}</h3><div class="table-wrap" tabindex="0" role="region" aria-label="Severity class precision and recall"><table><thead><tr><th>Class</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead><tbody>${Object.entries(selected.per_class).map(([label, row]) => `<tr><td>${esc(label)}</td><td>${f4(row.precision)}</td><td>${f4(row.recall)}</td><td>${f4(row['f1-score'])}</td><td>${fmt(row.support)}</td></tr>`).join('')}</tbody></table></div>
        <h3>Confusion matrix: observed rows, predicted columns</h3><div class="table-wrap" tabindex="0" role="region" aria-label="Severity confusion matrix"><table><thead><tr><th>Observed / predicted</th>${sev.class_order.map(label => `<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${selected.confusion_matrix.map((row, i) => `<tr><th scope="row">${esc(sev.class_order[i])}</th>${row.map(value => `<td>${fmt(value)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
        <h3>Explainability: validation permutation importance</h3><p>${esc(data.severity_explanations.limitations)}</p><div class="table-wrap" tabindex="0" role="region" aria-label="Research feature importance"><table><thead><tr><th>Feature</th><th>Mean decrease in macro-F1</th><th>Repeat standard deviation</th></tr></thead><tbody>${data.severity_explanations.features.map(row => `<tr><td>${esc(row.feature)}</td><td>${f4(row.mean_decrease_macro_f1)}</td><td>${f4(row.repeat_std)}</td></tr>`).join('')}</tbody></table></div>
        <h3>Count forecasting remains separate</h3><p>The new lag-engineering experiment selected ${esc(data.forecast.selected_by_validation)} on 2023 validation, but its 2024 test MAE is ${esc(data.forecast.test[data.forecast.selected_by_validation].MAE)}, versus ${esc(data.forecast.test['naive-last-year'].MAE)} for the baseline. The active count model remains naive-last-year.</p>
        <h3>Data intelligence limitations</h3><p>${esc(data.intelligence.population_rates)} ${esc(data.intelligence.karnataka_weather_analysis)}</p><p>GB recorded weather/severity association (2023 reported injury collisions): Cramer's V ${f4(data.intelligence.cramers_v)}. ${esc(data.intelligence.interpretation)}</p>
        <ul class="findings">${sev.limitations.map(note => `<li>${esc(note)}</li>`).join('')}</ul>`;
    }
    async function initSeverity() {
      const host = document.getElementById('severityResearch');
      host.innerHTML = '<p role="status">Loading verified evaluation...</p>';
      try { host.innerHTML = severityEvidenceHtml(await loadResearch()); }
      catch (error) { host.innerHTML = `<p role="alert">${esc(error.message)}</p>`; }
    }
    async function labResearch() {
      const host = document.getElementById('labResearch');
      try {
        const data = await loadResearch(), sev = data.severity, metrics = sev.test[sev.selected_model];
        host.innerHTML = `<div class="card-head"><h3>Separate severity research: Great Britain</h3></div><p>${esc(sev.selected_model)} test macro-F1 ${f4(metrics.macro_f1)}. Prediction serving is disabled: fatal precision ${(metrics.per_class.Fatal.precision * 100).toFixed(2)}%, serious recall ${(metrics.per_class.Serious.recall * 100).toFixed(2)}%, and no Karnataka validation. See Severity Research for all models and confusion matrices.</p>`;
      } catch (error) { host.innerHTML = `<p role="alert">Research evidence unavailable: ${esc(error.message)}</p>`; }
    }

    /* ---------------- District Comparison ---------------- */
    let cmpReady = false;
    function renderCompare() {
      const A = unitMap[document.getElementById('cmpA').value], B = unitMap[document.getElementById('cmpB').value];
      const out = document.getElementById('compareOut');
      if (!A || !B) return;
      if (A.unit === B.unit) {
        out.innerHTML = '<div class="callout warn" role="status">Choose two different districts or units to see a comparison.</div>';
        return;
      }
      const rows = [
        ['Recorded crashes 2024', d => fmt(d.crashes2024), d => d.crashes2024, false],
        ['Crashes change vs 2023', d => chgTxt(d), null, false],
        ['Fatal crashes 2024', d => fmt(d.fatal2024), d => d.fatal2024, false],
        ['People killed 2024', d => fmt(d.killed2024), d => d.killed2024, false],
        ['People injured 2024', d => fmt(d.injured2024), d => d.injured2024, false],
        ['Risk score (2024 backtest)', d => d.risk.toFixed(2) + ' · ' + d.band, d => d.risk, true],
        ['Rank by risk (of 38)', d => '#' + d.rankRisk, null, false],
        ['Rank by crashes 2024 (of 38)', d => '#' + d.rankCrashes, null, false],
        ['2024 backtest (model)', d => fmt(d.predicted2024), d => d.predicted2024, false],
        ['Forecast 2025 (preferred: same as 2024)', d => fmt(d.predicted2025), d => d.predicted2025, false],
        ['Lasso research forecast 2025', d => fmt(d.predicted2025Lasso), d => d.predicted2025Lasso, false],
        ['Top cause, 2024', d => esc(topFactor(d, 'cause').label) + ' ' + topFactor(d, 'cause').share + '%', null, false],
        ['Top junction, 2024', d => esc(topFactor(d, 'junction').label) + ' ' + topFactor(d, 'junction').share + '%', null, false],
        ['Main vehicle, 2024', d => esc(topFactor(d, 'vehicle').label) + ' ' + topFactor(d, 'vehicle').share + '%', null, false]
      ];
      const maxV = Math.max(A.crashes2024, B.crashes2024, 1);
      const body = rows.map(([label, txt, val, isRisk]) => {
        let diff = '—';
        if (val) {
          const dv = val(A) - val(B);
          diff = isRisk ? (dv > 0 ? '+' : '') + dv.toFixed(2) : (dv > 0 ? '+' : '') + fmt(dv);
        }
        return `<tr><td>${label}</td><td class="num">${txt(A)}</td><td class="num">${txt(B)}</td><td class="num">${diff}</td></tr>`;
      }).join('');
      const bars = `<div class="cmp-bars">
        <div class="cmp-bar-row"><span class="cmp-name">${esc(A.unit)}</span><div class="cmp-track"><i style="width:${(A.crashes2024 / maxV * 100).toFixed(1)}%"></i></div><b>${fmt(A.crashes2024)}</b></div>
        <div class="cmp-bar-row"><span class="cmp-name">${esc(B.unit)}</span><div class="cmp-track b"><i style="width:${(B.crashes2024 / maxV * 100).toFixed(1)}%"></i></div><b>${fmt(B.crashes2024)}</b></div>
      </div>`;
      out.innerHTML = bars + `<div class="table-wrap" role="region" aria-label="District comparison results" tabindex="0"><table class="data-table cmp-table"><thead><tr><th>Metric</th><th class="num">${esc(A.unit)}</th><th class="num">${esc(B.unit)}</th><th class="num">A − B</th></tr></thead><tbody>${body}</tbody></table></div>
        <div class="dp-note">Recorded crashes, fatal crashes, killed and injured are observed 2024 totals (${SRC_TOTALS}). Risk and the 2024 backtest come from the Lasso model. ${forecastNote()} ${FRESH}. No population adjustment: the data has no population counts, so these are counts, not rates.</div>`;
    }
    function initCompare() {
      if (cmpReady) return;
      cmpReady = true;
      const units = D.districts.slice().sort((a, b) => a.unit.localeCompare(b.unit));
      const opts = units.map(d => `<option value="${esc(d.unit)}">${esc(d.unit)}</option>`).join('');
      const a = document.getElementById('cmpA'), b = document.getElementById('cmpB');
      a.innerHTML = opts; b.innerHTML = opts;
      a.value = api.selectedUnit();
      b.value = unitMap['Tumakuru'] ? 'Tumakuru' : units[0].unit;
      a.addEventListener('change', renderCompare);
      b.addEventListener('change', renderCompare);
      renderCompare();
      const head = '<thead><tr><th class="num">#</th><th>District / unit</th><th class="num">Crashes 2024</th><th class="num">Fatal 2024</th><th class="num">Killed 2024</th><th class="num">Risk</th><th>Band</th></tr></thead>';
      const row = (d, i) => `<tr><td class="num">${i}</td><td>${esc(d.unit)}</td><td class="num">${fmt(d.crashes2024)}</td><td class="num">${fmt(d.fatal2024)}</td><td class="num">${fmt(d.killed2024)}</td><td class="num">${d.risk.toFixed(2)}</td><td>${bandTag(d.band)}</td></tr>`;
      const list = byCrash();
      const top = list.slice(0, 10).map((d, i) => row(d, i + 1)).join('');
      const bottom = list.slice(-10).reverse().map((d, i) => row(d, 29 + i)).join('');
      document.getElementById('compareRank').innerHTML = `<div class="cmp-rank">
        <div><h4>Top 10 by crashes</h4><div class="table-wrap"><table class="data-table">${head}<tbody>${top}</tbody></table></div></div>
        <div><h4>Bottom 10 by crashes</h4><div class="table-wrap"><table class="data-table">${head}<tbody>${bottom}</tbody></table></div></div>
      </div><div class="dp-note">${SRC_TOTALS}. Risk is the percentile rank of the 2024 backtest predictions. ${FRESH}.</div>`;
    }

    /* ---------------- Risk & Hotspots ---------------- */
    function renderRisk() {
      const hs = D.hotspots.slice().sort((a, b) => b.risk - a.risk);
      document.getElementById('hotspotList').innerHTML = hs.map((h, i) =>
        `<button type="button" class="hotspot-row" data-open-poly="${esc(h.name)}"><span class="hs-rank">${i + 1}</span><span class="hs-name"><b>${esc(h.name)}</b><small>${esc(h.units.join(' + '))}</small></span><span class="hs-val"><b>${h.risk.toFixed(2)}</b><small>${fmt(h.crashes2024)} crashes</small></span></button>`).join('');
      const rows = D.districts.slice().sort((a, b) => b.risk - a.risk);
      const head = '<thead><tr><th class="num">#</th><th>District / unit</th><th class="num">Risk</th><th>Band</th><th class="num">2024 backtest</th><th class="num">Actual 2024</th><th class="num">Forecast 2025 (preferred)</th><th class="num">Lasso 2025</th><th></th></tr></thead>';
      document.getElementById('riskTable').innerHTML = head + '<tbody>' + rows.map((d, i) =>
        `<tr><td class="num">${i + 1}</td><td>${esc(d.unit)}</td><td class="num">${d.risk.toFixed(2)}</td><td>${bandTag(d.band)}</td><td class="num">${fmt(d.predicted2024)}</td><td class="num">${fmt(d.crashes2024)}</td><td class="num">${fmt(d.predicted2025)}</td><td class="num">${fmt(d.predicted2025Lasso)}</td><td><button class="btn small" type="button" data-open-unit="${esc(d.unit)}">Show on map</button></td></tr>`).join('') + '</tbody><tfoot><tr><td colspan="8" class="muted small">' + FRESH + '. Preferred forecast = previous-year baseline (same as 2024); Lasso forecast = research model applied to 2024 totals.</td></tr></tfoot>';
    }

    /* ---------------- Explainable AI ---------------- */
    let xaiReady = false;
    function xaiLocal(unit, server, prediction) {
      const d = prediction ? { ...unitMap[unit], predicted2024: prediction.backtest_2024,
        crashes2024: prediction.recorded_2024, predicted2025: prediction.forecast_2025_preferred,
        predicted2025Lasso: prediction.forecast_2025_lasso } : unitMap[unit];
      if (!d) return '';
      const features = D.model.explain.features;
      const r = server ? {
        e: { features, coef: features.map(f => server.coefficients[f]), intercept: server.intercept },
        contrib: features.map(f => server.contributions.find(row => row.feature === f).contribution), full: server.prediction
      } : contribOf({ crashes: d.crashes2023, killed: d.killed2023, injured: d.injured2023, fatal: d.fatal2023, nonfatal: d.nonfatal2023 });
      const kept = r.e.features.filter((f, j) => Math.abs(r.e.coef[j]) > 0.0001);
      return `<div class="dp-card xai-card">
        <div class="card-head" style="margin-bottom:8px"><h3>${esc(d.unit)} · 2023 inputs, 2024 target</h3><span class="chip teal">Lasso decomposition</span></div>
        <div class="xai-formula">Start from the average district (<b>${fmt(r.e.intercept)}</b> crashes) and add the push of each input:</div>
        ${contribRowsHtml(r.contrib)}
        <div class="xai-total"><span>Full-model prediction</span><b>${fmt(r.full)} crashes</b></div>
        <div class="pr-grid">
          <div class="pr-box"><b>${fmt(d.predicted2024)}</b><span>2024 backtest (leave-one-out)</span></div>
          <div class="pr-box"><b>${fmt(d.crashes2024)}</b><span>Actual 2024</span></div>
          <div class="pr-box"><b>${fmt(d.predicted2025)}</b><span>Forecast 2025 (preferred: same as 2024)</span></div>
        </div>
        <div class="dp-note">Provenance: model ${esc(MODEL_VER)}, trained on 38 units (${r.e.features.length} inputs from 2023, target 2024). Kept inputs: ${kept.join(', ')}; the other ${r.e.features.length - kept.length} have coefficient 0 and are shown as “no effect”. The 2024 backtest number comes from the leave-one-out model, so it can differ slightly from the full-model prediction here. The full-model prediction on 2024 inputs (this unit: ${fmt(d.predicted2025Lasso)} crashes) is the Lasso research forecast for 2025; the preferred 2025 forecast is the previous-year baseline. ${FRESH}. Association, not proof of cause.</div>
      </div>`;
    }
    function initXai() {
      if (xaiReady) return;
      xaiReady = true;
      const e = D.model.explain;
      const t = D.model.train || {};
      const v = document.getElementById('xaiVersion');
      if (v) v.textContent = 'Model ' + MODEL_VER;
      const rows = e.features.map((f, j) => {
        const c = e.coef[j], zero = Math.abs(c) < 0.0001;
        return `<tr><td><b>${FEAT_LABELS[j]}</b><br><span class="protected">${esc(f)}</span></td><td class="num">${zero ? '0' : Number(c).toFixed(2)}</td><td>${zero ? '<span class="tag low">unused</span>' : (c > 0 ? '<span class="tag medium">raises prediction</span>' : '<span class="tag low">lowers prediction</span>')}</td></tr>`;
      }).join('');
      document.getElementById('xaiGlobal').innerHTML = `
        <div class="perf-grid">
          <div class="perf-box"><b>${fmt(e.intercept)}</b><span>Intercept (average district)</span></div>
          <div class="perf-box"><b>${e.features.filter((f, j) => Math.abs(e.coef[j]) > 0.0001).length} of ${e.features.length}</b><span>Inputs kept by Lasso</span></div>
          <div class="perf-box"><b>${D.model.alpha !== undefined ? D.model.alpha : '—'}</b><span>Lasso alpha (CV picked)</span></div>
          <div class="perf-box"><b>${t.units || 38}</b><span>Units in training</span></div>
        </div>
        <div class="table-wrap"><table class="data-table"><thead><tr><th>Input (previous-year total)</th><th class="num">Coefficient</th><th>Effect</th></tr></thead><tbody>${rows}</tbody></table></div>
        <div class="dp-note">Coefficients act on inputs scaled by mean and spread (StandardScaler). Exact formula: prediction = ${Number(e.intercept).toFixed(2)} + Σ coefficient × (input − mean) ÷ scale. Because only total crashes has a weight, the model is close to a scaled copy of last year's crashes. Model: ${esc(t.pipeline || 'StandardScaler → LassoCV(cv=5)')}, seed ${t.seed || 42}.</div>`;
      const sel = document.getElementById('xaiSelect');
      sel.innerHTML = byCrash().map(d => `<option value="${esc(d.unit)}">${esc(d.unit)}</option>`).join('');
      sel.value = api.selectedUnit();
      let request = 0;
      async function render() {
        const out = document.getElementById('xaiOut'), unit = sel.value, id = ++request;
        if (!api.server) { out.innerHTML = xaiLocal(unit); return; }
        out.innerHTML = '<p class="muted" role="status">Loading explanation…</p>';
        try {
          const [explanation, prediction] = await Promise.all([
            api.server.product('POST', '/api/explain', { unit }), api.server.product('POST', '/api/predict', { unit })
          ]);
          if (id === request) out.innerHTML = xaiLocal(unit, explanation, prediction);
        } catch (error) {
          if (id !== request) return;
          out.innerHTML = `<p class="callout warn" role="alert">${esc(error.message)}</p><button class="btn small" type="button">Retry explanation</button>`;
          out.querySelector('button').onclick = render;
        }
      }
      sel.addEventListener('change', render);
      render();
    }

    /* ---------------- What-If Simulator ---------------- */
    let wiReady = false;
    const WI_FIELDS = [['wiCrashes', 'crashes', 'total_crashes'], ['wiKilled', 'killed', 'killed'], ['wiInjured', 'injured', 'injured'], ['wiFatal', 'fatal', 'fatal_crashes'], ['wiNonfatal', 'nonfatal', 'non_fatal_crashes']];
    const WI_LABELS = { crashes: 'Total crashes', killed: 'People killed', injured: 'People injured', fatal: 'Fatal crashes', nonfatal: 'Non-fatal crashes' };
    const WI_KEYS = ['crashes', 'killed', 'injured', 'fatal', 'nonfatal'];
    const WI_MAX = 10000000;
    function wiValidate() {
      const errors = [], warnings = [], v = {};
      WI_FIELDS.forEach(([id, key]) => {
        const el = document.getElementById(id);
        const raw = String(el && el.value !== undefined ? el.value : '').trim();
        if (raw === '') { errors.push(WI_LABELS[key] + ': required'); return; }
        const n = Number(raw);
        if (!isFinite(n)) { errors.push(WI_LABELS[key] + ': must be a finite number'); return; }
        if (!Number.isInteger(n)) { errors.push(WI_LABELS[key] + ': must be a whole number'); return; }
        if (n < 0) { errors.push(WI_LABELS[key] + ': must be 0 or more'); return; }
        if (n > WI_MAX) { errors.push(WI_LABELS[key] + ': unrealistically large'); return; }
        v[key] = n;
      });
      if (!errors.length && v.fatal + v.nonfatal !== v.crashes) {
        errors.push('Fatal + non-fatal (' + fmt(v.fatal + v.nonfatal) + ') must equal total crashes (' + fmt(v.crashes) + ').');
      }
      if (!errors.length) {
        const rng = D.model.inputRange || {};
        WI_FIELDS.forEach(([id, key, apiKey]) => {
          const r = rng[apiKey];
          if (!r) return;
          if (v[key] > r.max) warnings.push(WI_LABELS[key] + ' (' + fmt(v[key]) + ') is above the highest 2023 training value (' + fmt(r.max) + ').');
          else if (v[key] < r.min) warnings.push(WI_LABELS[key] + ' (' + fmt(v[key]) + ') is below the lowest 2023 training value (' + fmt(r.min) + ').');
        });
      }
      return { v, errors, warnings };
    }
    function wiFill() {
      const d = unitMap[document.getElementById('whatifUnit').value];
      if (!d) return;
      document.getElementById('wiCrashes').value = d.crashes2024;
      document.getElementById('wiKilled').value = d.killed2024;
      document.getElementById('wiInjured').value = d.injured2024;
      document.getElementById('wiFatal').value = d.fatal2024;
      document.getElementById('wiNonfatal').value = d.nonfatal2024;
      wiRender();
    }
    let wiTimer, wiRequest = 0;
    function wiRender() {
      clearTimeout(wiTimer);
      const request = ++wiRequest;
      const d = unitMap[document.getElementById('whatifUnit').value];
      const out = document.getElementById('whatifOut');
      if (!d || !out) return;
      const chk = wiValidate();
      const sumBad = chk.errors.some(e => e.indexOf('Fatal + non-fatal') === 0);
      WI_FIELDS.forEach(([id, key]) => {
        const el = document.getElementById(id);
        const fieldBad = chk.errors.some(e => e.indexOf(WI_LABELS[key] + ':') === 0);
        // A total-mismatch error highlights only the three counts that must add up.
        const bad = fieldBad || (sumBad && (key === 'crashes' || key === 'fatal' || key === 'nonfatal'));
        if (el) el.classList.toggle('wi-invalid', bad);
      });
      if (chk.errors.length) {
        out.innerHTML = '<div class="callout warn" role="alert"><b>Scenario not calculated.</b> Fix these inputs first:<ul class="findings" style="margin-top:6px">' + chk.errors.map(e => '<li>' + esc(e) + '</li>').join('') + '</ul></div>';
        return;
      }
      if (!api.server) { wiShow(d, chk, out); return; }
      out.innerHTML = '<p class="muted" role="status">Calculating scenario…</p>';
      wiTimer = setTimeout(async () => {
        try {
          const inputs = Object.fromEntries(WI_FIELDS.map(([, key, field]) => [field, chk.v[key]]));
          const result = await api.server.product('POST', '/api/simulate', { unit: d.unit, inputs });
          if (request === wiRequest) wiShow(d, chk, out, result);
        } catch (error) {
          if (request !== wiRequest) return;
          out.innerHTML = `<p class="callout warn" role="alert">${esc(error.message)}</p><button class="btn small" type="button">Retry scenario</button>`;
          out.querySelector('button').onclick = wiRender;
        }
      }, 180);
    }
    function wiShow(d, chk, out, result) {
      const v = chk.v;
      const base = result ? Object.fromEntries(WI_FIELDS.map(([, key, field]) => [key, result.reference.inputs[field]]))
        : { crashes: d.crashes2024, killed: d.killed2024, injured: d.injured2024, fatal: d.fatal2024, nonfatal: d.nonfatal2024 };
      const p0 = result ? { full: result.reference.prediction } : contribOf(base);
      const p1 = result ? { full: result.scenario_prediction, e: { intercept: result.intercept },
        contrib: WI_FIELDS.map(([, , field]) => result.contributions.find(row => row.feature === field).contribution) } : contribOf(v);
      const delta = p1.full - p0.full;
      const pct = p0.full ? delta / p0.full * 100 : 0;
      const changed = [];
      WI_KEYS.forEach(k => {
        if (v[k] !== base[k]) changed.push(WI_LABELS[k] + ': ' + fmt(base[k]) + ' → ' + fmt(v[k]));
      });
      const notes = [];
      notes.push('Reference inputs are the recorded 2024 totals. The original Lasso prediction for this unit is ' + fmt(p0.full) + ' crashes (Lasso research forecast for 2025). The preferred 2025 forecast is the previous-year baseline: ' + fmt(result?.reference.preferred_forecast ?? d.predicted2025) + ' crashes (same as 2024).');
      if (changed.length && v.crashes === base.crashes) notes.push('Only inputs with zero model weight were changed, so the prediction does not move.');
      const warnings = result?.warnings ?? chk.warnings;
      const warnHtml = warnings.length ? '<div class="callout warn"><b>Outside the training range.</b> The model uses 2023 training inputs from 38 units. These scenario inputs require extrapolation.<ul class="findings" style="margin-top:6px">' + warnings.map(w => '<li>' + esc(w) + '</li>').join('') + '</ul></div>' : '';
      out.innerHTML = `
        <div class="pr-grid">
          <div class="pr-box"><b>${fmt(p0.full)}</b><span>Original Lasso prediction (2024 inputs)</span></div>
          <div class="pr-box"><b>${fmt(p1.full)}</b><span>Scenario prediction (Lasso)</span></div>
          <div class="pr-box ${delta > 0 ? 'bad' : delta < 0 ? 'good' : ''}"><b>${delta > 0 ? '+' : delta < 0 ? '−' : ''}${fmt(Math.abs(delta))}</b><span>Change (${delta > 0 ? '+' : ''}${pct.toFixed(1)}%)</span></div>
        </div>
        ${warnHtml}
        <div class="dp-note">Changed inputs: ${changed.length ? esc(changed.join('; ')) : 'none yet — edit an input on the left'}.</div>
        <div class="dp-card xai-card" style="margin-top:10px">
          <div class="card-head" style="margin-bottom:8px"><h3>Feature contributions, scenario</h3><span class="chip teal">${esc(MODEL_VER)}</span></div>
          <div class="xai-formula">Intercept <b>${fmt(p1.e.intercept)}</b> + pushes below = scenario prediction <b>${fmt(p1.full)}</b>.</div>
          ${contribRowsHtml(p1.contrib, WI_FIELDS.map(([, key]) => WI_LABELS[key]))}
        </div>
        <ul class="findings" style="margin-top:10px">${notes.map(n => '<li>' + n + '</li>').join('')}</ul>
        <div class="callout warn">Hypothetical scenario analysis only. It shows how this Lasso research model reacts to different inputs. It is not the preferred forecast, not a calibrated prediction interval, not a causal model, and not a guarantee of future road safety. The model was fitted on only 38 districts and one year step. ${FRESH}.</div>`;
    }
    function initWhatif() {
      if (wiReady) return;
      wiReady = true;
      document.getElementById('wiVersion').textContent = MODEL_VER;
      const sel = document.getElementById('whatifUnit');
      sel.innerHTML = byCrash().map(d => `<option value="${esc(d.unit)}">${esc(d.unit)}</option>`).join('');
      sel.value = api.selectedUnit();
      sel.addEventListener('change', wiFill);
      WI_FIELDS.forEach(([id]) => document.getElementById(id).addEventListener('input', wiRender));
      document.getElementById('wiReset').addEventListener('click', wiFill);
      wiFill();
    }

    /* ---------------- ML Intelligence Lab ---------------- */
    let labReady = false;
    function initLab() {
      labResearch();
      if (labReady) return;
      labReady = true;
      const m = D.model, t = m.train || {}, b = m.baseline;
      document.getElementById('labTop').innerHTML = `
        <div class="two-col">
          <div class="card">
            <div class="card-head"><h3>Training data and setup</h3><span class="chip teal">${esc(MODEL_VER)}</span></div>
            <ul class="findings">
              <li><b>Task:</b> predict next-year total crashes for one district/unit (count forecasting, not severity or crash probability).</li>
              <li><b>Training pairs:</b> ${t.units || 38} units, input year ${t.featureYear || 2023}, target year ${t.targetYear || 2024}.</li>
              <li><b>Chronological test:</b> expanding-window rolling origin (test years 2022, 2023, 2024). Inputs: total crashes and people killed, the only columns present in every year. No trained model beats the previous-year baseline there either, so the <b>preferred forecast is the baseline</b> (next year = last recorded year).</li>
              <li><b>Inputs (${t.features || 5}):</b> last-year total crashes, killed, injured, fatal crashes, non-fatal crashes.</li>
              <li><b>Pipeline:</b> ${esc(t.pipeline || 'StandardScaler → LassoCV(cv=5, random_state=42)')}, alpha ${m.alpha !== undefined ? m.alpha : '—'}, seed ${t.seed || 42}.</li>
              <li><b>Validation:</b> ${esc(m.eval || 'leave-one-out across 38 units')}. Scaling and feature selection fit inside each fold, so no leakage. This is a cross-sectional test, not proof of future performance; the chronological test below is the closer check.</li>
              <li><b>Promotion rule:</b> a trained model replaces the active model only after it beats the current one in evaluation. It is never swapped automatically.</li>
            </ul>
          </div>
          <div class="card">
            <div class="card-head"><h3>Deployed model vs baseline</h3><span class="chip">Leave-one-out, 2024</span></div>
            <div class="table-wrap"><table class="data-table">
              <thead><tr><th>Metric</th><th class="num">Lasso (deployed)</th><th class="num">Baseline: same as last year</th><th>Better</th></tr></thead>
              <tbody>
                <tr><td>MAE (crashes)</td><td class="num">${m.mae}</td><td class="num">${b.mae}</td><td>${b.mae < m.mae ? 'Baseline' : 'Lasso'}</td></tr>
                <tr><td>RMSE (crashes)</td><td class="num">${m.rmse}</td><td class="num">${b.rmse}</td><td>${b.rmse < m.rmse ? 'Baseline' : 'Lasso'}</td></tr>
                <tr><td>R²</td><td class="num">${m.r2.toFixed(2)}</td><td class="num">${b.r2.toFixed(2)}</td><td>${b.r2 > m.r2 ? 'Baseline' : 'Lasso'}</td></tr>
                <tr><td>Median error %</td><td class="num">${m.medape}%</td><td class="num">${b.medape}%</td><td>${b.medape < m.medape ? 'Baseline' : 'Lasso'}</td></tr>
              </tbody>
            </table></div>
            <div class="callout warn">The baseline has the lowest error on every metric. RoadLens keeps the Lasso model as the best trained model (used for explanations and the What-If Simulator) and says clearly that it does not beat the naive rule. R² is not accuracy: it is high mostly because Bengaluru is very large.</div>
          </div>
        </div>`;
      /* actual vs predicted scatter */
      const W = 430, H = 330, L = 46, R = 14, T = 14, B = 34, maxV = 5400;
      const sx = v => L + v / maxV * (W - L - R);
      const sy = v => H - B - v / maxV * (H - T - B);
      const pts = D.districts.map(d => {
        const a = d.crashes2024, p = d.predicted2024;
        return `<circle cx="${sx(a).toFixed(1)}" cy="${sy(p).toFixed(1)}" r="4" fill="#2fe0c4" fill-opacity=".55" stroke="#2fe0c4" stroke-width="1.2"><title>${esc(d.unit)}: actual ${fmt(a)}, predicted ${fmt(p)}</title></circle>`;
      }).join('');
      let grid = '';
      [0, 1000, 2000, 3000, 4000, 5000].forEach(v => {
        grid += `<line x1="${L}" y1="${sy(v)}" x2="${W - R}" y2="${sy(v)}" stroke="#2e2e2e" stroke-width="1"/><text x="${L - 7}" y="${sy(v) + 4}" text-anchor="end" fill="#9a9a9a" font-size="10">${v / 1000}k</text>`;
        grid += `<text x="${sx(v)}" y="${H - 14}" text-anchor="middle" fill="#9a9a9a" font-size="10">${v / 1000}k</text>`;
      });
      document.getElementById('labScatter').innerHTML = `<svg viewBox="0 0 ${W} ${H}" class="lab-svg" role="img" aria-label="Actual 2024 crashes against backtest predicted crashes for 38 units">
        ${grid}
        <line x1="${sx(0)}" y1="${sy(0)}" x2="${sx(maxV)}" y2="${sy(maxV)}" stroke="#8a8a8a" stroke-width="1.2" stroke-dasharray="5 4"/>
        ${pts}
        <text x="${(L + W - R) / 2}" y="${H - 2}" text-anchor="middle" fill="#bdbdbd" font-size="10.5">Actual crashes, 2024</text>
        <text x="12" y="${(T + H - B) / 2}" text-anchor="middle" fill="#bdbdbd" font-size="10.5" transform="rotate(-90 12 ${(T + H - B) / 2})">Predicted (backtest)</text>
      </svg><div class="dp-note">Dashed line = perfect prediction. Points near the line are close. Most points sit near zero because Bengaluru City (4,769 crashes) and Tumakuru (2,638) are much larger than the rest. Source: ${SRC_TOTALS}.</div>`;
      /* error summary */
      const res = D.districts.map(d => ({ unit: d.unit, actual: d.crashes2024, pred: d.predicted2024, err: d.predicted2024 - d.crashes2024 }));
      const abs = res.map(r => Math.abs(r.err));
      const meanErr = res.reduce((s, r) => s + r.err, 0) / res.length;
      const mae = abs.reduce((s, v) => s + v, 0) / abs.length;
      const rmse = Math.sqrt(res.reduce((s, r) => s + r.err * r.err, 0) / res.length);
      const sortedAbs = abs.slice().sort((a, b) => a - b);
      const med = median(sortedAbs);
      const worst = res.slice().sort((a, b) => Math.abs(b.err) - Math.abs(a.err))[0];
      const within = res.filter(r => Math.abs(r.err) <= m.rmse).length;
      const bins = [['Below 0 (under-predicted)', r => r.err < 0], ['0 to 50 (over-predicted)', r => r.err >= 0 && r.err < 50], ['50 to 100 (over-predicted)', r => r.err >= 50 && r.err < 100], ['100 to 250 (over-predicted)', r => r.err >= 100 && r.err < 250], ['250 and above (over-predicted)', r => r.err >= 250]];
      const binHtml = bins.map(([label, fn]) => {
        const n = res.filter(fn).length;
        return `<div class="split-row"><span>${label}</span><b>${n} unit${n === 1 ? '' : 's'}</b><div class="track"><i style="width:${Math.max(n ? 4 : 0, n / res.length * 100 * 2)}%"></i></div></div>`;
      }).join('');
      document.getElementById('labErrors').innerHTML = `
        <div class="perf-grid">
          <div class="perf-box"><b>${meanErr > 0 ? '+' : ''}${meanErr.toFixed(1)}</b><span>Mean error (bias)</span></div>
          <div class="perf-box"><b>${mae.toFixed(1)}</b><span>MAE</span></div>
          <div class="perf-box"><b>${rmse.toFixed(1)}</b><span>RMSE</span></div>
          <div class="perf-box"><b>${med.toFixed(1)}</b><span>Median absolute error</span></div>
        </div>
        <div class="dp-note">Error = predicted − actual. Negative error means under-prediction (predicted lower than actual); positive error means over-prediction. ${within} of ${res.length} units fall inside ±${m.rmse} (a descriptive RMSE error band, not a confidence interval). Median absolute error uses the standard median (average of the two middle values when the count is even). Largest error: ${esc(worst.unit)} (${worst.err > 0 ? '+' : ''}${fmt(worst.err)} crashes: predicted ${fmt(worst.pred)}, actual ${fmt(worst.actual)}).</div>
        <div class="card-head" style="margin:14px 0 8px"><h3 style="font-size:13px">Error distribution (predicted − actual)</h3></div>
        <div class="split-col">${binHtml}</div>`;
      /* all models table */
      const rows = m.comparison;
      const bestTrained = rows.filter(r => !String(r.model).toLowerCase().includes('same as')).reduce((a, r2) => (a && a.MAE <= r2.MAE ? a : r2), null);
      const mHead = '<thead><tr><th>Feature set</th><th>Model</th><th class="num">R²</th><th class="num">MAE</th><th class="num">RMSE</th><th class="num">Median error %</th></tr></thead>';
      const mBody = rows.map(r => {
        const isBase = String(r.model).toLowerCase().includes('same as');
        const isBest = !isBase && bestTrained && r.model === bestTrained.model && r.feature_set === bestTrained.feature_set;
        return `<tr class="${isBase ? 'baseline' : ''}${isBest ? ' best' : ''}"><td>${esc(r.feature_set)}${isBase ? ' <span class="tag low">best result</span>' : isBest ? ' <span class="tag low">best trained</span>' : ''}</td><td>${esc(r.model)}</td><td class="num">${Number(r.R2).toFixed(2)}</td><td class="num">${Number(r.MAE).toFixed(1)}</td><td class="num">${Number(r.RMSE).toFixed(1)}</td><td class="num">${Number(r.median_abs_pct_error).toFixed(1)}</td></tr>`;
      }).join('');
      document.getElementById('labTable').innerHTML = mHead + '<tbody>' + mBody + '</tbody>';
      /* chronological rolling-origin table */
      const ch = m.chronological || { models: [] };
      const chEl = document.getElementById('labChrono');
      if (chEl) {
        const cHead = '<thead><tr><th class="num">#</th><th>Model</th><th class="num">2022 MAE</th><th class="num">2023 MAE</th><th class="num">2024 MAE</th><th class="num">2024 RMSE</th><th class="num">2024 WAPE %</th><th class="num">2024 bias</th></tr></thead>';
        const cBody = ch.models.map((r, i) => {
          const base = r.id === 'naive-last-year';
          const selBest = r.id === ch.selected;
          if (r.MAE === null || r.MAE === undefined) return `<tr><td class="num">—</td><td>${esc(r.model)}</td><td colspan="6" class="muted small">${esc(r.note || 'not available')}</td></tr>`;
          const f = r.folds || {};
          const cell = v => v === null || v === undefined ? '—' : Number(v).toFixed(1);
          return `<tr class="${base ? 'baseline' : ''}${selBest ? ' best' : ''}"><td class="num">${i + 1}</td><td>${esc(r.model)}${base ? ' <span class="tag low">preferred forecast</span>' : ''}</td><td class="num">${cell(f['2022'])}</td><td class="num">${cell(f['2023'])}</td><td class="num">${cell(f['2024'])}</td><td class="num">${r.RMSE === null || r.RMSE === undefined ? '—' : Number(r.RMSE).toFixed(1)}</td><td class="num">${r.WAPE === null || r.WAPE === undefined ? '—' : Number(r.WAPE).toFixed(1)}</td><td class="num">${r.Bias === null || r.Bias === undefined ? '—' : (r.Bias > 0 ? '+' : '') + Number(r.Bias).toFixed(1)}</td></tr>`;
        }).join('');
        chEl.innerHTML = cHead + '<tbody>' + cBody + '</tbody>';
      }
      /* district residuals */
      const rHead = '<thead><tr><th>District / unit</th><th class="num">Actual 2024</th><th class="num">Backtest</th><th class="num">Error (pred − actual)</th><th class="num">Error %</th></tr></thead>';
      const rBody = res.slice().sort((a, b) => Math.abs(b.err) - Math.abs(a.err)).map(r => `<tr><td>${esc(r.unit)}</td><td class="num">${fmt(r.actual)}</td><td class="num">${fmt(r.pred)}</td><td class="num">${r.err > 0 ? '+' : ''}${fmt(r.err)}</td><td class="num">${r.actual ? ((r.err / r.actual * 100) > 0 ? '+' : '') + (r.err / r.actual * 100).toFixed(1) + '%' : '—'}</td></tr>`).join('');
      document.getElementById('labResiduals').innerHTML = rHead + '<tbody>' + rBody + '</tbody>';
    }

    /* ---------------- RoadLens Assistant (deterministic, grounded in D) ---------------- */
    let asstReady = false;
    const SUGGESTED = [
      'Which districts recorded the most accidents?',
      'Compare Udupi and Dakshina Kannada',
      'What are the historical accident trends in Bengaluru?',
      'Explain the model prediction for Mysuru City',
      'Which model performs best?',
      'Give a summary for Tumakuru',
      'What are the limitations of this dataset?',
      'What is the forecast for 2025?'
    ];
    function findUnits(q) {
      let found = [];
      Object.keys(unitMap).sort((a, b) => b.length - a.length).forEach(u => { if (q.includes(u.toLowerCase())) found.push(u); });
      if (!found.length && /\bbengaluru\b|\bbangalore\b/.test(q)) found = ['Bengaluru City'];
      return found;
    }
    function miniTable(head, rows) {
      return `<div class="table-wrap"><table class="data-table asst-table"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }
    function unitSummaryHtml(u) {
      const d = unitMap[u];
      return `<p><b>${esc(d.unit)}</b>, recorded 2024: <b>${fmt(d.crashes2024)}</b> crashes (${chgTxt(d)} vs 2023), ${fmt(d.fatal2024)} fatal crashes, ${fmt(d.killed2024)} people killed, ${fmt(d.injured2024)} people injured. Risk score ${d.risk.toFixed(2)} (${d.band.toLowerCase()} band, rank #${d.rankRisk} of 38).</p>
        <p>Lasso 2024 backtest: ${fmt(d.predicted2024)} crashes. Preferred forecast 2025 (previous-year baseline, untested): ${fmt(d.predicted2025)} crashes. Lasso research forecast 2025 (untested): ${fmt(d.predicted2025Lasso)} crashes. Top 2024 cause: ${esc(topFactor(d, 'cause').label)} (${topFactor(d, 'cause').share}% of the unit's cause rows). Main vehicle: ${esc(topFactor(d, 'vehicle').label)} (${topFactor(d, 'vehicle').share}%).</p>`;
    }
    function asstAnswer(qRaw) {
      const q = qRaw.toLowerCase().trim();
      if (/\b(severity|catboost|xgboost|macro.f1)\b/.test(q)) {
        const sev = window.ROADLENS_RESEARCH?.severity;
        if (!sev) return { html: '<p>Severity research evidence is unavailable.</p>', src: 'No verified snapshot' };
        const metrics = sev.test[sev.selected_model];
        return { html: `<p>Separate Great Britain severity research: ${esc(sev.selected_model)}, 2025 test macro-F1 ${f4(metrics.macro_f1)}. Fatal precision ${(metrics.per_class.Fatal.precision * 100).toFixed(2)}%; serious recall ${(metrics.per_class.Serious.recall * 100).toFixed(2)}%. Prediction is disabled, and this is not validated for Karnataka or a model of accident occurrence.</p>`, src: sev.source };
      }
      const units = findUnits(q);
      if (!q) return { html: '<p>Type a question or pick a suggestion above.</p>', src: '' };
      if (/\b(best model|which model|model perform|model comparison|accuracy|r2|r²|which performs)/.test(q)) {
        const m = D.model, b = m.baseline;
        const ch = (m.chronological && m.chronological.models) || [];
        const cb = ch.find(r => r.id === 'naive-last-year') || {};
        const bestTrainedCh = ch.filter(r => r.id && !['naive-last-year', 'historical-mean', 'unit-linear-trend'].includes(r.id) && r.MAE !== null && r.MAE !== undefined).sort((a, b2) => a.MAE - b2.MAE)[0];
        return { html: `<p>The naive rule <b>"same as last year"</b> performs best: in the 2024 leave-one-out backtest MAE ${b.mae} crashes, RMSE ${b.rmse}, median error ${b.medape}%. The best trained model is <b>Lasso</b> (last-year totals only): MAE ${m.mae}, RMSE ${m.rmse}, median error ${m.medape}%, R² ${m.r2.toFixed(2)}. In the chronological rolling-origin test (test year 2024) the baseline MAE is ${cb.MAE} and the best trained model is ${bestTrainedCh ? esc(bestTrainedCh.model) + ' with MAE ' + bestTrainedCh.MAE : 'not available'}. No trained model beats the baseline, so the preferred forecast is the baseline. R² ${m.r2.toFixed(2)} is not accuracy.</p>`, src: 'Source: ml/reports/MODEL_EVALUATION.md, model_comparison_results.csv, 2024 backtest and chronological test, 38 units.' };
      }
      if (/\bcompare\b|\bversus\b|\bvs\b/.test(q) && units.length >= 2) {
        const A = unitMap[units[0]], B = unitMap[units[1]];
        const rows = [
          ['Recorded crashes 2024', fmt(A.crashes2024), fmt(B.crashes2024)],
          ['Change vs 2023', chgTxt(A), chgTxt(B)],
          ['Fatal crashes 2024', fmt(A.fatal2024), fmt(B.fatal2024)],
          ['People killed 2024', fmt(A.killed2024), fmt(B.killed2024)],
          ['People injured 2024', fmt(A.injured2024), fmt(B.injured2024)],
          ['Risk score', A.risk.toFixed(2) + ' · ' + A.band, B.risk.toFixed(2) + ' · ' + B.band],
          ['2024 backtest', fmt(A.predicted2024), fmt(B.predicted2024)],
          ['Forecast 2025, preferred (untested)', fmt(A.predicted2025), fmt(B.predicted2025)],
          ['Lasso research forecast 2025 (untested)', fmt(A.predicted2025Lasso), fmt(B.predicted2025Lasso)],
          ['Top cause 2024', esc(topFactor(A, 'cause').label) + ' ' + topFactor(A, 'cause').share + '%', esc(topFactor(B, 'cause').label) + ' ' + topFactor(B, 'cause').share + '%']
        ];
        return { html: miniTable(['Metric', esc(A.unit), esc(B.unit)], rows) + '<p>These are counts, not rates: the data has no population figures.</p>', src: SRC_TOTALS + '; model risk, backtest and forecast from the Lasso backtest.' };
      }
      if (/\bexplain\b|\bwhy\b|\bcontribut/.test(q)) {
        const u = units[0] || 'Bengaluru City';
        const d = unitMap[u];
        const r = contribOf({ crashes: d.crashes2023, killed: d.killed2023, injured: d.injured2023, fatal: d.fatal2023, nonfatal: d.nonfatal2023 });
        const kept = r.e.features.filter((f, j) => Math.abs(r.e.coef[j]) > 0.0001);
        return { html: `<p>For <b>${esc(d.unit)}</b>, the full Lasso model (${esc(MODEL_VER)}) starts from the average district prediction of <b>${fmt(r.e.intercept)}</b> crashes and adds the push of last year's inputs. Lasso kept only: ${esc(kept.join(', '))} (coefficient ${Number(r.e.coef[0]).toFixed(2)} on the scaled input). The other four inputs have coefficient 0 and add nothing.</p><p>Full-model prediction for 2024 inputs: <b>${fmt(r.full)}</b> crashes (the Lasso research forecast for 2025). The 2024 leave-one-out backtest was ${fmt(d.predicted2024)} and the preferred forecast for 2025 is ${fmt(d.predicted2025)} (previous-year baseline, same as 2024). The explanation shows the model's arithmetic, not proof of cause.</p>`, src: 'Source: exact linear decomposition of the deployed Lasso model, version ' + MODEL_VER + '.' };
      }
      if (/\bforecast\b|\b2025\b/.test(q)) {
        if (units.length) {
          const d = unitMap[units[0]];
          return { html: `<p>Forecast for <b>${esc(d.unit)}</b> in 2025: <b>${fmt(d.predicted2025)}</b> crashes. That is the preferred forecast (previous-year baseline: same as 2024, when ${fmt(d.crashes2024)} crashes were recorded). The Lasso research model forecast is ${fmt(d.predicted2025Lasso)} crashes. Both are untested: this release has no comparable 2025 district totals.</p>`, src: SRC_TOTALS + '; preferred forecast from ml/ registry; Lasso model ' + MODEL_VER + '.' };
        }
        const f = D.model.forecast2025;
        const L = D.model.forecast2025Lasso || {};
        return { html: `<p>The preferred total forecast for 2025 across 38 units is <b>${fmt(f.total)}</b> crashes (2024 recorded: ${fmt(D.kpis.crashes.value)}). It is the previous-year baseline (same as 2024), kept because no trained model beats it in chronological testing. The Lasso research model forecast is ${fmt(L.total)} crashes. Both are untested: this release has no comparable 2025 district totals.</p>`, src: SRC_TOTALS + '; forecast from ml/ registry (preferred = previous-year baseline); Lasso model ' + MODEL_VER + '.' };
      }
      if (/\bmost\b|\btop\b|\bhighest\b|\blargest\b/.test(q)) {
        const fatal = /fatal|death|killed|kill/.test(q);
        const list = D.districts.slice().sort((a, b) => fatal ? b.killed2024 - a.killed2024 : b.crashes2024 - a.crashes2024).slice(0, 5);
        const rows = list.map((d, i) => [String(i + 1), esc(d.unit), fmt(d.crashes2024), fmt(d.fatal2024), fmt(d.killed2024), d.risk.toFixed(2) + ' · ' + d.band]);
        return { html: `<p>Top 5 units by ${fatal ? 'people killed' : 'recorded crashes'} in 2024:</p>` + miniTable(['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk'], rows), src: SRC_TOTALS + '.' };
      }
      if (/\btrend|\bhistory\b|\bhistorical\b|over time|year by year/.test(q)) {
        if (units.length) {
          const d = unitMap[units[0]];
          const rows = (d.trend || []).map(r => [String(r.year), r.crashes === null ? '—' : fmt(r.crashes), r.killed === null || r.killed === undefined ? '—' : fmt(r.killed)]);
          return { html: `<p>Yearly record for <b>${esc(d.unit)}</b>:</p>` + miniTable(['Year', 'Crashes', 'People killed'], rows) + `<p>2020 was low across Karnataka because of COVID-19 travel limits.${d.trend && d.trend[0].crashes === null ? ' Early years are missing for this unit.' : ''}</p>`, src: SRC_TOTALS + '.' };
        }
        const rows = D.trend.map((r, i) => {
          const prev = i ? D.trend[i - 1].crashes : null;
          const ch = prev ? (r.crashes - prev) / prev * 100 : null;
          return [String(r.year), fmt(r.crashes), r.killed !== null ? fmt(r.killed) : '—', ch === null ? '—' : (ch > 0 ? '+' : '') + ch.toFixed(1) + '%'];
        });
        return { html: '<p>Karnataka district/unit totals, 2020 to 2024:</p>' + miniTable(['Year', 'Crashes', 'People killed', 'Change vs previous year'], rows) + '<p>Crashes peaked in 2023 and slipped 0.9% in 2024. Deaths rose every year.</p>', src: SRC_TOTALS + '.' };
      }
      if (/\brisk\b|hotspot|priority|dangerous/.test(q)) {
        const hs = D.hotspots.slice().sort((a, b) => b.risk - a.risk).slice(0, 6);
        const rows = hs.map((h, i) => [String(i + 1), esc(h.name), h.risk.toFixed(2), fmt(h.crashes2024), fmt(h.predicted)]);
        return { html: '<p>High-risk areas by risk score (percentile of the 2024 backtest predictions, relative to the other units, not a probability):</p>' + miniTable(['#', 'Area', 'Risk', 'Crashes 2024', 'Backtest'], rows) + '<p>Because risk follows district size, large units rank highest.</p>', src: SRC_TOTALS + '; risk from the Lasso 2024 backtest.' };
      }
      if (/\bcoastal\b|\bcoast\b/.test(q)) {
        const names = ['Dakshina Kannada', 'Mangaluru City', 'Udupi', 'Uttara Kannada'];
        const rows = names.filter(n => unitMap[n]).map(n => { const d = unitMap[n]; return [esc(d.unit), fmt(d.crashes2024), fmt(d.killed2024), chgTxt(d)]; });
        return { html: '<p>Coastal Karnataka units, 2024:</p>' + miniTable(['Unit', 'Crashes 2024', 'People killed 2024', 'Change vs 2023'], rows) + '<p>Mangaluru City sits inside Dakshina Kannada district, so do not add it to the district figure without noting this.</p>', src: SRC_TOTALS + '.' };
      }
      if (/\blimit|caveat|weakness|problem|reliab|trust/.test(q)) {
        return { html: '<ul class="findings"><li>Yearly district totals only, no single-crash records.</li><li>No population or vehicle counts, so no rates.</li><li>Only two feature years (2023, 2024) and one forecast step.</li><li>The naive baseline beats every trained model.</li><li>R² 0.98 is not accuracy; Bengaluru is much larger than other units.</li><li>Map uses 2011 boundaries; station and area points are approximate.</li><li>Error range is a descriptive band, not a confidence interval.</li><li>Demo sign-in is browser-only and not secure for public use.</li></ul>', src: 'Source: docs/KNOWN_LIMITATIONS.md and docs/PROJECT_AUDIT.md.' };
      }
      if (/\bsource|dataset|data\b|coverage|where.*from/.test(q)) {
        return { html: `<ul class="findings"><li><b>District/unit totals:</b> ${SRC_TOTALS} (38 units).</li><li><b>Station totals:</b> ${SRC_STATIONS} (44 stations).</li><li><b>Features:</b> ${SRC_FEATURES} (cause, junction, vehicle).</li><li><b>Boundaries:</b> 2011 Census 30-district shapefile.</li><li><b>Points:</b> approximate OpenStreetMap locations.</li></ul>`, src: 'Source: RoadLens datasets in the Dataset Explorer page.' };
      }
      if (units.length === 1) {
        return { html: unitSummaryHtml(units[0]), src: SRC_TOTALS + '; risk and forecast from Lasso model ' + MODEL_VER + '.' };
      }
      return { html: `<p>I did not understand that question. I answer fixed queries over the loaded datasets — no language model is connected, so I will not guess. Try one of these:</p><ul class="findings">${SUGGESTED.slice(0, 6).map(s => `<li>${esc(s)}</li>`).join('')}</ul>`, src: '' };
    }
    function initAssistant() {
      if (asstReady) return;
      asstReady = true;
      const chips=document.getElementById('asstChips'),form=document.getElementById('asstForm'),input=document.getElementById('asstInput'),out=document.getElementById('asstOut');
      const starter=[...SUGGESTED,'Show historical trend for Udupi','Explain Severity Research','What weather information is available?'];
      let showAll=false;
      function renderSuggestions(){chips.innerHTML=starter.slice(0,showAll?starter.length:4).map(q=>`<button type="button" class="asst-chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')+`<button type="button" class="asst-chip asst-more" aria-expanded="${showAll}">${showAll?'Show fewer':'More questions'}</button>`;}
      renderSuggestions();
      let context={},contextUnit,epoch=0,busy=false;
      const turns=[];
      function reset(){epoch++;context={};contextUnit=undefined;turns.length=0;out.innerHTML='<p class="muted small">Conversation cleared. Ask a verified-data question.</p>';busy=false;document.getElementById('asstBtn').disabled=false;document.getElementById('asstExport').disabled=true;}
      document.getElementById('asstClear').addEventListener('click',reset);
      document.getElementById('logoutBtn').addEventListener('click',reset);
      document.getElementById('asstExport').addEventListener('click',()=>{
        const text=turns.map(t=>'Question: '+t.question+'\nAnswer: '+t.answer+'\nSources: '+t.source+'\nPeriod: '+t.period+'\n'+t.uncertainty).join('\n\n');
        downloadBlob(new Blob(['RoadLens analytical conversation\n'+text],{type:'text/plain;charset=utf-8'}),'roadlens-analysis.txt');
      });
      function chart(host,data){
        if(!data?.series?.length)return;
        const region=document.createElement('div');region.className='asst-chart';
        const heading=document.createElement('p');heading.textContent=data.title;region.append(heading);
        const caption=document.createElement('p');caption.className='muted small';caption.setAttribute('aria-live','polite');caption.textContent='Select a point for its exact recorded value. Missing values are unavailable.';
        const maximum=Math.max(1,...data.series.flatMap(series=>series.values).filter(v=>v!==null));
        data.series.forEach(series=>{
          const name=document.createElement('b');name.textContent=series.name;region.append(name);
          const points=document.createElement('div');points.className='asst-chart-points';
          data.labels.forEach((label,index)=>{const value=series.values[index],button=document.createElement('button');button.type='button';button.className='asst-chart-point';button.setAttribute('aria-pressed','false');button.setAttribute('aria-label',series.name+', '+label+': '+(value===null?'unavailable':fmt(value)));
            button.innerHTML=`<span class="asst-chart-bar" style="height:${value===null?0:Math.max(2,value/maximum*90)}px"></span><span>${esc(label)}</span>`;
            button.addEventListener('click',()=>{points.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed','false'));button.setAttribute('aria-pressed','true');caption.textContent=series.name+', '+label+': '+(value===null?'unavailable':fmt(value))+' '+data.unit;});points.append(button);});
          region.append(points);
        });
        region.append(caption);host.append(region);
      }
      async function ask(text){
        const q=String(text||'').trim();if(!q||busy)return;
        busy=true;const generation=epoch,prior=JSON.parse(JSON.stringify(context));document.getElementById('asstBtn').disabled=true;
        out.querySelector('.asst-empty')?.remove();
        const turn=document.createElement('div');turn.className='asst-turn';turn.innerHTML=`<div class="asst-q">${esc(q)}</div><div class="asst-a" role="status">Looking up verified data...</div><div class="asst-src" hidden></div>`;out.append(turn);
        const answer=turn.querySelector('.asst-a'),source=turn.querySelector('.asst-src');
        try{
          let result;
          if(api.server){result=await api.server.post('/api/assistant/query',{question:q,context_unit:contextUnit||api.selectedUnit(),context:prior});}
          else{
            result=window.RoadLensAssistantTools.query(q,prior,D);
            if(!result){const old=asstAnswer(q);const temp=document.createElement('div');temp.innerHTML=old.html;const names=findUnits(q);result={answer:temp.innerText,html:old.html,source:old.src,period:'Bundled verified snapshot',context:{units:names,topic:/compare|versus/.test(q)?'compare':/severity|macro.f1/.test(q)?'severity':'general',year:2024}};
              if(names.length===2&&/compare|versus/.test(q))result.chart={title:'Recorded crashes, 2024',labels:names,series:[{name:'Recorded crashes',values:names.map(n=>unitMap[n].crashes2024)}],unit:'count'};
            }
            result.versions={data_version:META.dataVersion,model_version:MODEL_VER,preferred_forecast:'naive-last-year'};
            result.uncertainty=/severity|macro.f1|catboost|xgboost/.test(q)?'Great Britain research only; severity prediction is disabled.':'Forecasts are untested. Error bands are descriptive, not confidence intervals; counts are not accident probabilities.';
          }
          if(generation!==epoch)return;
          context=result.context||{};contextUnit=result.context_unit||context.units?.[0];
          answer.textContent='';
          if(result.html)answer.innerHTML=result.html;else answer.textContent=result.answer;
          if(result.provider_summary){const generated=document.createElement('section');generated.className='asst-generated';const title=document.createElement('h4');title.textContent='AI-assisted explanation';generated.append(title);const summary=document.createElement('p');summary.textContent=result.provider_summary.summary;generated.append(summary);const explanation=document.createElement('p');explanation.textContent=result.provider_summary.explanation;generated.append(explanation);const note=document.createElement('p');note.className='small muted';note.textContent='Generated from the verified result above; its dataset citation remains the source.';generated.append(note);answer.append(generated);}
          const metadata=document.createElement('p');metadata.className='small muted';metadata.textContent=[/severity|macro.f1|catboost|xgboost/.test(q)?'Great Britain severity research':'Karnataka analytical tools',result.period,result.versions?.research_version||result.versions?.data_version,/severity|macro.f1|catboost|xgboost/.test(q)?'Prediction disabled':result.versions?.preferred_forecast].filter(Boolean).join(' | ');answer.append(metadata);
          const uncertainty=document.createElement('p');uncertainty.className='small';uncertainty.textContent=result.uncertainty||'';answer.append(uncertainty);
          source.hidden=false;source.textContent=result.source||'Verified bundled data';
          if(!api.server && result.source && !['unsupported','clarify'].includes(result.intent))result.citations=[{title:result.source,url:/severity|macro.f1|catboost|xgboost/.test(q)?'https://www.gov.uk/government/statistical-data-sets/road-safety-open-data':/weather|rain/.test(q)?'https://open-meteo.com/':'https://data.opencity.in/dataset/road-accidents-in-karnataka'}];
          if(result.citations?.length)source.textContent='Sources: ';
          (result.citations||[]).forEach(c=>{try{const url=new URL(c.url);if(url.protocol!=='https:'||!['data.opencity.in','www.gov.uk','open-meteo.com','github.com'].includes(url.hostname))return;const link=document.createElement('a');link.href=url.href;link.textContent=' '+c.title;link.target='_blank';link.rel='noopener';source.append(link);}catch(e){}});
          chart(answer,result.chart);
          const next=document.createElement('div');next.className='asst-chips';(result.followups||['Show historical trend for '+(contextUnit||'Udupi'),'Which model performs best?']).forEach(q2=>{const button=document.createElement('button');button.type='button';button.className='asst-chip';button.textContent=q2;button.addEventListener('click',()=>ask(q2));next.append(button);});turn.append(next);
          if(api.server){const pdf=document.createElement('button');pdf.type='button';pdf.className='btn small';pdf.textContent='Download analysis PDF';pdf.addEventListener('click',async()=>{pdf.disabled=true;try{const file=await api.server.assistantPdf({question:q,context:prior,context_unit:contextUnit});downloadBlob(file,'roadlens-analysis.pdf');}catch(error){uncertainty.textContent='Report unavailable: '+error.message;}finally{pdf.disabled=false;}});turn.append(pdf);}
          document.getElementById('asstExport').disabled=false;
          turns.push({question:q,answer:result.answer+(result.provider_summary?'\nAI-assisted explanation: '+result.provider_summary.summary+' '+result.provider_summary.explanation:''),source:result.source,period:result.period,uncertainty:result.uncertainty});
          if(turns.length>20){turns.shift();out.querySelector('.asst-turn')?.remove();}
        }catch(error){if(generation===epoch){answer.textContent='The RoadLens Assistant is unavailable. '+error.message;const retry=document.createElement('button');retry.type='button';retry.className='btn small';retry.textContent='Retry question';retry.addEventListener('click',()=>{turn.remove();ask(q);});answer.append(' ',retry);}}
        finally{if(generation===epoch){busy=false;document.getElementById('asstBtn').disabled=false;out.scrollTop=out.scrollHeight;}}
      }
      chips.addEventListener('click',e=>{const button=e.target.closest('.asst-chip');if(!button)return;if(button.classList.contains('asst-more')){showAll=!showAll;renderSuggestions();}else ask(button.dataset.q);});
      form.addEventListener('submit',e=>{e.preventDefault();const q=input.value;input.value='';ask(q);});
      out.innerHTML='<p class="asst-empty muted small">Ask about verified datasets. Conversation stays in this tab, with at most 20 answers; clearing or signing out removes it.</p>';
    }

    /* ---------------- Dataset Explorer ---------------- */
    let exReady = false;
    const EX_LABELS = { region: 'District / station', zone: 'Zone', year: 'Year', fatal_crashes: 'Fatal crashes', killed: 'People killed', non_fatal_crashes: 'Non-fatal crashes', injured: 'People injured', total_crashes: 'Total crashes', feature_group: 'Feature group', feature_label: 'Category', accidents: 'Crashes', district: 'District / unit', actual_2024_crashes: 'Actual 2024 crashes', pred_baseline_2023: 'Baseline: 2023 = 2024', pred_best_model: 'Lasso backtest 2024', error_best: 'Error (pred − actual)', pred_lasso_forecast_2025: 'Lasso forecast 2025', pred_preferred_forecast_2025: 'Preferred forecast 2025 (same as 2024)' };
    const ex = { key: '', q: '', year: '', group: '', sortCol: null, sortDir: 1, page: 1, pageSize: 15, visible: null };
    let explorerRequest = 0, serverTable = null, filteredTable, filterKey, filteredRows;
    function exDs() { return api.server ? serverTable : D.explorer[ex.key]; }
    function exFiltered() {
      const ds = exDs(), cols = ds.cols, q = ex.q.trim().toLowerCase();
      const key = JSON.stringify([q, ex.year, ex.group, ex.sortCol, ex.sortDir]);
      if (ds === filteredTable && key === filterKey) return filteredRows;
      const yIdx = cols.indexOf('year'), gIdx = cols.indexOf('feature_group');
      let rows = ds.rows.filter(r => {
        if (ex.year && yIdx >= 0 && String(r[yIdx]) !== ex.year) return false;
        if (ex.group && gIdx >= 0 && r[gIdx] !== ex.group) return false;
        if (q && !r.some(v => v !== null && String(v).toLowerCase().includes(q))) return false;
        return true;
      });
      if (ex.sortCol !== null) {
        const i = ex.sortCol;
        rows = rows.slice().sort((a, b) => {
          const av = a[i], bv = b[i];
          if (av === null && bv === null) return 0;
          if (av === null) return 1;
          if (bv === null) return -1;
          if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * ex.sortDir;
          return String(av).localeCompare(String(bv)) * ex.sortDir;
        });
      }
      filteredTable = ds;
      filterKey = key;
      filteredRows = rows;
      return filteredRows;
    }
    function exRender() {
      const ds = exDs();
      if (!ds) return;
      const cols = ds.cols;
      const rows = exFiltered();
      const pages = Math.max(1, Math.ceil(rows.length / ex.pageSize));
      if (ex.page > pages) ex.page = pages;
      const start = (ex.page - 1) * ex.pageSize;
      const pageRows = rows.slice(start, start + ex.pageSize);
      const vis = cols.map((c, i) => i).filter(i => ex.visible.has(cols[i]));
      const head = '<thead><tr>' + vis.map(i => {
        const sorted = ex.sortCol === i;
        return `<th scope="col" class="${typeof (ds.rows[0] || [])[i] === 'number' ? 'num' : ''}"${sorted ? ` aria-sort="${ex.sortDir > 0 ? 'ascending' : 'descending'}"` : ''}><button class="ex-sort" type="button" data-col="${i}">${esc(EX_LABELS[cols[i]] || cols[i])}${sorted ? (ex.sortDir > 0 ? ' ▲' : ' ▼') : ''}</button></th>`;
      }).join('') + '</tr></thead>';
      const body = pageRows.length ? pageRows.map(r => '<tr>' + vis.map(i => {
        const v = r[i];
        const isNum = typeof v === 'number';
        return `<td class="${isNum ? 'num' : ''}">${v === null || v === undefined ? '—' : (isNum ? v.toLocaleString('en-IN') : esc(v))}</td>`;
      }).join('') + '</tr>').join('') : `<tr><td colspan="${vis.length || 1}" class="muted">No rows match these filters.</td></tr>`;
      document.getElementById('exTable').innerHTML = head + '<tbody>' + body + '</tbody>';
      document.getElementById('exInfo').textContent = `${fmt(rows.length)} of ${fmt(ds.rows.length)} rows shown · ${ds.name}, ${ds.period} · ${ds.source}`;
      const exportButton = document.getElementById('exExport');
      exportButton.disabled = rows.length === 0;
      exportButton.textContent = rows.length ? 'Export filtered CSV' : 'No rows to export';
      document.getElementById('exPager').innerHTML = `<button class="btn small" type="button" data-page="prev" ${ex.page <= 1 ? 'disabled' : ''}>← Previous</button><span class="muted small">Page ${ex.page} of ${pages}</span><button class="btn small" type="button" data-page="next" ${ex.page >= pages ? 'disabled' : ''}>Next →</button><span class="muted small">Rows per page: <select id="exPageSize" class="input ex-ps" aria-label="Rows per page">${[10, 15, 25, 50].map(n => `<option value="${n}" ${ex.pageSize === n ? 'selected' : ''}>${n}</option>`).join('')}</select></span>`;
    }
    function exSyncControls() {
      const ds = exDs(), cols = ds.cols;
      const yearSel = document.getElementById('exYear'), groupSel = document.getElementById('exGroup');
      const yIdx = cols.indexOf('year'), gIdx = cols.indexOf('feature_group');
      yearSel.disabled = yIdx < 0; groupSel.disabled = gIdx < 0;
      if (yIdx >= 0) {
        const years = [...new Set(ds.rows.map(r => r[yIdx]))].sort();
        yearSel.innerHTML = '<option value="">All years</option>' + years.map(y => `<option value="${y}">${y}</option>`).join('');
        yearSel.value = ex.year;
      } else { yearSel.innerHTML = '<option value="">All years</option>'; yearSel.value = ''; }
      if (gIdx < 0) { groupSel.value = ''; }
      const colBox = document.getElementById('exCols');
      colBox.innerHTML = cols.map((c, i) => `<label class="ex-col"><input type="checkbox" data-excol="${esc(c)}" ${ex.visible.has(c) ? 'checked' : ''}><span>${esc(EX_LABELS[c] || c)}</span></label>`).join('');
    }
    async function exSelect(key) {
      const id = ++explorerRequest;
      ex.key = key; ex.q = ''; ex.year = ''; ex.group = ''; ex.sortCol = null; ex.sortDir = 1; ex.page = 1;
      document.getElementById('exSearch').value = '';
      document.getElementById('exGroup').value = '';
      const info = document.getElementById('exInfo'), exportButton = document.getElementById('exExport');
      if (api.server) {
        serverTable = null;
        exportButton.disabled = true;
        for (const name of ['exTable', 'exPager', 'exCols']) document.getElementById(name).replaceChildren();
        info.textContent = 'Loading dataset…';
        try {
          const table = await api.server.product('GET', '/api/datasets/explorer/' + encodeURIComponent(key));
          if (id !== explorerRequest) return;
          serverTable = table;
        } catch (error) {
          if (id !== explorerRequest) return;
          info.textContent = error.message + ' ';
          const retry = document.createElement('button');
          retry.className = 'btn small';
          retry.type = 'button';
          retry.textContent = 'Retry dataset';
          retry.onclick = () => exSelect(key);
          info.append(retry);
          return;
        }
      }
      ex.visible = new Set(exDs().cols);
      const yearColumn = exDs().cols.indexOf('year');
      const year = api.selectedYear();
      if (yearColumn >= 0 && exDs().rows.some(row => String(row[yearColumn]) === year)) ex.year = year;
      exSyncControls();
      exRender();
    }
    function exExportCsv() {
      const ds = exDs();
      if (!ds) return;
      const cols = ds.cols;
      const vis = cols.filter(c => ex.visible.has(c));
      const rows = exFiltered();
      const cell = v => {
        if (v === null || v === undefined) return '';
        let s = String(v);
        /* spreadsheet formula injection guard: neutralise leading = + - @ tab or carriage return */
        if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
        return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
      };
      const csv = [vis.join(','), ...rows.map(r => cols.map((c, i) => ex.visible.has(c) ? cell(r[i]) : null).filter(x => x !== null).join(','))].join('\r\n') + '\r\n';
      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
      downloadBlob(blob, 'roadlens_' + ex.key + '_filtered.csv');
    }
    function downloadBlob(blob, filename) {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = filename;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 1500);
    }
    function initExplorer() {
      if (exReady) {
        const ds = exDs(), year = api.selectedYear();
        const yearColumn = ds?.cols.indexOf('year') ?? -1;
        const next = yearColumn >= 0 && ds.rows.some(row => String(row[yearColumn]) === year) ? year : '';
        if (ds && next !== ex.year) {
          ex.year = next;
          ex.page = 1;
          exSyncControls();
          exRender();
        }
        return;
      }
      exReady = true;
      const sel = document.getElementById('exDataset');
      sel.innerHTML = Object.keys(D.explorer).map(k => `<option value="${k}">${esc(D.explorer[k].name)} (${esc(D.explorer[k].period)})</option>`).join('');
      sel.addEventListener('change', () => exSelect(sel.value));
      document.getElementById('exSearch').addEventListener('input', e => { ex.q = e.target.value; ex.page = 1; exRender(); });
      document.getElementById('exYear').addEventListener('change', e => { ex.year = e.target.value; api.selectYear(ex.year); ex.page = 1; exRender(); });
      document.getElementById('exGroup').addEventListener('change', e => { ex.group = e.target.value; ex.page = 1; exRender(); });
      document.getElementById('exCols').addEventListener('change', e => {
        const cb = e.target.closest('input[data-excol]');
        if (!cb) return;
        const c = cb.dataset.excol;
        if (cb.checked) ex.visible.add(c); else ex.visible.delete(c);
        if (!ex.visible.size) { ex.visible.add(c); cb.checked = true; }
        exRender();
      });
      document.getElementById('exTable').addEventListener('click', e => {
        const button = e.target.closest('button[data-col]');
        if (!button) return;
        const i = Number(button.dataset.col);
        if (ex.sortCol === i) ex.sortDir = -ex.sortDir; else { ex.sortCol = i; ex.sortDir = 1; }
        exRender();
        document.querySelector(`#exTable button[data-col="${i}"]`)?.focus();
      });
      document.getElementById('exPager').addEventListener('click', e => {
        const b = e.target.closest('[data-page]');
        if (!b || b.disabled) return;
        ex.page += b.dataset.page === 'next' ? 1 : -1;
        exRender();
      });
      document.getElementById('exPager').addEventListener('change', e => {
        if (e.target.id !== 'exPageSize') return;
        ex.pageSize = Number(e.target.value); ex.page = 1; exRender();
      });
      document.getElementById('exExport').addEventListener('click', exExportCsv);
      exSelect('totals');
    }

    /* ---------------- Printable reports ---------------- */
    let repReady = false;
    function repTable(head, rows) {
      return `<table class="rep-table"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    }
    function repHead(title, period, source) {
      return `<div class="rep-brand">RoadLens — Predict. Visualize. Prevent.</div><h3 class="rep-title">${title}</h3><div class="rep-meta"><span><b>Period:</b> ${period}</span><span><b>Source:</b> ${source}</span><span><b>Built:</b> ${new Date().toLocaleDateString('en-IN')}</span></div>`;
    }
    function repFoot(method, limits) {
      return `<div class="rep-foot"><p><b>Method.</b> ${method}</p><p><b>Limitations.</b> ${limits}</p><p class="rep-small">RoadLens is a student research project. It gives no guarantee of accident prevention or safe navigation. Numbers are yearly aggregates, not single-crash records.</p></div>`;
    }
    function buildReport(kind) {
      if (kind === 'severity') {
        const data = window.ROADLENS_RESEARCH;
        if (!data) return '<p>Research evidence unavailable.</p>';
        return repHead('GB severity research - prediction disabled', '2023 training / 2024 validation / 2025 test', 'Department for Transport STATS19, OGL v3.0') + severityEvidenceHtml(data) + repFoot('Separate Great Britain severity research. Class weighting uses only 2023 training data.', 'Prediction disabled. Not validated for Karnataka; uncalibrated scores are not accident probabilities.');
      }
      const k = D.kpis, m = D.model, b = m.baseline, list = byCrash();
      if (kind === 'bengaluru') {
        const B = unitMap['Bengaluru City'], R = unitMap['Bengaluru Dist'];
        const topSt = D.stations.slice().sort((a, c) => c.total - a.total).slice(0, 10);
        return repHead('Bengaluru accident summary', 'District totals 2020–2024; station totals 2018–2022', 'Karnataka State Police and Bengaluru Traffic Police via OpenCity') +
          repTable(['Unit', 'Crashes 2024', 'Change vs 2023', 'Fatal 2024', 'Killed 2024', 'Injured 2024', 'Risk', '2024 backtest', 'Forecast 2025 (preferred)', 'Lasso 2025'], [B, R].filter(Boolean).map(d => [esc(d.unit), fmt(d.crashes2024), chgTxt(d), fmt(d.fatal2024), fmt(d.killed2024), fmt(d.injured2024), d.risk.toFixed(2) + ' · ' + d.band, fmt(d.predicted2024), fmt(d.predicted2025), fmt(d.predicted2025Lasso)])) +
          `<h4>Bengaluru City yearly record (crashes)</h4>` + repTable(['Year', 'Crashes', 'People killed'], (B ? B.trend : []).map(r => [String(r.year), r.crashes === null ? '—' : fmt(r.crashes), r.killed === null || r.killed === undefined ? '—' : fmt(r.killed)])) +
          `<h4>Top 10 stations by total crashes, 2018–2022</h4>` + repTable(['#', 'Station', 'Crashes 2018–2022', 'Fatal', 'People killed', 'Crashes 2022'], topSt.map((s, i) => [String(i + 1), esc(s.name), fmt(s.total), fmt(s.fatal), fmt(s.killed), s.y2022 === null ? '—' : fmt(s.y2022)])) +
          repFoot('Totals are summed from the published district/unit and station tables. Risk is the percentile rank of the 2024 leave-one-out backtest predictions across 38 units. Preferred forecast 2025 is the previous-year baseline (same as 2024); Lasso 2025 is the research model applied to 2024 totals. Both are untested. ' + FRESH + '.', 'Station data end in 2022 and cover Bengaluru only. Station points are approximate locality centres, not exact crash or station locations. The top-10 fatal station list is a ranking by fatal crashes, not an official road blackspot list. No population adjustment is possible.');
      }
      if (kind === 'compare') {
        const top = list.slice(0, 10), bottom = list.slice(-10).reverse();
        const row = (d, i) => [String(i), esc(d.unit), fmt(d.crashes2024), fmt(d.fatal2024), fmt(d.killed2024), d.risk.toFixed(2) + ' · ' + d.band, fmt(d.predicted2024)];
        return repHead('District comparison, 2024', '2024 recorded totals; 2024 backtest', SRC_TOTALS) +
          '<h4>Top 10 by recorded crashes</h4>' + repTable(['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest'], top.map((d, i) => row(d, i + 1))) +
          '<h4>Bottom 10 by recorded crashes</h4>' + repTable(['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest'], bottom.map((d, i) => row(d, 29 + i))) +
          repFoot('Counts come from the merged KSP district/unit totals. Risk is the percentile rank of the Lasso 2024 backtest predictions across 38 units.', 'No population or vehicle counts, so these are counts, not rates. Large districts rank high on risk because risk follows size. City units and district units are separate rows.');
      }
      if (kind === 'trend') {
        const rows = D.trend.map((r, i) => {
          const prev = i ? D.trend[i - 1].crashes : null;
          const ch = prev ? (r.crashes - prev) / prev * 100 : null;
          return [String(r.year), fmt(r.crashes), r.fatal !== null ? fmt(r.fatal) : '—', fmt(r.killed), r.nonfatal !== null ? fmt(r.nonfatal) : '—', r.injured !== null ? fmt(r.injured) : '—', ch === null ? '—' : (ch > 0 ? '+' : '') + ch.toFixed(1) + '%'];
        });
        return repHead('Historical trend, 2020–2024', '2020–2024', SRC_TOTALS) +
          repTable(['Year', 'Crashes', 'Fatal crashes', 'People killed', 'Non-fatal crashes', 'People injured', 'Change vs previous year'], rows) +
          repFoot('Yearly sums of the 38 district/unit rows. 2020 and 2021 were affected by COVID-19 travel limits. Vijayanagara has no 2020–2021 figures and is missing from those sums.', 'Yearly aggregates only; no age, road type, time of day or single-crash detail. Fatal and non-fatal may not add to total in the source years before 2024.');
      }
      if (kind === 'model') {
        const rows = m.comparison.map(r => [esc(r.feature_set), esc(r.model), Number(r.R2).toFixed(2), Number(r.MAE).toFixed(1), Number(r.RMSE).toFixed(1), Number(r.median_abs_pct_error).toFixed(1)]);
        return repHead('Model evaluation report', 'Train 2023 to predict 2024; leave-one-out across 38 units', 'KSP district/unit totals 2023–2024') +
          repTable(['Feature set', 'Model', 'R²', 'MAE', 'RMSE', 'Median error %'], rows) +
          `<p><b>Best trained model:</b> ${esc(m.name)} (${esc(MODEL_VER)}), trained on last-year totals only. Leave-one-out MAE ${m.mae}, RMSE ${m.rmse}, R² ${m.r2.toFixed(2)}, median error ${m.medape}%.<br><b>Baseline (same as last year):</b> MAE ${b.mae}, RMSE ${b.rmse}, R² ${b.r2.toFixed(2)}, median error ${b.medape}%. The baseline has the lower error and is still the best result.</p>` +
          '<h4>Chronological rolling-origin test (test years 2022, 2023, 2024; inputs: total crashes, people killed)</h4>' +
          repTable(['#', 'Model', '2022 MAE', '2023 MAE', '2024 MAE', '2024 RMSE', '2024 WAPE %', '2024 bias'], (m.chronological && m.chronological.models || []).map((r, i) => [String(i + 1), esc(r.model) + (r.id === 'naive-last-year' ? ' (preferred forecast)' : ''), (r.folds && r.folds['2022'] != null ? Number(r.folds['2022']).toFixed(1) : '—'), (r.folds && r.folds['2023'] != null ? Number(r.folds['2023']).toFixed(1) : '—'), r.MAE != null ? Number(r.MAE).toFixed(1) : '—', r.RMSE != null ? Number(r.RMSE).toFixed(1) : '—', r.WAPE != null ? Number(r.WAPE).toFixed(1) : '—', r.Bias != null ? (r.Bias > 0 ? '+' : '') + Number(r.Bias).toFixed(1) : '—'])) +
          `<p><b>Preferred forecast:</b> ${esc(D.model.preferred ? D.model.preferred.name : 'Same as last year')}, because no trained model beats it in the chronological test. ${FRESH}.</p>` +
          repFoot('Each of the 38 units is predicted by a Lasso pipeline fitted on the other 37 only (StandardScaler → LassoCV, cv=5, seed 42) for the leave-one-out table. The chronological table fits each model only on earlier transitions with fixed hyperparameters. Models are compared on MAE, RMSE, R², median absolute percentage error, WAPE and bias. Full output: ml/reports/MODEL_EVALUATION.md.', 'One forecast step and 38 units is a small test, and 2020–2022 rows only have crashes and people killed. R² is high mostly because Bengaluru is very large; it is not accuracy. The preferred forecast is the naive baseline. Error bands are descriptive (prediction ± RMSE), not calibrated confidence intervals. XGBoost, LightGBM, CatBoost and ARIMA were not used: too few rows.');
      }
      if (kind === 'explain') {
        const d = unitMap[api.selectedUnit()];
        const r = contribOf({ crashes: d.crashes2023, killed: d.killed2023, injured: d.injured2023, fatal: d.fatal2023, nonfatal: d.nonfatal2023 });
        const e = r.e;
        const rows = e.features.map((f, j) => [FEAT_LABELS[j], fmt(r.x[j]), Number(e.coef[j]).toFixed(2), Math.abs(e.coef[j]) < 0.0001 ? 'no effect' : (r.contrib[j] > 0 ? '+' : '−') + fmt(Math.abs(r.contrib[j])) + ' crashes']);
        return repHead('Prediction explanation report: ' + esc(d.unit), 'Input year 2023, predicted year 2024', 'KSP district/unit totals 2023–2024; model ' + MODEL_VER) +
          `<p>Formula: prediction = intercept + Σ coefficient × (input − mean) ÷ scale. Intercept: <b>${fmt(e.intercept)}</b> crashes. Full-model 2024 prediction from 2023 inputs: <b>${fmt(r.full)}</b> crashes. Leave-one-out 2024 backtest: ${fmt(d.predicted2024)}. Actual 2024: ${fmt(d.crashes2024)}. Preferred 2025 forecast: ${fmt(d.predicted2025)}. ${FRESH}.</p>` +
          repTable(['Input (2023 total)', 'Value', 'Coefficient', 'Contribution'], rows) +
          repFoot('Exact linear decomposition of the deployed Lasso model, version ' + MODEL_VER + '. Lasso kept only total crashes; the other four inputs have weight zero.', 'Contributions are the model\'s arithmetic, not causal effects. This report uses the full model; the backtest number uses the leave-one-out model, so they can differ slightly.');
      }
      if (kind === 'quality') {
        const inv = Object.keys(D.explorer).map(key => { const ds = D.explorer[key]; return [esc(ds.name), fmt(ds.rows.length), esc(ds.period), esc(ds.source)]; });
        return repHead('Dataset quality report', 'All RoadLens datasets', 'RoadLens data files and raw/data_quality.py checks') +
          repTable(['Table', 'Rows', 'Period', 'Source'], inv) +
          '<p><b>Checks passed:</b> no duplicate rows; no duplicate (scope, region, year) keys; no negative counts; fatal_crashes + non_fatal_crashes = total_crashes on every complete row; region names match between totals and feature files, apart from one zero-count name variant (Kalaburagi city).</p>' +
          '<p><b>Missing values:</b> Vijayanagara 2020–2021 totals are blank (district formed in 2021); some station fatal breakdowns are blank; many feature columns are blank for pre-2023 years because feature tables exist only for 2023 and 2024.</p>' +
          '<p><b>Gaps:</b> no population or vehicle counts; no single-crash records; junction table covers only crashes with a recorded junction type; vehicle shares can overlap; 2020 is low due to COVID-19.</p>' +
          repFoot('Checks are run by raw/data_quality.py; full output is in docs/DATA_QUALITY_REPORT.md.', 'Missing values are never replaced with zero. Sources are public open data and may be revised by the publisher.');
      }
      /* default: karnataka */
      const top = list.slice(0, 8);
      const sp = D.splits;
      const splitRows = g => sp[g].rows.slice(0, 5).map(r => [esc(r.label), fmt(r.accidents), r.share + '% of ' + esc(sp[g].base)]);
      return repHead('Karnataka accident summary, 2024', '2024 recorded totals (2020–2024 for trend)', SRC_TOTALS) +
        repTable(['Measure', '2024', 'Change vs 2023'], [
          ['Total crashes', fmt(k.crashes.value), (k.crashes.change > 0 ? '+' : '') + k.crashes.change + '%'],
          ['Fatal crashes', fmt(k.fatal.value), (k.fatal.change > 0 ? '+' : '') + k.fatal.change + '%'],
          ['People killed', fmt(k.killed.value), (k.killed.change > 0 ? '+' : '') + k.killed.change + '%'],
          ['People injured', fmt(k.injured.value), (k.injured.change > 0 ? '+' : '') + k.injured.change + '%'],
          ['Non-fatal crashes', fmt(k.nonfatal.value), (k.nonfatal.change > 0 ? '+' : '') + k.nonfatal.change + '%']
        ]) +
        '<h4>Top 8 units by recorded crashes, 2024</h4>' + repTable(['#', 'District / unit', 'Crashes 2024', 'Fatal 2024', 'Killed 2024', 'Risk', '2024 backtest', 'Forecast 2025 (preferred)', 'Lasso 2025'], top.map((d, i) => [String(i + 1), esc(d.unit), fmt(d.crashes2024), fmt(d.fatal2024), fmt(d.killed2024), d.risk.toFixed(2) + ' · ' + d.band, fmt(d.predicted2024), fmt(d.predicted2025), fmt(d.predicted2025Lasso)])) +
        '<h4>Top causes, 2024</h4>' + repTable(['Cause', 'Crashes', 'Share'], splitRows('cause')) +
        '<h4>Junction types, 2024</h4>' + repTable(['Junction', 'Crashes', 'Share'], splitRows('junction')) +
        '<h4>Vehicle types, 2024</h4>' + repTable(['Vehicle', 'Crashes', 'Share'], splitRows('vehicle')) +
        repFoot('Yearly sums from the merged KSP district/unit totals. Cause and vehicle shares use all 43,062 crashes as the base. Junction shares use the 9,527 crashes with a recorded junction type. Risk is the percentile rank of the 2024 Lasso backtest predictions. Preferred forecast 2025 is the previous-year baseline (same as 2024); the Lasso research forecast is shown next to it. ' + FRESH + '.', 'Counts only; no population or vehicle adjustment. Cause, junction and vehicle tables describe the same year\'s crashes and are not model inputs. The naive baseline beats the trained model and is the preferred forecast. Vehicle shares can add to more than 100%.');
    }
    function initReports() {
      if (repReady) return;
      repReady = true;
      const btn = document.getElementById('reportBtn'), sel = document.getElementById('reportKind'), out = document.getElementById('reportOut');
      const card = out.closest('.card');
      if (card) card.classList.add('report-card');
      let builtKind = '';
      sel.addEventListener('change', () => {
        const printButton = document.getElementById('reportPrint'), pdfButton = document.getElementById('reportPdf');
        const changed = !!builtKind && sel.value !== builtKind;
        if (printButton) printButton.disabled = changed;
        if (pdfButton) pdfButton.disabled = changed;
        const status = document.getElementById('reportSelectionStatus');
        if (!status) return;
        const builtLabel = sel.options[[...sel.options].findIndex(option => option.value === builtKind)]?.textContent || builtKind;
        status.textContent = changed ? `Selection changed. The visible report is still ${builtLabel}; build the selected report before printing or downloading.` : `Built report: ${builtLabel}`;
      });
      btn.addEventListener('click', async () => {
        const kind = sel.value;
        builtKind = '';
        const unit = kind === 'explain' ? api.selectedUnit() : undefined;
        out.hidden = false;
        let content;
        if (api.server) {
          btn.disabled = true;
          out.innerHTML = '<p class="muted" role="status">Building report…</p>';
          try {
            const body = { kind, format: 'json' };
            if (unit) body.unit = unit;
            const r = await api.server.product('POST', '/api/reports/generate', body);
            content = repHead(esc(r.title), esc(r.period), esc(r.sources)) + r.sections.map(section =>
              (section.heading ? `<h4>${esc(section.heading)}</h4>` : '') +
              (section.paragraph ? `<p>${esc(section.paragraph)}</p>` : '') +
              (section.table ? repTable(section.table.headers.map(esc), section.table.rows.map(row => row.map(esc))) : '')
            ).join('') + repFoot(esc(r.methodology), esc(r.limitations));
          } catch (error) {
            out.innerHTML = `<p class="callout warn" role="alert">${esc(error.message)}</p>`;
            return;
          } finally {
            btn.disabled = false;
          }
        } else content = buildReport(kind);
        builtKind = kind;
        const builtLabel = [...sel.options].find(option => option.value === kind)?.textContent || kind;
        const selectionChanged = sel.value !== kind;
        out.innerHTML = `<div class="no-print rep-actions"><button class="btn small" type="button" id="reportPrint" ${selectionChanged ? 'disabled' : ''}>Print / Save as PDF</button>${api.server ? `<button class="btn small" type="button" id="reportPdf" ${selectionChanged ? 'disabled' : ''}>Download PDF</button><span class="muted small" id="reportPdfStatus" role="status"></span>` : ''}<span class="muted small" id="reportSelectionStatus" role="status">${selectionChanged ? `Selection changed. The visible report is still ${esc(builtLabel)}; build the selected report before printing or downloading.` : `Built report: ${esc(builtLabel)}`}</span></div>` + content;
        const pdf = document.getElementById('reportPdf');
        if (pdf) pdf.addEventListener('click', async () => {
          const status = document.getElementById('reportPdfStatus');
          pdf.disabled = true;
          status.textContent = 'Preparing PDF…';
          try {
            const file = await api.server.pdf({ kind, unit });
            downloadBlob(file, `roadlens-${kind}-report.pdf`);
            status.textContent = 'PDF ready.';
          } catch (error) {
            status.textContent = error.message;
          } finally {
            pdf.disabled = false;
          }
        });
        document.getElementById('reportPrint').addEventListener('click', () => {
          document.body.classList.add('printing');
          try { window.print(); } finally { setTimeout(() => document.body.classList.remove('printing'), 300); }
        });
        out.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }

    let weatherReady = false, weatherMap, weatherMarkers, weatherRequest = 0;
    const weatherSnapshots = new Map();
    function initWeather() {
      if (weatherReady) { setTimeout(() => weatherMap && weatherMap.invalidateSize(), 80); return; }
      weatherReady = true;
      const select = document.getElementById('weatherDistrict'), status = document.getElementById('weatherStatus');
      const names = window.KA_DISTRICTS.features.map(f => f.properties.name).sort();
      select.innerHTML = names.map(n => `<option>${esc(n)}</option>`).join('');
      if (names.includes('Bangalore')) select.value = 'Bangalore';
      weatherMap = L.map('weatherMap', { scrollWheelZoom: false }).setView([14.8, 76.2], 7);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '&copy; OpenStreetMap contributors' }).addTo(weatherMap);
      L.geoJSON(window.KA_DISTRICTS, { style: { color: '#0f9d8a', weight: 1, fillOpacity: 0.04 }, onEachFeature: (feature, layer) => {
        layer.bindTooltip(feature.properties.name);
        layer.on('click', () => { select.value = feature.properties.name; loadWeather(); });
      }}).addTo(weatherMap);
      weatherMarkers = L.layerGroup().addTo(weatherMap);
      const labels = { temperature_2m: 'Temperature', rain: 'Rainfall', relative_humidity_2m: 'Humidity', wind_speed_10m: 'Wind speed' };
      function drawLayer() {
        weatherMarkers.clearLayers();
        const key = document.getElementById('weatherLayer').value;
        weatherSnapshots.forEach(snapshot => {
          const d = snapshot.data, value = d.current[key];
          if (value === null || value === undefined) return;
          const point = snapshot.location;
          L.circleMarker([point.latitude, point.longitude], { radius: 10, color: '#0f9d8a', fillOpacity: 0.7 }).bindTooltip(`${esc(snapshot.district)}: ${esc(labels[key])} ${esc(value)} ${esc(d.current_units[key] || '')} (approximate point)`).addTo(weatherMarkers);
        });
      }
      async function loadWeather() {
        const id = ++weatherRequest, district = select.value;
        const out = document.getElementById('weatherOut');
        out.innerHTML = '';
        if (!window.ROADLENS_API_MODE) { status.textContent = 'Unavailable in offline demo: connect to the RoadLens backend to request real weather. No sample weather is generated.'; return; }
        status.textContent = 'Loading weather?';
        try {
          const response = await fetch('/api/weather?district=' + encodeURIComponent(district), { signal: AbortSignal.timeout(18000) });
          const result = await response.json();
          if (!response.ok) throw new Error(result.error || 'Weather unavailable');
          if (id !== weatherRequest) return;
          weatherSnapshots.set(district, result); drawLayer();
          const d = result.data;
          const show = (value, unit) => value === null || value === undefined ? 'Unavailable' : esc(value) + ' ' + esc(unit || '');
          const metrics = Object.keys(labels).map(key => `<li>${esc(labels[key])}: <b>${show(d.current[key], d.current_units[key])}</b></li>`).join('');
          const hour = d.current.time.slice(0, 13) + ':00', index = d.hourly.time.indexOf(hour);
          const daily = d.daily;
          out.innerHTML = `<h3>${esc(district)}</h3><p>${esc(result.location_note)}</p><ul>${metrics}<li>Visibility (hourly model): ${show(index < 0 ? null : d.hourly.visibility[index], d.hourly_units.visibility)}</li></ul><p>Weather valid: ${esc(d.current.time)} (${esc(d.timezone)}). Retrieved: ${esc(result.retrieved_at)}. ${result.stale ? 'STALE: provider unavailable.' : result.cached ? 'Cached (15-minute refresh).' : 'Fetched from provider.'}</p><h3>Seven-day forecast and recent seven-day model history</h3><p>Past values below are recent model data, not historical station observations or ERA5 archive records.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Daily weather"><table><thead><tr><th>Date</th><th>Min &deg;C</th><th>Max &deg;C</th><th>Rain mm</th></tr></thead><tbody>${daily.time.map((date, i) => `<tr><td>${esc(date)}</td><td>${show(daily.temperature_2m_min[i])}</td><td>${show(daily.temperature_2m_max[i])}</td><td>${show(daily.rain_sum[i])}</td></tr>`).join('')}</tbody></table></div>`;
          status.textContent = result.stale ? 'Provider unavailable; previously retrieved data is marked stale.' : 'Weather loaded. Select districts or click the map to add their weather points.';
        } catch (error) { if (id === weatherRequest) status.textContent = 'Weather unavailable: ' + error.message; }
      }
      document.getElementById('weatherLoad').addEventListener('click', loadWeather);
      select.addEventListener('change', loadWeather);
      document.getElementById('weatherLayer').addEventListener('change', drawLayer);
      setTimeout(() => weatherMap.invalidateSize(), 80);
    }

    /* ---------------- Settings ---------------- */
    function initSettings() {
      const v = document.getElementById('setVersion');
      if (v) v.textContent = 'Model ' + MODEL_VER;
      const rows = Object.values(D.explorer).reduce((s, d) => s + d.rows.length, 0);
      document.getElementById('setInfo').innerHTML = `
        <li><b>District &amp; unit totals:</b> 38 units, 2020–2024 (${SRC_TOTALS}).</li>
        <li><b>Station totals:</b> 44 stations, 2018–2022 (${SRC_STATIONS}).</li>
        <li><b>Features:</b> cause, junction and vehicle tables for 2023–2024 (${SRC_FEATURES}).</li>
        <li><b>Model:</b> ${esc(D.model.name)}, version ${esc(MODEL_VER)}, alpha ${D.model.alpha !== undefined ? D.model.alpha : '—'}.</li>
        <li><b>Explorer tables:</b> ${Object.keys(D.explorer).length} tables, ${fmt(rows)} rows.</li>
        <li><b>Data version:</b> ${esc(META.dataVersion || 'roadlens-data-2026.12')} · ${FRESH}.</li>
        <li><b>Preferred forecast model:</b> ${esc(D.model.preferred ? D.model.preferred.name : 'Same as last year')} (chosen by chronological test MAE, not by hand).</li>
        <li><b>Explanation model:</b> Lasso (${esc(MODEL_VER)}), best trained model on the 2024 backtest.</li>`;
      const sw = document.getElementById('setSide');
      if (sw) {
        sw.checked = !!api.UI.sideMin;
        sw.addEventListener('change', () => { api.UI.sideMin = sw.checked; api.saveUI(); api.applySide(); });
      }
      const reset = document.getElementById('resetUi');
      if (reset) reset.addEventListener('click', () => {
        api.UI.theme = 'dark'; api.UI.sideMin = false; api.saveUI(); api.applyTheme(); api.applySide();
        const msg = document.getElementById('setMsg'); if (msg) msg.textContent = 'Display settings reset.';
        if (api.currentUser) api.logAction('Reset display settings');
      });
    }

    return {
      renderers: {
        compare: initCompare, risk: renderRisk, xai: initXai, whatif: initWhatif, lab: initLab,
        assistant: initAssistant, explorer: initExplorer, reports: initReports, settings: initSettings, weather: initWeather, severity: initSeverity
      }
    };
  }

  window.RoadLensPages = { init };
})();
