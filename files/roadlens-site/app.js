/* RoadLens dashboard logic */
(function () {
  'use strict';

  const D = window.DASH_DATA;
  const GEO = window.KA_DISTRICTS;
  const fmt = n => Math.round(Number(n)).toLocaleString('en-IN');
  const unitMap = Object.fromEntries(D.districts.map(d => [d.unit, d]));
  const stationMap = Object.fromEntries(D.stations.map(s => [s.name, s]));
  const BAND_COLOR = { High: '#ef5350', Medium: '#f5b942', Low: '#2ecc8f' };
  const state = { mode: 'historical', area: 'karnataka', metric: 'risk', factorYear: 2023, unit: 'Bengaluru City', year: '', selected: { type: 'poly', name: 'Bangalore' }, currentView: 'map' };
  const MODEL_VER = D.model.version || 'v1.0-lasso-2023-2024';

  /* API mode: when the site is served by the FastAPI backend (ROADLENS_API_MODE),
     sign-in, accounts, notices and the audit log are handled by the server.
     Otherwise the site runs in explicit offline demo mode with browser-only accounts. */
  const API = window.RoadLensAPI && window.RoadLensAPI.enabled ? window.RoadLensAPI : null;
  const DEMO = window.ROADLENS_DEMO_MODE !== false;

  /* ---------------- demo auth (browser only) ---------------- */
  const LS = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* ignore */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } }
  };
  const AUTH = { accounts: 'roadlens_accounts_v1', session: 'roadlens_session_v1', log: 'roadlens_log_v1', notice: 'roadlens_notice_v1', ui: 'roadlens_ui_v1' };
  const UI = Object.assign({ theme: 'dark', sideMin: false }, LS.get(AUTH.ui, {}));
  const darkMQ = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
  function effectiveTheme() {
    if (UI.theme === 'system') return darkMQ && darkMQ.matches ? 'dark' : 'light';
    return UI.theme === 'light' ? 'light' : 'dark';
  }
  function saveUI() { LS.set(AUTH.ui, UI); }
  function applyTheme() {
    const light = effectiveTheme() === 'light';
    document.body.classList.toggle('light', light);
    const b = document.getElementById('themeBtn');
    if (b) {
      const sp = b.querySelector('span');
      if (sp) sp.textContent = light ? 'Dark' : 'Light';
      b.setAttribute('aria-pressed', light ? 'true' : 'false');
      b.title = light ? 'Switch to dark theme' : 'Switch to light theme';
    }
    document.querySelectorAll('#themeSeg .seg-btn').forEach(x => {
      const on = x.dataset.theme === (UI.theme || 'dark');
      x.classList.toggle('active', on);
      x.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    const sw = document.getElementById('setSide');
    if (sw) sw.checked = !!UI.sideMin;
  }
  function applySide() {
    document.body.classList.toggle('side-min', !!UI.sideMin);
    const b = document.getElementById('sideToggle');
    if (b) b.title = UI.sideMin ? 'Expand menu' : 'Collapse menu';
  }

  function enableKeyboardScrolling(element) {
    if (!element) return;
    element.addEventListener('keydown', event => {
      const max = Math.max(0, element.scrollHeight - element.clientHeight);
      if (!max) return;
      const page = Math.max(80, element.clientHeight * 0.8);
      let next;
      if (event.key === 'PageDown') next = element.scrollTop + page;
      else if (event.key === 'PageUp') next = element.scrollTop - page;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = max;
      else return;
      element.scrollTop = Math.max(0, Math.min(max, next));
      event.preventDefault();
    });
  }

  function initScrollControls() {
    const sidebar = document.querySelector('.sidebar');
    const nav = sidebar && sidebar.querySelector('.nav');
    if (!sidebar || !nav) return;
    enableKeyboardScrolling(nav);
    enableKeyboardScrolling(document.getElementById('detailPanel'));
    sidebar.addEventListener('wheel', event => {
      if (event.target.closest('.nav') || !event.deltaY) return;
      const delta = event.deltaY * (event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? nav.clientHeight : 1);
      const max = nav.scrollHeight - nav.clientHeight;
      const next = Math.max(0, Math.min(max, nav.scrollTop + delta));
      if (next !== nav.scrollTop) {
        nav.scrollTop = next;
        event.preventDefault();
      }
    }, { passive: false });
  }
  const ADMIN_EMAIL = 'admin@roadlens.in';
  const GUEST_EMAIL = 'guest@roadlens.in';
  const GUEST_ACCOUNT = { name: 'Guest', email: GUEST_EMAIL, role: 'guest', guest: true };
  let currentUser = null;
  let dashboardReady = false;

  function esc(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function accounts() {
    let accs = LS.get(AUTH.accounts, null);
    if (!Array.isArray(accs)) accs = [];
    if (!DEMO) return accs;
    const seeds = [
      { name: 'Demo User', email: 'user@roadlens.in', password: 'user123', role: 'user' },
      { name: 'Admin', email: 'admin@roadlens.in', password: 'admin123', role: 'admin' }
    ];
    let changed = false;
    seeds.forEach(s => {
      if (!accs.some(a => a.email.toLowerCase() === s.email)) {
        accs.push(Object.assign({ id: Date.now() + accs.length, builtin: true }, s));
        changed = true;
      }
    });
    if (changed) LS.set(AUTH.accounts, accs);
    return accs;
  }
  function saveAccounts(a) { LS.set(AUTH.accounts, a); }

  function logAction(action) {
    const logs = LS.get(AUTH.log, []);
    logs.push({
      time: new Date().toISOString(),
      user: currentUser ? currentUser.email : 'system',
      name: currentUser ? currentUser.name : 'System',
      action
    });
    LS.set(AUTH.log, logs.slice(-150));
  }

  /* ---------------- icons ---------------- */
  const ICONS = {
    crash: '<svg viewBox="0 0 24 24"><path d="M5 16v-3l2-5h10l2 5v3"/><path d="M3 16h18v3H3z"/><circle cx="7.5" cy="17.5" r="1.6"/><circle cx="16.5" cy="17.5" r="1.6"/><path d="M9 8l3-3 3 3"/></svg>',
    fatal: '<svg viewBox="0 0 24 24"><path d="M12 3 2.5 20h19z"/><path d="M12 9v5M12 17v.5"/></svg>',
    killed: '<svg viewBox="0 0 24 24"><circle cx="12" cy="7" r="3.2"/><path d="M5 21c0-3.9 3.1-6.5 7-6.5s7 2.6 7 6.5"/></svg>',
    injured: '<svg viewBox="0 0 24 24"><path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z"/></svg>',
    model: '<svg viewBox="0 0 24 24"><path d="M4 19V5M4 19h16"/><path d="M7 15l4-5 3 3 5-7"/></svg>',
    r2: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M8.5 15V9h3a2 2 0 0 1 0 4h-3M11.5 13l2.5 2"/></svg>',
    error: '<svg viewBox="0 0 24 24"><path d="M12 4v16M4 12h16"/><circle cx="12" cy="12" r="8.5"/></svg>'
  };

  function kpiHtml(k) {
    const dir = k.change > 0 ? 'up' : 'down';
    const arrow = k.change > 0 ? '▲' : '▼';
    return `<div class="kpi">
    <div class="kpi-ic ${k.tone}">${k.icon}</div>
    <div class="kpi-body">
      <div class="kpi-label">${k.label}</div>
      <div class="kpi-value">${k.value}</div>
      <div class="kpi-sub">${k.sub || ''}${k.change !== undefined ? ` <span class="kpi-change ${dir}">${arrow} ${Math.abs(k.change)}%</span>` : ''}</div>
    </div>
  </div>`;
  }

  function renderOverviewKpis() {
    const k = D.kpis;
    document.getElementById('overviewKpis').innerHTML = [
      { icon: ICONS.crash, tone: '', label: 'Total Crashes (2024)', value: fmt(k.crashes.value), change: k.crashes.change, sub: 'vs 2023' },
      { icon: ICONS.fatal, tone: 'red', label: 'Fatal Crashes (2024)', value: fmt(k.fatal.value), change: k.fatal.change, sub: 'vs 2023' },
      { icon: ICONS.killed, tone: 'amber', label: 'People Killed (2024)', value: fmt(k.killed.value), change: k.killed.change, sub: 'vs 2023' },
      { icon: ICONS.injured, tone: 'green', label: 'People Injured (2024)', value: fmt(k.injured.value), change: k.injured.change, sub: 'vs 2023' }
    ].map(kpiHtml).join('');
  }

  async function refreshOverview() {
    if (!API) return;
    const status = document.getElementById('overviewDataStatus');
    status.hidden = false;
    status.textContent = 'Checking server analytics…';
    try {
      const overview = await API.product('GET', '/api/analytics/overview');
      if (!overview.kpis || !Array.isArray(overview.trend) || overview.trend.length < 2) {
        status.textContent = 'Server analytics are empty. Showing the bundled snapshot.';
        return;
      }
      D.kpis = overview.kpis;
      D.trend = overview.trend;
      renderOverviewKpis();
      renderMapKpis();
      renderSeverityDonut();
      renderTrendChart();
      status.hidden = true;
    } catch (error) {
      status.textContent = error.code === 'release-mismatch'
        ? 'Server and bundled versions differ. Showing the bundled snapshot.'
        : 'Server analytics are unavailable. Showing the bundled snapshot.';
    }
  }

  function renderMapKpis() {
    const k = D.kpis;
    let cards;
    if (state.mode === 'historical') {
      cards = [
        { icon: ICONS.crash, tone: '', label: 'Total Crashes (2024)', value: fmt(k.crashes.value), change: k.crashes.change, sub: 'vs 2023' },
        { icon: ICONS.fatal, tone: 'red', label: 'Fatal Crashes (2024)', value: fmt(k.fatal.value), change: k.fatal.change, sub: 'vs 2023' },
        { icon: ICONS.killed, tone: 'amber', label: 'People Killed (2024)', value: fmt(k.killed.value), change: k.killed.change, sub: 'vs 2023' },
        { icon: ICONS.injured, tone: 'green', label: 'People Injured (2024)', value: fmt(k.injured.value), change: k.injured.change, sub: 'vs 2023' }
      ];
    } else {
      const totalPred = D.districts.reduce((s, d) => s + d.predicted2024, 0);
      cards = [
        { icon: ICONS.crash, tone: '', label: 'Predicted Crashes (2024)', value: fmt(totalPred), sub: 'sum of 38 backtest predictions' },
        { icon: ICONS.model, tone: 'green', label: 'Model', value: 'Lasso', sub: 'last-year totals as input' },
        { icon: ICONS.r2, tone: 'green', label: 'R² (leave-one-out)', value: D.model.r2.toFixed(2), sub: 'leave-one-out test' },
        { icon: ICONS.error, tone: 'amber', label: 'Average error', value: String(Math.round(D.model.mae)), sub: 'crashes per district' }
      ];
    }
    document.getElementById('mapKpis').innerHTML = cards.map(kpiHtml).join('');
  }

  /* ---------------- bottom cards ---------------- */
  function renderSeverityDonut() {
    const k = D.kpis;
    const fatal = k.fatal.value, nonfatal = k.nonfatal.value, total = fatal + nonfatal;
    const C = 2 * Math.PI * 56;
    const fLen = C * fatal / total;
    const nLen = C * nonfatal / total;
    const fp = (fatal / total * 100).toFixed(1), np = (nonfatal / total * 100).toFixed(1);
    document.getElementById('severityDonut').innerHTML = `
    <div class="donut">
      <svg viewBox="0 0 148 148">
        <circle cx="74" cy="74" r="56" fill="none" stroke="#2a2a2a" stroke-width="16"/>
        <circle cx="74" cy="74" r="56" fill="none" stroke="#ef5350" stroke-width="16" stroke-dasharray="${fLen} ${C - fLen}" stroke-dashoffset="0"/>
        <circle cx="74" cy="74" r="56" fill="none" stroke="#2fe0c4" stroke-width="16" stroke-dasharray="${nLen} ${C - nLen}" stroke-dashoffset="${-fLen}"/>
      </svg>
      <div class="donut-center"><b>${fmt(total)}</b><span>crashes</span></div>
    </div>
    <div class="donut-legend">
      <div class="dl-row"><i class="dot" style="background:#ef5350"></i>Fatal crashes <b>${fmt(fatal)}</b><span class="pct">${fp}%</span></div>
      <div class="dl-row"><i class="dot" style="background:#2fe0c4"></i>Non-fatal crashes <b>${fmt(nonfatal)}</b><span class="pct">${np}%</span></div>
      <div class="muted small">Crashes by outcome, 2024. Not the number of people.</div>
    </div>`;
  }

  function renderTrendChart() {
    const t = D.trend;
    const W = 430, H = 200, L = 46, R = 14, T = 18, B = 30;
    const max = 48000;
    const x = i => L + i * (W - L - R) / (t.length - 1);
    const y = v => T + (1 - v / max) * (H - T - B);
    const pts = t.map((d, i) => [x(i), y(d.crashes)]);
    const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
    const area = line + ` L${x(t.length - 1).toFixed(1)} ${y(0)} L${x(0).toFixed(1)} ${y(0)} Z`;
    let g = '';
    [0, 15000, 30000, 45000].forEach(v => {
      g += `<line x1="${L}" y1="${y(v)}" x2="${W - R}" y2="${y(v)}" stroke="#2e2e2e" stroke-width="1"/>
            <text x="${L - 8}" y="${y(v) + 4}" text-anchor="end" fill="#8f8f8f" font-size="10">${(v / 1000) + 'k'}</text>`;
    });
    let dots = '';
    t.forEach((d, i) => {
      dots += `<circle cx="${x(i)}" cy="${y(d.crashes)}" r="4" fill="#0b0b0b" stroke="#2fe0c4" stroke-width="2.2"/>
               <text x="${x(i)}" y="${y(d.crashes) - 10}" text-anchor="middle" fill="#e6e6e6" font-size="10" font-weight="600">${fmt(d.crashes)}</text>
               <text x="${x(i)}" y="${H - 9}" text-anchor="middle" fill="#9e9e9e" font-size="10">${esc(d.year)}</text>`;
    });
    document.getElementById('trendChart').innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Karnataka crashes by year from 2020 to 2024">
      <defs><linearGradient id="tg" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#2fe0c4" stop-opacity=".38"/><stop offset="1" stop-color="#2fe0c4" stop-opacity="0"/>
      </linearGradient></defs>
      ${g}
      <path d="${area}" fill="url(#tg)"/>
      <path d="${line}" fill="none" stroke="#2fe0c4" stroke-width="2.4" stroke-linejoin="round"/>
      ${dots}
    </svg>`;
  }

  function renderModelPerf() {
    const m = D.model;
    document.getElementById('modelPerf').innerHTML = `
    <div class="perf-grid">
      <div class="perf-box"><b>${m.r2.toFixed(2)}</b><span>R² (leave-one-out)</span></div>
      <div class="perf-box"><b>${m.mae}</b><span>MAE — avg error (crashes)</span></div>
      <div class="perf-box"><b>${m.rmse}</b><span>RMSE</span></div>
      <div class="perf-box"><b>${m.medape}%</b><span>Median error</span></div>
    </div>
    <div class="perf-model"><b>${m.name}</b> — uses ${m.inputs}.</div>
    <div class="callout warn small">Baseline "same as last year": R² ${m.baseline.r2}, MAE ${m.baseline.mae}. It is still the best result and the preferred forecast for 2025.</div>
    <div class="perf-foot"><span class="muted small">Tested on 38 districts, leave-one-out</span><button class="btn small" data-goto="predict">All models →</button></div>`;
  }

  /* ---------------- detail panel ---------------- */
  const ACTIONS = {
    'Over speeding': 'Strict speed enforcement and speed calming on high-speed roads.',
    'Driving on wrong side': 'Barriers and checks against wrong-side driving.',
    'Drunken driving': 'Night-time breath checks near bars and highways.',
    'Jumping red light': 'Signal timing and red-light camera checks.',
    'Use of mobile phone': 'Awareness and enforcement on phone use while driving.',
    'T-Junction': 'Improve T-junction design, signals and signage.',
    'Four arm junction': 'Improve junction layout, signals and lane markings.',
    'Y-Junction': 'Improve Y-junction visibility and signage.',
    'Staggered junction': 'Simplify staggered junctions and add clear markings.',
    'Round about junction': 'Improve roundabout entry lanes and lighting.',
    'Motorised two wheeler': 'Helmet checks and two-wheeler lane discipline.',
    'Pedestrian': 'Safer footpaths, crossings and street lighting.',
    'Car/Jeep/Van/Taxi': 'Seat-belt checks and safe speed campaigns.',
    'Truck/Lorry': 'Truck route, speed and rest-time checks.',
    'Bus': 'Safer bus stops and boarding zones.',
    'Autorickshaw': 'Road-worthiness and lane discipline checks.',
    'Bicycle': 'Protected cycle lanes and reflectors.',
    'E-Rickshaw': 'Safety checks for e-rickshaws on busy roads.',
    'Others': 'Review the most common local crash pattern.'
  };

  function gaugeHtml(score, band) {
    const C = 2 * Math.PI * 44;
    const col = BAND_COLOR[band];
    return `<div class="gauge">
      <svg viewBox="0 0 104 104">
        <circle class="gauge-track" cx="52" cy="52" r="44"/>
        <circle class="gauge-val" cx="52" cy="52" r="44" stroke="${col}" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - score)}"/>
      </svg>
      <div class="gauge-center"><b>${score.toFixed(2)}</b><span>Risk score</span></div>
    </div>`;
  }

  function factorHtml(tag, label, share, cls) {
    return `<div class="factor">
      <div class="factor-lbl"><span class="factor-tag">${tag}</span>${label}</div>
      <div class="factor-val">${share}%</div>
      <div class="factor-bar ${cls}"><i style="width:${Math.max(2, share)}%"></i></div>
    </div>`;
  }

  function pctChg(cur, prev) {
    if (prev === null || prev === undefined || cur === null || cur === undefined || prev === 0) return null;
    return Math.round((cur - prev) / prev * 1000) / 10;
  }

  function chgHtml(cur, prev) {
    const p = pctChg(cur, prev);
    if (p === null) return '<span class="chg flat">—</span>';
    const cls = p > 0 ? 'up' : p < 0 ? 'down' : 'flat';
    const arrow = p > 0 ? '▲' : p < 0 ? '▼' : '■';
    return `<span class="chg ${cls}">${arrow} ${Math.abs(p)}%</span>`;
  }

  function sparkline(trend) {
    const pts = (trend || []).filter(r => r.crashes !== null && r.crashes !== undefined);
    if (pts.length < 2) return '<div class="muted small">No trend data for these years.</div>';
    const W = 300, H = 96, L = 8, R = 8, T = 20, B = 20;
    const vals = pts.map(r => r.crashes);
    const max = Math.max(...vals), min = Math.min(...vals);
    const span = Math.max(1, max - min);
    const x = i => L + i * (W - L - R) / (pts.length - 1);
    const y = v => T + (1 - (v - min) / span) * (H - T - B);
    const line = pts.map((r, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(r.crashes).toFixed(1)).join(' ');
    const area = line + ` L${x(pts.length - 1).toFixed(1)} ${H - B} L${x(0).toFixed(1)} ${H - B} Z`;
    let dots = '';
    pts.forEach((r, i) => {
      dots += `<circle cx="${x(i).toFixed(1)}" cy="${y(r.crashes).toFixed(1)}" r="2.6" fill="#0b0b0b" stroke="#2fe0c4" stroke-width="1.8"/>
        <text x="${x(i).toFixed(1)}" y="${(y(r.crashes) - 6).toFixed(1)}" text-anchor="middle" fill="#e6e6e6" font-size="8.5">${fmt(r.crashes)}</text>
        <text x="${x(i).toFixed(1)}" y="${H - 5}" text-anchor="middle" fill="#9e9e9e" font-size="8.5">${r.year}</text>`;
    });
    return `<svg viewBox="0 0 ${W} ${H}" class="trend-mini" role="img" aria-label="Yearly trend">
      <defs><linearGradient id="spark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2fe0c4" stop-opacity=".3"/><stop offset="1" stop-color="#2fe0c4" stop-opacity="0"/></linearGradient></defs>
      <path d="${area}" fill="url(#spark)"/><path d="${line}" fill="none" stroke="#2fe0c4" stroke-width="2" stroke-linejoin="round"/>${dots}</svg>`;
  }

  function statBox(label, value, cur, prev) {
    const chg = prev === undefined ? '' : `<div>${chgHtml(cur, prev)} <span class="vs">vs 2023</span></div>`;
    return `<div class="st-stat"><span>${label}</span><b>${value}</b>${chg}</div>`;
  }

  function renderPolygonPanel(name) {
    const info = D.polyInfo[name];
    if (!info) { document.getElementById('detailPanel').innerHTML = '<p class="muted">No data for this area.</p>'; return; }
    const units = info.units.map(u => unitMap[u]).filter(Boolean).sort((a, b) => b.risk - a.risk);
    const main = units[0];
    const multi = units.length > 1;
    const title = multi ? name : main.unit;
    const sub = multi ? units.map(u => u.unit).join(' + ') : 'District / unit · Karnataka';
    const forecast = state.mode === 'forecast';
    const value = forecast ? info.predicted2024 : info.crashes2024;
    const valLabel = forecast ? '2024 backtest: predicted crashes' : 'Recorded crashes, 2024';
    const f2024 = main.factors2024 && Object.keys(main.factors2024).length ? main.factors2024 : main.factors;
    const fset = state.factorYear === 2024 ? f2024 : main.factors;
    const c = (fset.cause && fset.cause[0]) || { label: '—', share: 0 };
    const j = (fset.junction && fset.junction[0]) || { label: '—', share: 0 };
    const v = (fset.vehicle && fset.vehicle[0]) || { label: '—', share: 0 };
    const acts = [ACTIONS[c.label], ACTIONS[j.label], ACTIONS[v.label], 'Install CCTV and real-time monitoring.']
      .filter(Boolean).filter((x, i, a) => a.indexOf(x) === i);
    if (info.band === 'High') acts.unshift('Add this area to the priority review list (high model risk band).');

    const unitChips = multi ? `<div class="unit-chips">${units.map(u => `<div class="unit-chip"><b>${u.unit}</b><span>${fmt(forecast ? u.predicted2024 : u.crashes2024)} ${forecast ? 'backtest' : 'recorded'} · risk ${u.risk.toFixed(2)} · rank ${u.rankRisk}</span></div>`).join('')}</div>` : '';
    const err = info.predicted2024 - info.crashes2024;
    const errPct = pctChg(info.predicted2024, info.crashes2024);
    const chg = pctChg(info.crashes2024, info.crashes2023);
    const factorBlock = (g, tag, heading, cls) => `<div class="factor-group-title">${heading}</div>${(fset[g] || []).map(x => factorHtml(tag, x.label, x.share, cls)).join('')}`;
    const blr = info.units.some(u => u.indexOf('Bengaluru') === 0);
    const nearStations = blr ? D.stations.slice(0, 6) : [];
    const stationList = nearStations.length ? `<div class="dp-card">
        <div class="card-head" style="margin-bottom:10px"><h3>Top Bengaluru stations</h3><span class="chip">2018–2022</span></div>
        <div class="near-stations">${nearStations.map(s => `<button type="button" class="near-station" data-station="${esc(s.name)}"><b>${esc(s.name)}</b><span>${fmt(s.total)} crashes · ${(s.fatal / s.total * 100).toFixed(1)}% fatal</span></button>`).join('')}</div>
        <div class="dp-note">Station tables cover 2018–2022 only. Click a row for that station's full profile.</div>
      </div>` : '';

    document.getElementById('detailPanel').innerHTML = `
    <div class="dp-top">
      <div>
        <div class="dp-kicker">${multi ? 'District area' : 'District / unit'}</div>
        <div class="dp-title">${title}</div>
        <div class="dp-sub">${sub}</div>
      </div>
      <span class="badge ${info.band.toLowerCase()}">${info.band} risk</span>
    </div>

    <div class="dp-card">
      <div class="gauge-row">
        ${gaugeHtml(info.risk, info.band)}
        <div class="gauge-info">
          <div class="big">${fmt(value)}</div>
          <div class="lbl">${valLabel}</div>
          <div class="mini">Rank <b>#${info.rankRisk}</b> of 30 areas by risk · <b>#${info.rankCrashes}</b> by crashes 2024<br>Share of Karnataka crashes: <b>${info.stateShare}%</b></div>
        </div>
      </div>
      ${unitChips}
      <div class="st-grid" style="margin-top:12px">
        ${statBox('Crashes 2024', fmt(info.crashes2024), info.crashes2024, info.crashes2023)}
        ${statBox('2024 backtest (model)', fmt(info.predicted2024))}
        ${statBox('Forecast 2025 (preferred: same as 2024)', fmt(info.predicted2025))}
      ${statBox('Lasso research forecast 2025', fmt(info.predicted2025Lasso))}
        ${statBox('Fatal crashes 2024', fmt(info.fatal2024), info.fatal2024, info.fatal2023)}
        ${statBox('Non-fatal crashes 2024', fmt(info.nonfatal2024), info.nonfatal2024, info.nonfatal2023)}
        ${statBox('People killed 2024', fmt(info.killed2024), info.killed2024, info.killed2023)}
        ${statBox('People injured 2024', fmt(info.injured2024), info.injured2024, info.injured2023)}
      </div>
      <div class="leg-row" style="margin-top:10px;font-size:11px;gap:12px;flex-wrap:wrap">
        <span style="display:flex;align-items:center;gap:6px"><i class="dot" style="background:#ef5350"></i>Fatal ${(info.fatal2024 / info.crashes2024 * 100).toFixed(1)}% of crashes</span>
        <span style="display:flex;align-items:center;gap:6px"><i class="dot" style="background:#2fe0c4"></i>Non-fatal ${(info.nonfatal2024 / info.crashes2024 * 100).toFixed(1)}%</span>
        <span class="muted">${(info.killed2024 / info.crashes2024 * 100).toFixed(1)} killed per 100 crashes</span>
      </div>
      <div class="dp-note">Model check: leave-one-out prediction ${fmt(info.predicted2024)} vs actual ${fmt(info.crashes2024)} (${err > 0 ? '+' : ''}${fmt(err)} crashes${errPct === null ? '' : ', ' + (errPct > 0 ? '+' : '') + errPct + '%'}). Risk score is relative, not a probability.${chg === null ? '' : ' Crashes changed ' + (chg > 0 ? '+' : '') + chg + '% vs 2023.'} 2025 forecast: ${fmt(info.predicted2025)} crashes (untested, no comparable 2025 district totals in this release).</div>
    </div>

    <div class="dp-card">
      <div class="card-head" style="margin-bottom:8px"><h3>Crash trend, 2020–2024</h3><span class="chip">Crashes per year</span></div>
      ${sparkline(info.trend)}
      <div class="dp-note">Recorded crashes${multi ? ' for all units in this area' : ''}.${info.units.includes('Vijayanagara') ? ' Vijayanagara has no 2020–2021 figures.' : ''}</div>
    </div>

    <div class="dp-card">
      <div class="card-head" style="margin-bottom:10px"><h3>All contributing factors</h3>
        <div class="fy-toggle">
          <button type="button" class="fy-btn ${state.factorYear === 2023 ? 'active' : ''}" data-fyear="2023">2023</button>
          <button type="button" class="fy-btn ${state.factorYear === 2024 ? 'active' : ''}" data-fyear="2024">2024</button>
        </div>
      </div>
      ${factorBlock('cause', 'Cause', 'Cause of crash', '')}
      ${factorBlock('junction', 'Junction', 'Junction type', 'j')}
      ${factorBlock('vehicle', 'Vehicle', 'Vehicle type involved', 'v')}
      <div class="dp-note">Share of this area${multi ? "'s highest-risk unit (" + esc(main.unit) + ')' : ''} feature table rows for ${state.factorYear}. These counts describe the same year's crashes. They are not model inputs.</div>
    </div>

    <div class="dp-card">
      <div class="card-head" style="margin-bottom:10px"><h3>Recommended safety actions</h3></div>
      <ul class="actions">${acts.map(a => `<li>${a}</li>`).join('')}</ul>
      <div class="dp-note">General suggestions based on the top factors for ${state.factorYear}. Not model output.</div>
    </div>
    ${stationList}`;
  }

  function renderStationPanel(name) {
    const s = stationMap[name];
    if (!s) return;
    const rank = D.stations.findIndex(x => x.name === name) + 1;
    const fShare = (s.fatal / s.total * 100).toFixed(1);
    const nShare = (100 - Number(fShare)).toFixed(1);
    const chg = s.change_pct;
    const chgBadge = chg === null || chg === undefined ? '<span class="chg flat">—</span>' : `<span class="chg ${chg > 0 ? 'up' : chg < 0 ? 'down' : 'flat'}">${chg > 0 ? '▲' : chg < 0 ? '▼' : '■'} ${Math.abs(chg)}%</span>`;
    const years = s.trend || [];
    const rows = years.map(r => `<tr><td>${r.year}</td><td>${fmt(r.crashes)}</td><td>${r.fatal !== null && r.fatal !== undefined ? fmt(r.fatal) : '—'}</td><td>${r.killed !== null && r.killed !== undefined ? fmt(r.killed) : '—'}</td><td>${r.injured !== null && r.injured !== undefined ? fmt(r.injured) : '—'}</td></tr>`).join('');
    document.getElementById('detailPanel').innerHTML = `
    <div class="dp-top">
      <div>
        <div class="dp-kicker">Bengaluru traffic police station</div>
        <div class="dp-title">${esc(s.name)}</div>
        <div class="dp-sub">Approx. location · rank ${rank} of ${D.stations.length} stations by crashes</div>
      </div>
      <span class="badge medium">Station</span>
    </div>

    <div class="dp-card">
      <div class="st-grid">
        <div class="st-stat"><span>Total crashes, 2018–2022</span><b>${fmt(s.total)}</b><div class="vs">${s.cityShare}% of all station crashes</div></div>
        <div class="st-stat"><span>Crashes in 2022</span><b>${s.y2022 !== null && s.y2022 !== undefined ? fmt(s.y2022) : '—'}</b><div>${chgBadge} <span class="vs">vs 2021</span></div></div>
        <div class="st-stat"><span>Fatal crashes, 2018–2022</span><b>${fmt(s.fatal)}</b><div class="vs">${fShare}% of station crashes</div></div>
        <div class="st-stat"><span>People killed, 2018–2022</span><b>${fmt(s.killed)}</b><div class="vs">${(s.killed / s.total * 100).toFixed(1)} per 100 crashes</div></div>
      </div>
      <div class="stack-bar"><i class="f" style="width:${fShare}%"></i><i class="n" style="width:${nShare}%"></i></div>
      <div class="leg-row" style="margin-top:7px;font-size:11px;gap:14px">
        <span style="display:flex;align-items:center;gap:6px"><i class="dot" style="background:#ef5350"></i>Fatal ${fShare}%</span>
        <span style="display:flex;align-items:center;gap:6px"><i class="dot" style="background:#2fe0c4"></i>Non-fatal ${nShare}%</span>
      </div>
    </div>

    <div class="dp-card">
      <div class="card-head" style="margin-bottom:8px"><h3>Yearly record, 2018–2022</h3><span class="chip">Station table</span></div>
      ${sparkline(years.map(r => ({ year: r.year, crashes: r.crashes })))}
      <table class="mini-table">
        <thead><tr><th>Year</th><th>Crashes</th><th>Fatal</th><th>Killed</th><th>Injured</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="dp-note">Rows come from the Bengaluru Traffic Police station tables. The last year is 2022.</div>
    </div>

    <div class="dp-card">
      <div class="card-head" style="margin-bottom:10px"><h3>About this station</h3></div>
      <ul class="actions">
        <li>Rank ${rank} of ${D.stations.length} stations by total crashes in 2018–2022.</li>
        <li>${s.fatal >= 200 ? 'High fatal crash count — add to the station review list.' : s.fatal >= 120 ? 'Moderate fatal crash count — review the top crash spots.' : 'Check the top crash spots inside this station area.'}</li>
        <li>Station tables have no cause, junction or vehicle breakdown.</li>
      </ul>
      <div class="dp-actions">
        <button type="button" class="btn small" data-poly="Bangalore">Open Bengaluru City district</button>
      </div>
      <div class="dp-note">The ML risk prediction is district-level. This panel shows recorded station totals, not a model forecast. Dot position is an approximate locality centre.</div>
    </div>`;
  }

  function renderDetail() {
    if (state.selected.type === 'station') renderStationPanel(state.selected.name);
    else renderPolygonPanel(state.selected.name);
  }

  /* ---------------- map ---------------- */
  let map, riskLayer, histLayer, stationLayer, hotspotLayer, labelsLayer, heatLayer, blackspotLayer;
  let baseDark, baseRef, roadLayer, baseStreets, baseSat, baseKind = 'dark';
  let riskGeo = {};
  const metricMax = {};

  /* ---------------- crash heat layer (approximate points) ---------------- */
  function makeHeatLayer(districtPts, stationPts) {
    return L.Layer.extend({
      onAdd: function (m) {
        this._map = m;
        this._canvas = L.DomUtil.create('canvas', 'leaflet-heat-canvas');
        this._canvas.style.position = 'absolute';
        this._canvas.style.pointerEvents = 'none';
        m.getPanes().overlayPane.appendChild(this._canvas);
        this._scratch = document.createElement('canvas');
        m.on('moveend zoomend resize viewreset', this._schedule, this);
        this._schedule();
      },
      onRemove: function (m) {
        m.off('moveend zoomend resize viewreset', this._schedule, this);
        cancelAnimationFrame(this._frame);
        this._frame = null;
        if (this._canvas && this._canvas.parentNode) this._canvas.parentNode.removeChild(this._canvas);
        this._canvas = null;
        this._scratch = null;
      },
      _schedule: function () {
        if (this._frame != null) return;
        this._frame = requestAnimationFrame(() => { this._frame = null; this._reset(); });
      },
      _reset: function () {
        if (!this._map || !this._canvas) return;
        const size = this._map.getSize();
        if (!size.x || !size.y) return;
        L.DomUtil.setPosition(this._canvas, this._map.containerPointToLayerPoint([0, 0]));
        const cv = this._canvas;
        if (cv.width !== size.x || cv.height !== size.y || !cv.style.width) {
          cv.width = size.x; cv.height = size.y;
          cv.style.width = size.x + 'px'; cv.style.height = size.y + 'px';
          this._scratch.width = size.x; this._scratch.height = size.y;
        }
        const ctx = cv.getContext('2d');
        ctx.clearRect(0, 0, size.x, size.y);
        const zoom = this._map.getZoom();
        const city = zoom >= 10.5;
        const pts = city ? stationPts : districtPts;
        const scale = Math.max(0.35, Math.min(2.4, Math.pow(2, (zoom - 11.5) * 0.42)));
        const octx = this._scratch.getContext('2d', { willReadFrequently: true });
        octx.clearRect(0, 0, size.x, size.y);
        pts.forEach(p => {
          const pt = this._map.latLngToContainerPoint([p.lat, p.lon]);
          const r = (city ? (16 + 30 * p.w) : (22 + 46 * p.w)) * scale;
          if (pt.x < -r || pt.y < -r || pt.x > size.x + r || pt.y > size.y + r) return;
          const g = octx.createRadialGradient(pt.x, pt.y, 0, pt.x, pt.y, r);
          g.addColorStop(0, 'rgba(0,0,0,0.55)');
          g.addColorStop(1, 'rgba(0,0,0,0)');
          octx.fillStyle = g;
          octx.beginPath(); octx.arc(pt.x, pt.y, r, 0, Math.PI * 2); octx.fill();
        });
        const img = octx.getImageData(0, 0, size.x, size.y);
        const d = img.data;
        for (let i = 0; i < d.length; i += 4) {
          const a = d[i + 3];
          if (!a) continue;
          const t = Math.min(1, a / 135);
          let r, g, b;
          if (t < 0.5) {
            const u = t / 0.5;
            r = 47 + (245 - 47) * u; g = 224 + (185 - 224) * u; b = 196 + (66 - 196) * u;
          } else {
            const u = (t - 0.5) / 0.5;
            r = 245 + (239 - 245) * u; g = 185 + (83 - 185) * u; b = 66 + (80 - 66) * u;
          }
          d[i] = r; d[i + 1] = g; d[i + 2] = b; d[i + 3] = Math.min(255, 30 + t * 195);
        }
        ctx.putImageData(img, 0, 0);
      }
    });
  }

  /* ---------------- click card: latest record ---------------- */
  const POPUP_OPTS = { className: 'incident-pop', maxWidth: 336, minWidth: 280, maxHeight: 500, autoPanPadding: [16, 16] };
  const COAST_POLYS = ['Dakshina Kannada', 'Udupi', 'Uttara Kannada'];
  function popupPhoto(src, alt) {
    return `<div class="ipop-photo"><img src="${src}" alt="${esc(alt)}" loading="lazy"><span>Illustration · not a real crash photo</span></div>`;
  }
  function polyPopupHtml(name) {
    const info = D.polyInfo[name];
    if (!info) return '';
    const units = info.units.map(u => unitMap[u]).filter(Boolean).sort((a, b) => b.risk - a.risk);
    const main = units[0];
    const f = (main && main.factors2024 && Object.keys(main.factors2024).length ? main.factors2024 : (main && main.factors) || {});
    const topVal = g => (f[g] && f[g][0]) ? `${esc(f[g][0].label)} <em>${f[g][0].share}%</em>` : '—';
    const chg = pctChg(info.crashes2024, info.crashes2023);
    const years = (info.trend || []).map(r => r.crashes === null || r.crashes === undefined ? '—' : fmt(r.crashes)).join(' → ');
    const isCoast = COAST_POLYS.includes(name);
    const isCity = name === 'Bangalore' || name === 'Bengaluru Rural';
    const img = isCoast ? 'assets/incident-coast.svg' : isCity ? 'assets/incident-city.svg' : 'assets/incident-highway.svg';
    const alt = isCoast ? 'Coastal road in Karnataka (illustration)' : isCity ? 'Bengaluru city traffic (illustration)' : 'Karnataka highway traffic (illustration)';
    const multi = info.units.length > 1;
    return `<div class="ipop">
      <div class="ipop-head">
        <div><div class="ipop-kicker">${multi ? 'District area' : 'District / unit'}${state.mode === 'forecast' ? ' · 2024 backtest mode' : ''}</div><div class="ipop-title">${esc(name)}</div></div>
        <span class="badge ${info.band.toLowerCase()}">${info.band} risk</span>
      </div>
      ${popupPhoto(img, alt)}
      <div class="ipop-sec">Latest record · 2024</div>
      <div class="ipop-big">${fmt(info.crashes2024)}<span> crashes recorded</span></div>
      <div class="ipop-grid">
        <div><b>${fmt(info.fatal2024)}</b><span>fatal crashes</span></div>
        <div><b>${fmt(info.killed2024)}</b><span>people killed</span></div>
        <div><b>${fmt(info.injured2024)}</b><span>people injured</span></div>
        <div><b class="${chg > 0 ? 'up' : chg < 0 ? 'down' : ''}">${chg === null ? '—' : (chg > 0 ? '+' : '') + chg + '%'}</b><span>vs 2023</span></div>
      </div>
      <div class="ipop-facts">
        <div><span>2024 backtest (model)</span><b>${fmt(info.predicted2024)}</b></div>
        <div><span>Forecast 2025 (preferred: same as 2024)</span><b>${fmt(info.predicted2025)}</b></div><div><span>Lasso research forecast 2025</span><b>${fmt(info.predicted2025Lasso)}</b></div>
        <div><span>Top cause, 2024</span><b>${topVal('cause')}</b></div>
        <div><span>Common junction, 2024</span><b>${topVal('junction')}</b></div>
        <div><span>Main vehicle, 2024</span><b>${topVal('vehicle')}</b></div>
      </div>
      <div class="ipop-note">Crashes by year, 2020–2024: ${years}. Units: ${esc(info.units.join(' + '))}. Top-factor % = share of this area's cause, junction or vehicle rows. Source: yearly KSP totals; no single-incident records or photos.</div>
    </div>`;
  }
  function stationPopupHtml(name) {
    const s = stationMap[name];
    if (!s) return '';
    const rank = D.stations.findIndex(x => x.name === name) + 1;
    const fShare = (s.fatal / s.total * 100).toFixed(1);
    const chg = s.change_pct;
    const tr = s.trend || [];
    const last = tr.slice().reverse().find(r => r.crashes !== null && r.crashes !== undefined) || {};
    const yearsLine = tr.map(r => r.crashes === null || r.crashes === undefined ? '—' : fmt(r.crashes)).join(' → ');
    const hasChg = chg !== null && chg !== undefined;
    return `<div class="ipop">
      <div class="ipop-head">
        <div><div class="ipop-kicker">Bengaluru traffic police station</div><div class="ipop-title">${esc(s.name)}</div></div>
        <span class="badge medium">Station</span>
      </div>
      ${popupPhoto('assets/incident-city.svg', 'Bengaluru city traffic (illustration)')}
      <div class="ipop-sec">Latest record · ${last.year || '2022'}</div>
      <div class="ipop-big">${last.crashes !== undefined ? fmt(last.crashes) : '—'}<span> crashes recorded</span></div>
      <div class="ipop-grid">
        <div><b>${last.fatal !== undefined ? fmt(last.fatal) : '—'}</b><span>fatal crashes</span></div>
        <div><b>${last.killed !== undefined ? fmt(last.killed) : '—'}</b><span>people killed</span></div>
        <div><b>${last.injured !== undefined ? fmt(last.injured) : '—'}</b><span>people injured</span></div>
        <div><b class="${hasChg && chg > 0 ? 'up' : hasChg && chg < 0 ? 'down' : ''}">${hasChg ? (chg > 0 ? '+' : '') + chg + '%' : '—'}</b><span>vs 2021</span></div>
      </div>
      <div class="ipop-facts">
        <div><span>Total crashes, 2018–2022</span><b>${fmt(s.total)}</b></div>
        <div><span>Fatal share</span><b>${fShare}%</b></div>
        <div><span>Rank by crashes</span><b>#${rank} of ${D.stations.length}</b></div>
        <div><span>Share of city crashes</span><b>${s.cityShare}%</b></div>
      </div>
      <div class="ipop-note">Crashes by year, 2018–2022: ${yearsLine}. Station totals from the Bengaluru Traffic Police tables (last year 2022). Dot position is an approximate locality centre. The tables have no cause or junction breakdown.</div>
      <div class="ipop-foot">Full profile is open in the side panel.</div>
    </div>`;
  }

  const METRICS = {
    risk: { type: 'band', title: 'Accident risk band (model)' },
    crashes2024: { type: 'heat', title: 'Recorded crashes, 2024', value: n => D.polyInfo[n].crashes2024 },
    predicted2024: { type: 'heat', title: '2024 backtest (predicted crashes)', value: n => D.polyInfo[n].predicted2024 },
    predicted2025: { type: 'heat', title: 'Forecast 2025 (predicted crashes)', value: n => D.polyInfo[n].predicted2025 },
    change: { type: 'change', title: 'Crash change, 2024 vs 2023', value: n => pctChg(D.polyInfo[n].crashes2024, D.polyInfo[n].crashes2023) || 0 },
    fatal2024: { type: 'heat', title: 'Fatal crashes, 2024', value: n => D.polyInfo[n].fatal2024 },
    killed2024: { type: 'heat', title: 'People killed, 2024', value: n => D.polyInfo[n].killed2024 },
    injured2024: { type: 'heat', title: 'People injured, 2024', value: n => D.polyInfo[n].injured2024 }
  };
  const historyYears = D.trend.map(row => row.year);
  for (const year of historyYears) {
    if (year === 2024) continue;
    METRICS['crashes' + year] = {
      type: 'heat', title: `Recorded crashes, ${year}`,
      value: name => D.polyInfo[name].trend.find(row => row.year === year)?.crashes ?? null
    };
  }

  function historicalYear() {
    return historyYears.find(year => state.metric === 'crashes' + year);
  }

  function mix(c1, c2, t) {
    const p = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
    const a = p(c1), b = p(c2);
    return `rgb(${Math.round(a[0] + (b[0] - a[0]) * t)},${Math.round(a[1] + (b[1] - a[1]) * t)},${Math.round(a[2] + (b[2] - a[2]) * t)})`;
  }
  function heatColor(t) {
    t = Math.max(0, Math.min(1, t));
    return t < 0.5 ? mix('#4a3a12', '#f5b942', t / 0.5) : mix('#f5b942', '#ef5350', (t - 0.5) / 0.5);
  }
  function changeColor(p) {
    const t = Math.max(-30, Math.min(30, p)) / 30;
    return t >= 0 ? mix('#3a3a3a', '#ef5350', t) : mix('#3a3a3a', '#2ecc8f', -t);
  }
  function metricMaxVal(key) {
    if (historicalYear()) {
      if (metricMax.historical === undefined) {
        metricMax.historical = Math.max(1, ...Object.values(D.polyInfo).flatMap(p => p.trend.map(row => row.crashes ?? 0)));
      }
      return metricMax.historical;
    }
    if (metricMax[key] === undefined) {
      const m = METRICS[key];
      metricMax[key] = Math.max(1, ...Object.keys(D.polyInfo).map(n => m.value(n)));
    }
    return metricMax[key];
  }
  function stationColor(s) {
    const share = s.fatal / s.total;
    return share >= 0.2 ? '#ef5350' : share >= 0.12 ? '#f5b942' : '#2fe0c4';
  }

  function polyValue(name, mode) {
    const info = D.polyInfo[name];
    if (!info) return 0;
    return mode === 'forecast' ? info.predicted2024 : info.crashes2024;
  }

  function riskStyle(feature) {
    const name = feature.properties.name;
    const info = D.polyInfo[name];
    const sel = state.selected.type === 'poly' && state.selected.name === name;
    const city = state.area === 'bengaluru';
    const meta = METRICS[state.metric] || METRICS.risk;
    let fill = '#2a2a2a';
    if (info) {
      if (meta.type === 'band') fill = BAND_COLOR[info.band];
      else if (meta.type === 'change') fill = changeColor(meta.value(name));
      else if (meta.value(name) !== null) fill = heatColor(meta.value(name) / metricMaxVal(state.metric));
    }
    const strong = meta.type !== 'band';
    const fade = (baseKind === 'streets' || baseKind === 'satellite') ? 0.35 : 1;
    return {
      fillColor: fill,
      fillOpacity: (sel ? (city ? 0.1 : (strong ? 0.9 : 0.78)) : (city ? 0.04 : (strong ? 0.68 : 0.48))) * fade,
      color: sel ? '#a9fff0' : '#0b0b0b',
      weight: sel ? 2.6 : (city ? 0.7 : 1.1)
    };
  }

  function refreshRiskStyles() {
    if (!riskLayer) return;
    riskLayer.setStyle(riskStyle);
  }

  function tooltipHtml(name) {
    const info = D.polyInfo[name] || {};
    const chg = pctChg(info.crashes2024, info.crashes2023);
    const year = historicalYear();
    const count = info.trend?.find(row => row.year === year)?.crashes;
    return `<div class="tip-title">${esc(name)}</div>
      <div class="tip-grid">
        ${year && year !== 2024 ? `<span>Recorded crashes ${year}</span><b>${count == null ? 'Unavailable' : fmt(count)}</b>` : ''}
        <span>Recorded crashes 2024</span><b>${fmt(info.crashes2024)}</b>
        <span>vs 2023</span><b>${chg === null ? '—' : (chg > 0 ? '+' : '') + chg + '%'}</b>
        <span>2024 backtest (model)</span><b>${fmt(info.predicted2024)}</b>
        <span>Forecast 2025 (preferred: same as 2024)</span><b>${fmt(info.predicted2025)}</b><span>Lasso research forecast 2025</span><b>${fmt(info.predicted2025Lasso)}</b>
        <span>Fatal crashes</span><b>${fmt(info.fatal2024)}</b>
        <span>People killed</span><b>${fmt(info.killed2024)}</b>
        <span>People injured</span><b>${fmt(info.injured2024)}</b>
        <span>Risk score</span><b>${info.risk !== undefined ? info.risk.toFixed(2) + ' · ' + info.band : '—'}</b>
      </div>
      <div class="tip-foot">${info.units ? esc(info.units.join(' + ')) + ' · ' : ''}click for the full profile</div>`;
  }

  function renderLegend() {
    const el = document.getElementById('mapLegend');
    if (!el) return;
    const meta = METRICS[state.metric] || METRICS.risk;
    let html = `<button class="ov-title ov-toggle" type="button" data-ov-toggle aria-expanded="true"><span>${meta.title}</span><i class="ov-caret"></i></button><div class="ov-body">`;
    if (meta.type === 'band') {
      const c = { High: 0, Medium: 0, Low: 0 };
      Object.values(D.polyInfo).forEach(p => { c[p.band] = (c[p.band] || 0) + 1; });
      html += `<div class="leg-row"><i class="dot high"></i>High risk (score ≥ 0.70)<b class="leg-count">${c.High}</b></div>
        <div class="leg-row"><i class="dot medium"></i>Medium risk (0.40 – 0.70)<b class="leg-count">${c.Medium}</b></div>
        <div class="leg-row"><i class="dot low"></i>Low risk (below 0.40)<b class="leg-count">${c.Low}</b></div>
        <div class="leg-note">Risk score = percentile of the model's 2024 backtest (leave-one-out) predictions across 38 units. Counts are district areas on the map.</div>`;
    } else if (meta.type === 'change') {
      html += `<div class="legend-scale"><span>−30%</span><i style="background:linear-gradient(90deg,#2ecc8f,#3a3a3a,#ef5350)"></i><span>+30%</span></div>
        <div class="leg-row"><i class="dot" style="background:#2ecc8f"></i>Fewer crashes than 2023</div>
        <div class="leg-row"><i class="dot" style="background:#ef5350"></i>More crashes than 2023</div>
        <div class="leg-note">Change in recorded crashes, 2024 vs 2023, per district area.</div>`;
    } else {
      const year = historicalYear();
      const description = year
        ? `Recorded KSP district/unit counts for ${year}, grouped by 2011 boundaries. The colour scale is fixed across years. Grey marks unavailable totals. Circles and hotspots show 2024.`
        : state.metric === 'predicted2024' ? '2024 leave-one-out Lasso backtest.'
          : state.metric === 'predicted2025' ? '2025 preferred forecast uses the previous-year baseline. The district panel includes the Lasso research forecast.'
            : 'Recorded KSP totals for 2024.';
      html += `<div class="legend-scale"><span>0</span><i style="background:linear-gradient(90deg,#4a3a12,#f5b942,#ef5350)"></i><span>${fmt(metricMaxVal(state.metric))}</span></div>
        <div class="leg-note">Dark = lower value, red = higher value, in district areas. ${description}</div>`;
    }
    html += `<div class="leg-sep"></div>
      <div class="leg-note" style="margin-top:0">Layers and counts are in the Map Layers box. Station dots: red ≥20% fatal share, amber 12–20%, teal below 12%. Crash heat: district totals for 2024 at state view; station totals for 2018–2022 at city zoom. Different periods — do not compare directly.</div></div>`;
    const wasCollapsed = el.classList.contains('collapsed');
    el.innerHTML = html;
    if (wasCollapsed) { el.classList.add('collapsed'); const b = el.querySelector('[data-ov-toggle]'); if (b) b.setAttribute('aria-expanded', 'false'); }
  }

  function selectPoly(name) {
    const units = D.polyInfo[name]?.units || [];
    if (units.length && !units.includes(state.unit)) state.unit = units[0];
    state.selected = { type: 'poly', name };
    refreshRiskStyles();
    renderDetail();
  }

  function selectStation(name) {
    state.selected = { type: 'station', name };
    refreshRiskStyles();
    renderDetail();
  }

  function setLayerOn(key, on) {
    if (key === 'roads') {
      const cb = document.querySelector('.map-overlay input[data-layer="roads"]');
      if (!cb || !map) return;
      cb.checked = on;
      applyBase();
      return;
    }
    const cb = document.querySelector(`.map-overlay input[data-layer="${key}"]`);
    const layerMap = { risk: riskLayer, hist: histLayer, hotspots: hotspotLayer, labels: labelsLayer, stations: stationLayer, heat: heatLayer, blackspots: blackspotLayer };
    const layer = layerMap[key];
    if (!cb || !layer || !map) return;
    cb.checked = on;
    if (on) { if (!map.hasLayer(layer)) layer.addTo(map); }
    else if (map.hasLayer(layer)) map.removeLayer(layer);
  }

  function chooseSearch(type, key) {
    if (type === 'poly' && Object.hasOwn(unitMap, key)) state.unit = key;
    if (!map) return;
    if (type === 'station') {
      const s = stationMap[key];
      if (!s) return;
      setLayerOn('stations', true);
      selectStation(key);
      map.setView([s.lat, s.lon], 14);
      return;
    }
    const poly = D.polyInfo[key] ? key : Object.keys(D.polyInfo).find(p => (D.polyInfo[p].units || []).includes(key));
    if (!poly) return;
    setLayerOn('risk', true);
    selectPoly(poly);
    if (riskGeo[poly] && riskGeo[poly].getBounds) map.fitBounds(riskGeo[poly].getBounds(), { padding: [24, 24] });
  }

  function initSearch() {
    const input = document.getElementById('mapSearch');
    const box = document.getElementById('searchResults');
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', 'searchResults');
    input.setAttribute('aria-expanded', 'false');
    box.setAttribute('role', 'listbox');
    const items = [];
    Object.keys(D.polyInfo).forEach(n => {
      items.push({ type: 'poly', key: n, label: n, sub: 'District area · ' + D.polyInfo[n].units.join(' + '), terms: [n].concat(D.polyInfo[n].units) });
    });
    D.stations.forEach(s => items.push({ type: 'station', key: s.name, label: s.name + ' station', sub: 'Bengaluru station · 2018–2022 crashes: ' + fmt(s.total), terms: [s.name, s.name + ' station'] }));
    let hits = [];
    let active = -1;
    function setActive(index) {
      const options = box.querySelectorAll('.search-item');
      if (!options.length) { active = -1; input.removeAttribute('aria-activedescendant'); return; }
      active = (index + options.length) % options.length;
      options.forEach((option, i) => {
        const selected = i === active;
        option.id = 'mapSearchOption-' + i;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', String(selected));
        option.classList.toggle('active', selected);
      });
      input.setAttribute('aria-activedescendant', options[active].id);
      options[active].scrollIntoView({ block: 'nearest' });
    }
    function close() {
      box.hidden = true;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
      active = -1;
    }
    function update() {
      const q = input.value.trim().toLowerCase();
      active = -1;
      input.removeAttribute('aria-activedescendant');
      if (!q) { box.hidden = true; box.innerHTML = ''; input.setAttribute('aria-expanded', 'false'); hits = []; return; }
      hits = items.filter(it => it.terms.some(t => String(t).toLowerCase().includes(q))).slice(0, 8);
      box.innerHTML = hits.length
        ? hits.map((h, i) => `<button type="button" class="search-item" id="mapSearchOption-${i}" role="option" aria-selected="false" data-h="${i}"><b>${esc(h.label)}</b><span>${esc(h.sub)}</span></button>`).join('')
        : '<div class="search-empty">No match. Try a district, unit or station name.</div>';
      box.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }
    function choose(index) {
      const h = hits[index];
      if (!h) return;
      chooseSearch(h.type, h.key);
      input.value = h.type === 'station' ? h.key : h.label;
      close();
    }
    input.addEventListener('input', update);
    input.addEventListener('focus', update);
    input.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        if (!box.hidden) { event.preventDefault(); close(); }
      } else if (event.key === 'ArrowDown' && !box.hidden && hits.length) {
        event.preventDefault(); setActive(active + 1);
      } else if (event.key === 'ArrowUp' && !box.hidden && hits.length) {
        event.preventDefault(); setActive(active < 0 ? hits.length - 1 : active - 1);
      } else if (event.key === 'Enter' && !box.hidden && active >= 0) {
        event.preventDefault(); choose(active);
      }
    });
    box.addEventListener('click', e => {
      const b = e.target.closest('.search-item');
      if (!b) return;
      choose(Number(b.dataset.h));
    });
    document.addEventListener('click', e => { if (!e.target.closest('.search-box')) close(); });
  }

  function applyBase() {
    if (!map) return;
    [baseDark, baseRef, roadLayer, baseStreets, baseSat].forEach(l => { if (l && map.hasLayer(l)) map.removeLayer(l); });
    const cb = document.querySelector('.map-overlay input[data-layer="roads"]');
    const roadsOn = cb ? cb.checked : true;
    if (cb) cb.disabled = baseKind === 'streets';
    if (baseKind === 'streets') {
      baseStreets.addTo(map);
    } else if (baseKind === 'satellite') {
      baseSat.addTo(map);
      if (roadsOn) roadLayer.addTo(map);
    } else {
      baseDark.addTo(map);
      baseRef.addTo(map);
      if (roadsOn) roadLayer.addTo(map);
    }
    refreshRiskStyles();
  }

  function initMap() {
    map = L.map('map', {
      zoomControl: false,
      attributionControl: true,
      scrollWheelZoom: false,
      minZoom: 5,
      maxZoom: 17
    }).setView([14.8, 76.2], 7);

    baseDark = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
      attribution: 'Dark base &copy; Esri &mdash; Esri, DeLorme, NAVTEQ',
      maxZoom: 19
    });
    baseRef = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19
    });
    roadLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}', {
      attribution: 'Roads &copy; Esri',
      maxZoom: 19
    });
    baseStreets = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}', {
      attribution: 'Street map &copy; Esri &mdash; Esri, HERE, Garmin, OSM contributors',
      maxZoom: 19
    });
    baseSat = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      attribution: 'Imagery &copy; Esri &mdash; Esri, Maxar, Earthstar Geographics',
      maxZoom: 19
    });
    applyBase();
    L.control.zoom({ position: 'topright' }).addTo(map);
    L.control.scale({ imperial: false, position: 'bottomright' }).addTo(map);

    /* risk choropleth */
    riskLayer = L.geoJSON(GEO, {
      style: riskStyle,
      onEachFeature: function (feature, layer) {
        const name = feature.properties.name;
        riskGeo[name] = layer;
        layer.bindTooltip(function () { return tooltipHtml(name); }, { sticky: true, className: 'info-tip', opacity: 1 });
        layer.bindPopup(function () { return polyPopupHtml(name); }, POPUP_OPTS);
        layer.on('mouseover', function () {
          if (riskGeo[name]) riskGeo[name].setStyle({ weight: 2.4, color: '#7fe7d4' });
        });
        layer.on('mouseout', function () { layer.setStyle(riskStyle(feature)); });
        layer.on('click', function () { selectPoly(name); });
      }
    }).addTo(map);

    /* area name labels */
    labelsLayer = L.layerGroup();
    Object.keys(D.polyInfo).forEach(name => {
      const c = D.polyCenters[name];
      if (!c || c.lat === undefined) return;
      L.marker([c.lat, c.lon], {
        icon: L.divIcon({ className: 'district-label-icon', html: `<span>${esc(name)}</span>`, iconSize: [0, 0] }),
        interactive: false, keyboard: false
      }).addTo(labelsLayer);
    });
    labelsLayer.addTo(map);

    /* historical crashes (sized circles at polygon centres) */
    histLayer = L.layerGroup();
    const maxCrashes = Math.max(...Object.values(D.polyInfo).map(p => p.crashes2024));
    Object.entries(D.polyCenters).forEach(([name, c]) => {
      const info = D.polyInfo[name];
      if (!info || !c || c.lat === undefined) return;
      const r = 3 + 15 * Math.sqrt(info.crashes2024 / maxCrashes);
      const m = L.circleMarker([c.lat, c.lon], {
        radius: r, color: '#6bb8f5', weight: 1, fillColor: '#6bb8f5', fillOpacity: 0.16
      });
      m.bindTooltip(`<div class="tip-title">${esc(name)}</div><div class="tip-grid"><span>Recorded crashes 2024</span><b>${fmt(info.crashes2024)}</b><span>Fatal crashes</span><b>${fmt(info.fatal2024)}</b><span>People killed</span><b>${fmt(info.killed2024)}</b><span>Circle size</span><b>total crashes</b></div><div class="tip-foot">click for the recent record card and full profile</div>`, { className: 'info-tip', opacity: 1 });
      m.bindPopup(function () { return polyPopupHtml(name); }, POPUP_OPTS);
      m.on('click', () => selectPoly(name));
      m.addTo(histLayer);
    });
    histLayer.addTo(map);

    function groupMapTargets(items, zoom, spacing = 48) {
      const groups = items.map(item => [{ item, pixel: map.project(item.point, zoom) }]);
      function extent(group) {
        return group.reduce((box, entry) => ({
          left: Math.min(box.left, entry.pixel.x), right: Math.max(box.right, entry.pixel.x),
          top: Math.min(box.top, entry.pixel.y), bottom: Math.max(box.bottom, entry.pixel.y)
        }), { left: Infinity, right: -Infinity, top: Infinity, bottom: -Infinity });
      }
      let merged = true;
      while (merged) {
        merged = false;
        for (let i = 0; i < groups.length && !merged; i++) {
          const a = extent(groups[i]);
          for (let j = i + 1; j < groups.length; j++) {
            const b = extent(groups[j]);
            const dx = Math.max(0, a.left - b.right, b.left - a.right);
            const dy = Math.max(0, a.top - b.bottom, b.top - a.bottom);
            if (Math.hypot(dx, dy) < spacing) {
              groups[i].push(...groups[j]);
              groups.splice(j, 1);
              merged = true;
              break;
            }
          }
        }
      }
      return groups.map(group => group.map(entry => entry.item));
    }

    /* Nearby high-risk areas group at low zoom so map targets remain reachable. */
    hotspotLayer = L.layerGroup();
    const hotspotMarkers = D.hotspots.map(h => {
      const icon = L.divIcon({
        className: 'hotspot-marker',
        html: '<span class="halo"></span><span class="core"></span>',
        iconSize: [30, 30],
        iconAnchor: [15, 15]
      });
      const m = L.marker([h.lat, h.lon], { icon, title: h.name + ' high-risk area', zIndexOffset: 500 });
      m.bindTooltip(`<div class="tip-title">${esc(h.name)} hotspot</div><div class="tip-grid"><span>Risk score</span><b>${h.risk.toFixed(2)} · ${h.band}</b><span>Recorded crashes 2024</span><b>${fmt(h.crashes2024)}</b><span>Predicted 2024</span><b>${fmt(h.predicted)}</b><span>Units</span><b>${esc(h.units.join(' + '))}</b></div><div class="tip-foot">High-risk area · click for the recent record card</div>`, { className: 'info-tip', opacity: 1 });
      m.bindPopup(function () { return polyPopupHtml(h.name); }, POPUP_OPTS);
      m.on('click', () => selectPoly(h.name));
      return { point: m.getLatLng(), marker: m, hotspot: h };
    });
    let hotspotZoom;
    function refreshHotspots() {
      const zoom = map.getZoom();
      if (zoom === hotspotZoom) return;
      hotspotZoom = zoom;
      hotspotLayer.clearLayers();
      for (const group of groupMapTargets(hotspotMarkers, zoom)) {
        if (group.length === 1) { hotspotLayer.addLayer(group[0].marker); continue; }
        const bounds = L.latLngBounds(group.map(item => item.point));
        const title = `${group.length} high-risk areas. Zoom in to inspect.`;
        L.marker(bounds.getCenter(), {
          title,
          icon: L.divIcon({ className: 'hotspot-cluster station-cluster', html: String(group.length), iconSize: [32, 32], iconAnchor: [16, 16] }),
          keyboard: true,
          zIndexOffset: 700
        }).on('click', () => map.fitBounds(bounds, { padding: [24, 24], maxZoom: 12 })).addTo(hotspotLayer);
      }
    }
    refreshHotspots();
    map.on('zoomend', refreshHotspots);
    hotspotLayer.addTo(map);

    /* Bengaluru stations + labels shown on zoom */
    stationLayer = L.layerGroup();
    const stationMarkers = D.stations.map((s, index) => {
      const col = stationColor(s);
      const m = L.circleMarker([s.lat, s.lon], {
        radius: 3.2 + s.share * 5.2, color: '#fff2ef', weight: 0.8, fillColor: col, fillOpacity: 0.92
      });
      m.bindTooltip(() => {
        const chg = s.change_pct;
        return `<div class="tip-title">${esc(s.name)} station</div><div class="tip-grid">
          <span>Crashes 2018–2022</span><b>${fmt(s.total)}</b>
          <span>Crashes 2022</span><b>${s.y2022 !== null ? fmt(s.y2022) : '—'}${chg === null || chg === undefined ? '' : ' (' + (chg > 0 ? '+' : '') + chg + '%)'}</b>
          <span>Fatal crashes</span><b>${fmt(s.fatal)} (${(s.fatal / s.total * 100).toFixed(1)}%)</b>
          <span>People killed</span><b>${fmt(s.killed)}</b>
          <span>Share of city crashes</span><b>${s.cityShare}%</b>
          <span>Rank</span><b>${index + 1} of ${D.stations.length}</b>
        </div><div class="tip-foot">Approx. location · click for the recent record card and full station profile</div>`;
      }, { className: 'info-tip', opacity: 1 });
      m.bindPopup(function () { return stationPopupHtml(s.name); }, POPUP_OPTS);
      m.on('click', () => selectStation(s.name));
      const label = L.marker([s.lat, s.lon], {
        icon: L.divIcon({ className: 'station-label-icon', html: `<span>${esc(s.name)}</span>`, iconSize: [0, 0] }),
        interactive: false, keyboard: false
      });
      return { point: m.getLatLng(), marker: m, label };
    });
    let stationZoom;
    function refreshStationClusters() {
      const zoom = map.getZoom();
      if (zoom === stationZoom) return;
      stationZoom = zoom;
      stationLayer.clearLayers();
      if (zoom >= 12.5) {
        stationMarkers.forEach(s => { stationLayer.addLayer(s.marker); stationLayer.addLayer(s.label); });
        return;
      }
      /* Group nearby points until clickable cluster targets have a 48px gap. */
      for (const stations of groupMapTargets(stationMarkers, zoom)) {
        if (stations.length === 1) { stationLayer.addLayer(stations[0].marker); continue; }
        const bounds = L.latLngBounds(stations.map(s => s.point));
        const title = `${stations.length} police station areas. Zoom in to inspect.`;
        L.marker(bounds.getCenter(), {
          title,
          icon: L.divIcon({ className: 'station-cluster', html: String(stations.length), iconSize: [32, 32], iconAnchor: [16, 16] }),
          keyboard: true,
          zIndexOffset: 700
        }).on('click', () => map.fitBounds(bounds, { padding: [24, 24], maxZoom: 13 })).addTo(stationLayer);
      }
    }
    refreshStationClusters();
    map.on('zoomend', refreshStationClusters);
    stationLayer.addTo(map);

    /* fatal blackspots: top 10 stations by fatal crashes, 2018-2022 */
    blackspotLayer = L.layerGroup();
    D.stations.slice().sort((a, b) => b.fatal - a.fatal).slice(0, 10).forEach((s, i) => {
      const icon = L.divIcon({
        className: 'blackspot-marker',
        html: '<span class="ring"></span>',
        iconSize: [18, 18],
        iconAnchor: [9, 9]
      });
      const m = L.marker([s.lat, s.lon], { icon, title: s.name + ' station fatal-crash ranking', zIndexOffset: 650 });
      m.bindTooltip(`<div class="tip-title">${esc(s.name)} · rank #${i + 1} by fatal crashes</div><div class="tip-grid"><span>Fatal crashes, 2018–2022</span><b>${fmt(s.fatal)}</b><span>Total crashes</span><b>${fmt(s.total)}</b><span>Fatal share</span><b>${(s.fatal / s.total * 100).toFixed(1)}%</b></div><div class="tip-foot">Top 10 stations by fatal crashes (not an official road blackspot list) · click for the recent record card</div>`, { className: 'info-tip', opacity: 1 });
      m.bindPopup(function () { return stationPopupHtml(s.name); }, POPUP_OPTS);
      m.on('click', () => selectStation(s.name));
      m.addTo(blackspotLayer);
    });

    /* crash heat: district totals when zoomed out, station totals when zoomed in (approximate points) */
    const maxCrash = Math.max(...Object.values(D.polyInfo).map(p => p.crashes2024));
    const maxStTotal = Math.max(...D.stations.map(s => s.total));
    const districtPts = Object.entries(D.polyCenters).map(([name, c]) => ({ lat: c.lat, lon: c.lon, w: D.polyInfo[name] ? D.polyInfo[name].crashes2024 / maxCrash : 0 }));
    const stationPts = D.stations.map(s => ({ lat: s.lat, lon: s.lon, w: s.total / maxStTotal }));
    const HeatLayer = makeHeatLayer(districtPts, stationPts);
    heatLayer = new HeatLayer();

    /* hide the layer and legend boxes while a click card is open */
    map.on('popupopen', () => { const w = map.getContainer().closest('.map-wrap'); if (w) w.classList.add('popup-open'); });
    map.on('popupclose', () => { const w = map.getContainer().closest('.map-wrap'); if (w) w.classList.remove('popup-open'); });

    /* show station names and hide area labels when zoomed in */
    function updateZoomClass() {
      map.getContainer().classList.toggle('zoom-near', map.getZoom() >= 12.5);
    }
    map.on('zoomend', updateZoomClass);
    updateZoomClass();

    /* layer toggles */
    const layerMap = { risk: riskLayer, hist: histLayer, hotspots: hotspotLayer, labels: labelsLayer, stations: stationLayer, heat: heatLayer, blackspots: blackspotLayer };
    document.querySelectorAll('.map-overlay input[data-layer]').forEach(cb => {
      cb.addEventListener('change', () => {
        if (cb.dataset.layer === 'roads') { applyBase(); return; }
        const layer = layerMap[cb.dataset.layer];
        if (!layer) return;
        if (cb.checked) layer.addTo(map); else map.removeLayer(layer);
      });
    });

    initSearch();
    renderLegend();
    /* on small screens start with both map boxes folded, so the map stays visible */
    if (window.innerWidth < 720) {
      document.querySelectorAll('.map-wrap .map-overlay').forEach(box => {
        box.classList.add('collapsed');
        const b = box.querySelector('[data-ov-toggle]');
        if (b) b.setAttribute('aria-expanded', 'false');
      });
    }
    setTimeout(() => map.invalidateSize(), 150);
  }

  /* ---------------- collapsible map boxes ---------------- */
  function initOverlayToggles() {
    document.addEventListener('click', e => {
      const b = e.target.closest('[data-ov-toggle]');
      if (!b) return;
      const box = b.closest('.map-overlay');
      if (!box) return;
      const collapsed = box.classList.toggle('collapsed');
      b.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
    });
  }

  /* ---------------- full-screen map ---------------- */
  function toggleFullMap(on) {
    const card = document.querySelector('.map-card');
    if (!card) return;
    const next = on === undefined ? !card.classList.contains('fullscreen') : !!on;
    card.classList.toggle('fullscreen', next);
    document.body.classList.toggle('map-full', next);
    if (map) {
      if (next) map.scrollWheelZoom.enable();
      else map.scrollWheelZoom.disable();
    }
    const btn = document.getElementById('fullMapBtn');
    if (btn) {
      btn.textContent = next ? 'Exit full screen' : 'Full screen';
      btn.setAttribute('aria-pressed', next ? 'true' : 'false');
    }
    if (map) setTimeout(() => map.invalidateSize(), 90);
  }

  /* ---------------- chart lightbox ---------------- */
  function initLightbox() {
    const lb = document.getElementById('chartLightbox');
    if (!lb) return;
    const img = document.getElementById('lightboxImg');
    const cap = document.getElementById('lightboxCap');
    const closeButton = document.getElementById('lightboxClose');
    let trigger;
    function open(src, alt, text) {
      trigger = document.activeElement;
      img.src = src; img.alt = alt || ''; cap.textContent = text || '';
      lb.hidden = false;
      document.body.classList.add('lightbox-open');
      closeButton.focus();
    }
    function close() {
      lb.hidden = true; img.removeAttribute('src');
      document.body.classList.remove('lightbox-open');
      trigger?.focus();
    }
    document.querySelectorAll('.chart-card img').forEach(im => {
      im.addEventListener('click', () => {
        const f = im.closest('.chart-card');
        const fc = f ? f.querySelector('figcaption') : null;
        open(im.src, im.alt, fc ? fc.textContent : '');
      });
      im.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); im.click(); }
      });
    });
    lb.addEventListener('click', e => { if (e.target === lb) close(); });
    closeButton.addEventListener('click', close);
    document.addEventListener('keydown', e => {
      if (lb.hidden) return;
      if (e.key === 'Escape') close();
      if (e.key === 'Tab') { e.preventDefault(); closeButton.focus(); }
    });
  }

  /* ---------------- predict view ---------------- */
  function renderPredictSelect() {
    const sel = document.getElementById('predictSelect');
    sel.innerHTML = D.districts.map(d => `<option value="${esc(d.unit)}">${esc(d.unit)}</option>`).join('');
    sel.value = state.unit;
    sel.addEventListener('change', () => renderPredict(sel.value));
  }

  /* exact linear explanation of the model: prediction = intercept + sum(coef * (x - mean) / scale) */
  function explainHtml(d, server) {
    const e = D.model.explain;
    if (!e) return '';
    const x = [d.crashes2023, d.killed2023, d.injured2023, d.fatal2023, d.nonfatal2023];
    const labels = ['Crashes in 2023', 'People killed in 2023', 'People injured in 2023', 'Fatal crashes in 2023', 'Non-fatal crashes in 2023'];
    const contrib = server ? e.features.map(f => server.contributions.find(row => row.feature === f).contribution)
      : e.features.map((f, j) => e.coef[j] * (x[j] - e.mean[j]) / e.scale[j]);
    const intercept = server?.intercept ?? e.intercept;
    const full = server?.prediction ?? (intercept + contrib.reduce((a, b) => a + b, 0));
    const maxAbs = Math.max(1, ...contrib.map(Math.abs));
    const rows = contrib.map((c, j) => {
      const zero = Math.abs(c) < 0.5;
      const w = Math.min(100, Math.abs(c) / maxAbs * 100);
      const val = zero ? 'no effect' : (c > 0 ? '+' : '−') + fmt(Math.abs(c)) + ' crashes';
      return `<div class="xai-row"><span class="xai-lbl">${labels[j]}</span><b class="${zero ? 'zero' : c > 0 ? 'pos' : 'neg'}">${val}</b><div class="xai-track"><i class="${c >= 0 ? 'pos' : 'neg'}" style="width:${zero ? 0 : Math.max(2, w)}%"></i></div></div>`;
    }).join('');
    const kept = e.features.filter((f, j) => Math.abs(e.coef[j]) > 0.0001).length;
    return `<div class="dp-card xai-card">
      <div class="card-head" style="margin-bottom:8px"><h3>Why this prediction?</h3><span class="chip teal">Exact for this linear model</span></div>
      <div class="xai-formula">Lasso starts at the intercept (<b>${fmt(intercept)}</b> crashes). Each input adds its contribution.</div>
      ${rows}
      <div class="xai-total"><span>Full-model 2024 prediction from 2023 inputs (${esc(MODEL_VER)})</span><b>${fmt(full)} crashes</b></div>
      <div class="dp-note">The bars add up exactly to the full model's prediction: they are the model's own arithmetic, not a guess. Lasso kept ${kept === 1 ? 'only last year\'s total crashes and set the other four inputs to zero' : kept + ' of the 5 inputs and set the rest to zero'}. This explanation uses the Lasso research model trained on all 38 units; the preferred 2025 forecast is the previous-year baseline (same as 2024). The backtest figure comes from the leave-one-out model (each district is predicted without itself), so it can differ from the full-model prediction here. Association, not proof of cause.</div>
    </div>`;
  }

  let predictionRequest = 0;
  async function renderPredict(unit) {
    const sequence = ++predictionRequest;
    const out = document.getElementById('predictResult');
    let d = unitMap[unit], explanation, band;
    if (!d) return;
    let metrics = { RMSE: D.model.rmse, MAE: D.model.mae, MdAPE: D.model.medape };
    if (API) {
      out.innerHTML = '<p class="muted" role="status">Loading district prediction…</p>';
      try {
        const [result, details] = await Promise.all([
          API.product('POST', '/api/predict', { unit }), API.product('POST', '/api/explain', { unit })
        ]);
        if (sequence !== predictionRequest) return;
        explanation = details;
        band = result.backtest_error_band;
        metrics = result.models.explanation_model.metrics_loo;
        d = { ...d, crashes2023: result.recorded_2023, crashes2024: result.recorded_2024,
          predicted2024: result.backtest_2024, predicted2025: result.forecast_2025_preferred,
          predicted2025Lasso: result.forecast_2025_lasso, risk: result.risk, band: result.band };
      } catch (error) {
        if (sequence === predictionRequest) out.innerHTML = `<p class="callout warn" role="alert">${esc(error.message)}</p><button class="btn small" type="button">Retry prediction</button>`;
        if (sequence === predictionRequest) out.querySelector('button').onclick = () => renderPredict(unit);
        return;
      }
    }
    const err = d.predicted2024 - d.crashes2024;
    const errClass = Math.abs(err) <= metrics.MAE ? 'good' : 'bad';
    const f = d.factors;
    const top = [f.cause[0], f.junction[0], f.vehicle[0]];
    const lo = band?.lower ?? Math.max(0, d.predicted2024 - metrics.RMSE);
    const hi = band?.upper ?? d.predicted2024 + metrics.RMSE;
    document.getElementById('predictResult').innerHTML = `
      <div class="dp-top">
        <div>
          <div class="dp-kicker">2024 backtest (leave-one-out)</div>
          <div class="dp-title" style="font-size:19px">${d.unit}</div>
        </div>
        <span class="badge ${d.band.toLowerCase()}">${d.band} risk</span>
      </div>
      <div class="gauge-row" style="margin-top:12px">
        ${gaugeHtml(d.risk, d.band)}
        <div class="gauge-info">
          <div class="big">${fmt(d.predicted2024)}</div>
          <div class="lbl">backtest prediction for 2024</div>
          <div class="mini">Risk score ${d.risk.toFixed(2)} · ${d.band.toLowerCase()} band among 38 units</div>
        </div>
      </div>
      <div class="pr-grid">
        <div class="pr-box"><b>${fmt(d.crashes2023)}</b><span>Input: 2023 crashes</span></div>
        <div class="pr-box"><b>${fmt(d.crashes2024)}</b><span>Actual 2024 crashes</span></div>
        <div class="pr-box ${errClass}"><b>${err > 0 ? '+' : ''}${fmt(err)}</b><span>Backtest error</span></div>
        <div class="pr-box"><b>${fmt(d.predicted2025)}</b><span>Forecast 2025 (preferred: same as 2024)</span></div>
        <div class="pr-box"><b>${fmt(d.predicted2025Lasso)}</b><span>Lasso research forecast 2025</span></div>
      </div>
      <div class="pr-range">
        <span>Error range for the 2024 backtest prediction</span>
        <b>${fmt(lo)} – ${fmt(hi)} crashes</b>
        <div class="pr-range-note">Descriptive error band, not a confidence interval. It extends ± ${fmt(metrics.RMSE)} crashes (2024 backtest RMSE), with a floor of zero. Backtest MAE was ${esc(metrics.MAE)} crashes and median absolute percentage error was ${esc(metrics.MdAPE)}%.</div>
      </div>
      ${explainHtml(d, explanation)}
      <div class="dp-note">Forecast 2025: the preferred forecast is the simple previous-year baseline (same as 2024: ${fmt(d.predicted2025)} crashes), because no trained model beats it in chronological testing. The Lasso research model, trained on 2023 to 2024 pairs and applied to this unit's 2024 totals, forecasts ${fmt(d.predicted2025Lasso)} crashes. Both are untested; this release has no comparable 2025 district totals. Latest data year: 2024 · Forecast target: 2025. Top 2023 factors: ${top[0].label} ${top[0].share}% · ${top[1].label} ${top[1].share}% · ${top[2].label} ${top[2].share}%</div>`;
  }

  function renderModelTable() {
    const rows = D.model.comparison;
    const bestTrained = rows.filter(r => !String(r.model).toLowerCase().includes('same as')).reduce((a, b) => (a && a.MAE <= b.MAE ? a : b), null);
    const head = `<thead><tr><th>Feature set</th><th>Model</th><th class="num">R²</th><th class="num">MAE (crashes)</th><th class="num">RMSE</th><th class="num">Median error %</th></tr></thead>`;
    const body = rows.map(r => {
      const isBase = String(r.model).toLowerCase().includes('same as');
      const isBest = !isBase && bestTrained && r.model === bestTrained.model && r.feature_set === bestTrained.feature_set;
      return `<tr class="${isBase ? 'baseline' : ''}${isBest ? ' best' : ''}">
        <td>${r.feature_set}${isBase ? ' <span class="tag low">best result</span>' : isBest ? ' <span class="tag low">best trained</span>' : ''}</td>
        <td>${r.model}</td>
        <td class="num">${Number(r.R2).toFixed(2)}</td>
        <td class="num">${Number(r.MAE).toFixed(1)}</td>
        <td class="num">${Number(r.RMSE).toFixed(1)}</td>
        <td class="num">${Number(r.median_abs_pct_error).toFixed(1)}</td>
      </tr>`;
    }).join('');
    document.getElementById('modelTable').innerHTML = head + '<tbody>' + body + '</tbody>';
  }

  function renderDistrictTable() {
    const rows = D.districts.slice().sort((a, b) => b.risk - a.risk);
    const head = `<thead><tr><th class="num">#</th><th>District / unit</th><th class="num">Actual 2024</th><th class="num">2024 backtest</th><th class="num">Backtest error</th><th class="num">Risk score</th><th>Band</th><th class="num">Forecast 2025 (preferred)</th><th class="num">Lasso 2025</th></tr></thead>`;
    const body = rows.map((d, i) => {
      const err = d.predicted2024 - d.crashes2024;
      return `<tr>
        <td class="num">${i + 1}</td><td>${d.unit}</td>
        <td class="num">${fmt(d.crashes2024)}</td>
        <td class="num">${fmt(d.predicted2024)}</td>
        <td class="num">${err > 0 ? '+' : ''}${fmt(err)}</td>
        <td class="num">${d.risk.toFixed(2)}</td>
        <td><span class="tag ${d.band.toLowerCase()}">${d.band}</span></td>
        <td class="num">${fmt(d.predicted2025)}</td>
        <td class="num">${fmt(d.predicted2025Lasso)}</td>
      </tr>`;
    }).join('');
    document.getElementById('districtTable').innerHTML = head + '<tbody>' + body + '</tbody>';
  }

  /* ---------------- analytics splits ---------------- */
  function renderSplits() {
    const titles = { cause: 'Cause of crash', junction: 'Junction type', vehicle: 'Vehicle type involved' };
    document.getElementById('splitCards').innerHTML = ['cause', 'junction', 'vehicle'].map(g => {
      const sp = D.splits[g];
      const rows = sp.rows;
      return `<div class="split-col"><h4>${titles[g]} (2024) <span class="muted" style="font-weight:400">— % of ${sp.base}</span></h4>${rows.map(r => `
        <div class="split-row">
          <span>${r.label}</span><b>${fmt(r.accidents)} · ${r.share}% of ${sp.base}</b>
          <div class="track"><i style="width:${Math.max(1.5, Math.sqrt(r.share) * 10)}%"></i></div>
        </div>`).join('')}<div class="dp-note">${g === 'junction' ? 'Based on the ' + fmt(sp.baseTotal) + ' crashes with a recorded junction type. The junction table is not complete.' : 'Based on all ' + fmt(sp.baseTotal) + ' crashes in 2024.'}${g === 'vehicle' ? ' A crash can name more than one vehicle type.' : ''}</div></div>`;
    }).join('');
  }

  function renderSources() {
    const S = D.sources;
    document.getElementById('sourcesList').innerHTML = `
      <li><b>District and unit totals:</b> ${S.district}</li>
      <li><b>Bengaluru station totals:</b> ${S.station}</li>
      <li><b>Cause, junction and vehicle features:</b> KSP report annexures for 2023 and 2024, via OpenCity</li>
      <li><b>Boundaries:</b> ${S.boundaries}</li>
      <li><b>Points:</b> ${S.points}</li>`;
  }

  /* ---------------- admin panel ---------------- */
  function paintNotice(t) {
    ['noticeOverview', 'noticeMap'].forEach(id => {
      const el = document.getElementById(id);
      if (!el) return;
      if (t && t.trim()) { el.hidden = false; el.textContent = t.trim(); }
      else { el.hidden = true; el.textContent = ''; }
    });
  }
  function updateNotice() {
    if (API) {
      API.get('/api/notice').then(d => paintNotice(d && d.text)).catch(() => paintNotice(''));
      return;
    }
    paintNotice(LS.get(AUTH.notice, ''));
  }

  function renderAdminApi() {
    document.getElementById('serverMaintenance').hidden = false;
    refreshMaintenance();
    const usersT = document.getElementById('usersTable'), logT = document.getElementById('logTable');
    const countEl = document.getElementById('accountCount');
    countEl.textContent = 'Loading…';
    document.getElementById('clearLogBtn').hidden = true;
    API.get('/api/admin/users').then(d => {
      const accs = d.users || [];
      countEl.textContent = accs.length + (accs.length === 1 ? ' account' : ' accounts') + ' · server';
      const adminCount = accs.filter(x => x.role === 'admin' && x.is_active).length;
      const rows = accs.map(a => {
        const self = a.email.toLowerCase() === currentUser.email.toLowerCase();
        const canRole = !self && a.is_active && !(a.role === 'admin' && adminCount <= 1);
        return `<tr>
          <td><b>${esc(a.name)}</b>${self ? ' <span class="tag low">you</span>' : ''}${a.is_active ? '' : ' <span class="tag medium">inactive</span>'}</td>
          <td>${esc(a.email)}</td>
          <td><span class="tag ${a.role === 'admin' ? 'medium' : 'low'}">${a.role === 'admin' ? 'Admin' : 'User'}</span></td>
          <td>${a.builtin ? '<span class="protected">Demo account</span>' : '<span class="protected">Server account</span>'}</td>
          <td><div class="account-actions">
            ${canRole ? `<button class="btn small" type="button" data-role-user="${a.id}" data-role="${a.role}">${a.role === 'admin' ? 'Make user' : 'Make admin'}</button>` : '<span class="protected">Role locked</span>'}
            ${self ? '' : `<button class="btn small danger" type="button" data-remove-user="${a.id}" data-email="${esc(a.email)}">Remove</button>`}
          </div></td>
        </tr>`;
      }).join('');
      usersT.innerHTML = `<thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Type</th><th>Actions</th></tr></thead><tbody>${rows || '<tr><td colspan="5" class="muted">No accounts.</td></tr>'}</tbody>`;
    }).catch(e => {
      countEl.textContent = '—';
      usersT.innerHTML = `<tbody><tr><td colspan="5" class="muted">${esc(e.message)}</td></tr></tbody>`;
    });
    API.get('/api/admin/notice').then(d => {
      const noticeText = document.getElementById('noticeText');
      if (!noticeText.dataset.dirty) {
        noticeText.value = d.text || '';
        noticeText.dataset.loaded = 'true';
      }
    }).catch(() => {});
    API.get('/api/admin/audit?limit=40').then(d => {
      const logs = d.entries || [];
      logT.innerHTML = `<thead><tr><th>Time</th><th>Account</th><th>Action</th></tr></thead><tbody>${
        logs.length
          ? logs.map(l => `<tr><td>${esc(new Date(l.time).toLocaleString())}</td><td>${esc(l.user_email || '—')}</td><td>${esc(l.action)}${l.detail ? ' <span class="protected">' + esc(l.detail) + '</span>' : ''}</td></tr>`).join('')
          : '<tr><td colspan="3" class="muted">No activity yet.</td></tr>'}</tbody>`;
    }).catch(e => { logT.innerHTML = `<tbody><tr><td colspan="3" class="muted">${esc(e.message)}</td></tr></tbody>`; });
  }

  async function refreshMaintenance() {
    const status = document.getElementById('maintenanceStatus');
    status.textContent = 'Loading server activity…';
    try {
      const [datasets, jobs, health] = await Promise.all([
        API.get('/api/admin/datasets'), API.get('/api/admin/jobs'), API.get('/api/admin/health')
      ]);
      document.getElementById('reviewDatasets').innerHTML = datasets.datasets.slice(0, 10).map(row =>
        `<li>${esc(row.filename)} · ${esc(row.status)}${row.rows == null ? '' : ` · ${fmt(row.rows)} rows`}</li>`
      ).join('') || '<li>No dataset uploads.</li>';
      document.getElementById('reviewJobs').innerHTML = jobs.jobs.slice(0, 10).map(job =>
        `<li>Job ${esc(job.id)} · ${esc(job.status)} · ${esc(job.requested_at)}</li>`
      ).join('') || '<li>No training jobs.</li>';
      status.textContent = 'Preferred forecast model: ' + (health.active_forecast || 'unavailable');
      const busy = jobs.jobs.some(job => ['queued', 'running'].includes(job.status));
      document.getElementById('startTraining').disabled = busy;
      document.getElementById('promoteBaseline').disabled = busy || health.active_forecast === 'naive-last-year';
      document.getElementById('rollbackBaseline').disabled = busy || !health.active_forecast || health.active_forecast === 'naive-last-year';
    } catch (error) {
      status.textContent = error.message;
    }
  }

  function bindAdminEventsApi() {
    const noticeText = document.getElementById('noticeText');
    noticeText.addEventListener('input', () => { noticeText.dataset.dirty = 'true'; });
    document.getElementById('refreshMaintenance').addEventListener('click', refreshMaintenance);
    const actions = [
      ['startTraining', '/api/admin/training', undefined, 'Run training on the currently published data?'],
      ['promoteBaseline', '/api/admin/models/promote', { model_id: 'naive-last-year', reason: 'Selected in the admin panel' }, 'Promote the previous-year baseline?'],
      ['rollbackBaseline', '/api/admin/models/rollback', { model_id: 'naive-last-year', reason: 'Restored in the admin panel' }, 'Restore the previous-year baseline?']
    ];
    for (const [id, path, body, confirmation] of actions) {
      const button = document.getElementById(id);
      button.addEventListener('click', async () => {
        if (!window.confirm(confirmation)) return;
        const status = document.getElementById('modelJobStatus');
        button.disabled = true;
        status.textContent = 'Submitting…';
        try {
          const result = await API.post(path, body);
          status.textContent = result.job_id ? `Training job ${result.job_id} queued. Refresh for its status.` : 'Preferred forecast updated.';
        } catch (error) {
          status.textContent = error.message;
        } finally {
          button.disabled = false;
          await refreshMaintenance();
        }
      });
    }
    document.getElementById('reviewUpload').addEventListener('submit', async event => {
      event.preventDefault();
      const input = document.getElementById('reviewFile'), file = input.files[0];
      if (!file) return;
      const status = document.getElementById('reviewStatus'), button = document.getElementById('reviewSubmit');
      const form = new FormData();
      form.append('file', file);
      button.disabled = true;
      status.textContent = 'Validating CSV…';
      try {
        await API.post('/api/admin/datasets', form);
        status.textContent = 'CSV validated and saved for review.';
        input.value = '';
      } catch (error) {
        status.textContent = [error.message, ...(error.data?.errors || [])].join(' ');
      } finally {
        button.disabled = false;
        refreshMaintenance();
      }
    });
    const msg = document.getElementById('userMsg');
    document.getElementById('addUserBtn').addEventListener('click', () => {
      const name = document.getElementById('newName').value.trim();
      const email = document.getElementById('newEmail').value.trim().toLowerCase();
      const pw = document.getElementById('newPassword').value;
      const role = document.getElementById('newRole').value;
      if (!name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || pw.length < 8) {
        msg.textContent = 'Enter a name, a valid email and a password of at least 8 characters.';
        msg.style.color = '#ff8a83';
        return;
      }
      API.post('/api/admin/users', { name, email, password: pw, role: role === 'admin' ? 'admin' : 'user' }).then(() => {
        ['newName', 'newEmail', 'newPassword'].forEach(id => { document.getElementById(id).value = ''; });
        document.getElementById('newRole').value = 'user';
        msg.textContent = 'Account added: ' + email;
        msg.style.color = '#54dba7';
        renderAdminApi();
      }).catch(e => { msg.textContent = e.message; msg.style.color = '#ff8a83'; });
    });
    document.getElementById('usersTable').addEventListener('click', e => {
      const roleBtn = e.target.closest('[data-role-user]');
      const remBtn = e.target.closest('[data-remove-user]');
      if (!roleBtn && !remBtn) return;
      if (roleBtn) {
        const nextRole = roleBtn.dataset.role === 'admin' ? 'user' : 'admin';
        API.patch('/api/admin/users/' + roleBtn.dataset.roleUser, { role: nextRole }).then(() => renderAdminApi()).catch(err => { msg.textContent = err.message; msg.style.color = '#ff8a83'; });
      } else {
        API.del('/api/admin/users/' + remBtn.dataset.removeUser).then(() => renderAdminApi()).catch(err => { msg.textContent = err.message; msg.style.color = '#ff8a83'; });
      }
    });
    document.getElementById('saveNoticeBtn').addEventListener('click', () => {
      const text = document.getElementById('noticeText').value.trim();
      API.put('/api/admin/notice', { text }).then(d => {
        noticeText.value = d.text || '';
        delete noticeText.dataset.dirty;
        noticeText.dataset.loaded = 'true';
        updateNotice();
        document.getElementById('noticeMsg').textContent = text ? 'Notice saved on the server.' : 'Notice cleared.';
        document.getElementById('noticeMsg').style.color = '#54dba7';
        renderAdminApi();
      }).catch(err => { document.getElementById('noticeMsg').textContent = err.message; document.getElementById('noticeMsg').style.color = '#ff8a83'; });
    });
  }

  function renderAdmin() {
    if (!currentUser || currentUser.role !== 'admin') return;
    if (API) { renderAdminApi(); return; }
    const accs = accounts();
    document.getElementById('accountCount').textContent = accs.length + (accs.length === 1 ? ' account' : ' accounts');
    const adminCount = accs.filter(x => x.role === 'admin').length;
    const rows = accs.map(a => {
      const self = a.email.toLowerCase() === currentUser.email.toLowerCase();
      const canRole = !self && a.email.toLowerCase() !== ADMIN_EMAIL && !(a.role === 'admin' && adminCount <= 1);
      const canRemove = !self && !a.builtin;
      return `<tr>
        <td><b>${esc(a.name)}</b>${self ? ' <span class="tag low">you</span>' : ''}</td>
        <td>${esc(a.email)}</td>
        <td><span class="tag ${a.role === 'admin' ? 'medium' : 'low'}">${a.role === 'admin' ? 'Admin' : 'User'}</span></td>
        <td>${a.builtin ? '<span class="protected">Built-in</span>' : '<span class="protected">Added by admin</span>'}</td>
        <td><div class="account-actions">
          ${canRole ? `<button class="btn small" data-role-user="${esc(a.email)}">${a.role === 'admin' ? 'Make user' : 'Make admin'}</button>` : '<span class="protected">Role locked</span>'}
          ${canRemove ? `<button class="btn small danger" data-remove-user="${esc(a.email)}">Remove</button>` : ''}
        </div></td>
      </tr>`;
    }).join('');
    document.getElementById('usersTable').innerHTML = `<thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Type</th><th>Actions</th></tr></thead><tbody>${rows}</tbody>`;
    document.getElementById('noticeText').value = LS.get(AUTH.notice, '') || '';
    const logs = LS.get(AUTH.log, []).slice().reverse();
    document.getElementById('logTable').innerHTML = `<thead><tr><th>Time</th><th>Account</th><th>Action</th></tr></thead><tbody>${
      logs.length
        ? logs.slice(0, 40).map(l => `<tr><td>${esc(new Date(l.time).toLocaleString())}</td><td>${esc(l.name)} <span class="protected">${esc(l.user)}</span></td><td>${esc(l.action)}</td></tr>`).join('')
        : '<tr><td colspan="3" class="muted">No activity yet.</td></tr>'}</tbody>`;
  }

  function bindAdminEvents() {
    if (API) { bindAdminEventsApi(); return; }
    document.getElementById('addUserBtn').addEventListener('click', () => {
      const name = document.getElementById('newName').value.trim();
      const email = document.getElementById('newEmail').value.trim().toLowerCase();
      const pw = document.getElementById('newPassword').value;
      const role = document.getElementById('newRole').value;
      const msg = document.getElementById('userMsg');
      if (!name || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || pw.length < 4) {
        msg.textContent = 'Enter a name, a valid email and a password of at least 4 characters.';
        msg.style.color = '#ff8a83';
        return;
      }
      const accs = accounts();
      if (accs.some(a => a.email.toLowerCase() === email)) {
        msg.textContent = 'That email already has an account.';
        msg.style.color = '#ff8a83';
        return;
      }
      accs.push({ id: Date.now(), name, email, password: pw, role: role === 'admin' ? 'admin' : 'user', builtin: false });
      saveAccounts(accs);
      logAction('Added account ' + email + ' (' + role + ')');
      ['newName', 'newEmail', 'newPassword'].forEach(id => { document.getElementById(id).value = ''; });
      document.getElementById('newRole').value = 'user';
      msg.textContent = 'Account added: ' + email;
      msg.style.color = '#54dba7';
      renderAdmin();
    });

    document.getElementById('usersTable').addEventListener('click', e => {
      const roleBtn = e.target.closest('[data-role-user]');
      const remBtn = e.target.closest('[data-remove-user]');
      if (!roleBtn && !remBtn) return;
      const email = roleBtn ? roleBtn.dataset.roleUser : remBtn.dataset.removeUser;
      let accs = accounts();
      if (roleBtn) {
        accs = accs.map(a => a.email === email ? Object.assign({}, a, { role: a.role === 'admin' ? 'user' : 'admin' }) : a);
        saveAccounts(accs);
        logAction('Changed role for ' + email);
        renderAdmin();
      } else if (remBtn) {
        accs = accs.filter(a => a.email !== email || a.builtin);
        saveAccounts(accs);
        logAction('Removed account ' + email);
        renderAdmin();
      }
    });

    document.getElementById('saveNoticeBtn').addEventListener('click', () => {
      const text = document.getElementById('noticeText').value.trim();
      LS.set(AUTH.notice, text);
      logAction(text ? 'Updated dashboard notice' : 'Cleared dashboard notice');
      updateNotice();
      document.getElementById('noticeMsg').textContent = text ? 'Notice saved.' : 'Notice cleared.';
      document.getElementById('noticeMsg').style.color = '#54dba7';
      renderAdmin();
    });

    document.getElementById('clearLogBtn').addEventListener('click', () => {
      LS.set(AUTH.log, []);
      renderAdmin();
    });
  }

  /* ---------------- auth flow ---------------- */
  function applyRole() {
    if (!currentUser) return;
    document.getElementById('userName').textContent = currentUser.name;
    const roleEl = document.getElementById('userRole');
    roleEl.textContent = currentUser.role === 'admin' ? 'Admin' : currentUser.role === 'guest' ? 'Guest' : 'User';
    roleEl.classList.toggle('admin', currentUser.role === 'admin');
    document.getElementById('navAdmin').style.display = currentUser.role === 'admin' ? '' : 'none';
    updateNotice();
    if (currentUser.role === 'admin') renderAdmin();
  }

  function showLogin() {
    document.body.classList.add('logged-out');
    document.getElementById('loginError').textContent = '';
    document.getElementById('loginPassword').value = '';
    setTimeout(() => { const em = document.getElementById('loginEmail'); if (em) em.focus(); }, 60);
  }

  function startSession(account, isNew) {
    currentUser = account;
    LS.set(AUTH.session, account.email);
    if (isNew) logAction('Signed in');
    applyRole();
    document.body.classList.remove('logged-out');
    if (!dashboardReady) initDashboard();
    else setTimeout(() => { if (map) map.invalidateSize(); }, 120);
    if (account.role !== 'admin' && state.currentView === 'admin') state.currentView = 'overview';
    showView(state.currentView || 'map');
  }

  function loginWith(email, password) {
    const err = document.getElementById('loginError');
    if (API) {
      err.textContent = '';
      return API.login(String(email).trim().toLowerCase(), password)
        .then(d => { startSession(d.user, true); return true; })
        .catch(e => { err.textContent = e.message || 'Sign-in failed.'; return false; });
    }
    const acc = accounts().find(a => a.email.toLowerCase() === String(email).trim().toLowerCase());
    if (!acc || acc.password !== password) {
      err.textContent = 'Wrong email or password. Try a demo account below.';
      return false;
    }
    err.textContent = '';
    startSession(acc, true);
    return true;
  }

  async function logout() {
    if (API) {
      const button = document.getElementById('logoutBtn');
      button.disabled = true;
      try {
        if (currentUser?.role !== 'guest') await API.logout();
      } catch (error) {
        if (error.status !== 401) {
          button.textContent = 'Retry sign out';
          button.title = error.message;
          return;
        }
      } finally {
        button.disabled = false;
      }
      API.setCsrf(null);
      button.textContent = 'Sign out';
      button.removeAttribute('title');
    }
    logAction('Signed out');
    LS.del(AUTH.session);
    currentUser = null;
    showLogin();
  }

  function startGuest() {
    logAction('Continued as guest');
    startSession(GUEST_ACCOUNT, false);
  }

  function initAuth() {
    applyTheme();
    applySide();
    accounts();
    updateNotice();
    const loginModeLabel = document.getElementById('loginModeLabel');
    const loginModeHelp = document.getElementById('loginModeHelp');
    if (API) {
      loginModeLabel.textContent = 'RoadLens account sign in';
      loginModeHelp.textContent = 'Sign in with an account managed by the RoadLens server.';
    } else {
      loginModeLabel.textContent = 'Offline demo sign in';
      loginModeHelp.textContent = 'Demo accounts are stored only in this browser. No server sign-in is used in offline mode.';
    }
    if (API) {
      const intro = document.getElementById('adminIntro');
      if (intro) intro.textContent = 'Manage accounts, publish a dashboard notice and review the server audit log. Accounts, roles and audit history are stored on the server. Training jobs never replace the active model automatically.';
      document.getElementById('adminDemoWarning').hidden = true;
      document.getElementById('adminNoticeStorage').textContent = 'The server shares the notice with all RoadLens users.';
    }
    if (!DEMO) {
      const box = document.querySelector('.demo-box');
      if (box) box.hidden = true;
      const foot = document.querySelector('.login-foot');
      if (foot) foot.innerHTML = 'Sign in with your RoadLens account. Accounts are managed on the server.<br>RoadLens &middot; Geospatial Road Safety Intelligence &middot; Developer: Chethan G Jogi';
    }
    document.getElementById('loginForm').addEventListener('submit', e => {
      e.preventDefault();
      loginWith(document.getElementById('loginEmail').value, document.getElementById('loginPassword').value);
    });
    document.querySelectorAll('[data-demo]').forEach(b => b.addEventListener('click', () => {
      const acc = accounts().find(a => a.email.toLowerCase() === b.dataset.demo.toLowerCase());
      if (!acc) return;
      document.getElementById('loginEmail').value = acc.email;
      document.getElementById('loginPassword').value = acc.password;
      loginWith(acc.email, acc.password);
    }));
    document.getElementById('logoutBtn').addEventListener('click', logout);
    const guestBtn = document.getElementById('guestBtn');
    if (guestBtn) guestBtn.addEventListener('click', startGuest);

    if (darkMQ) {
      const onScheme = () => { if (UI.theme === 'system') applyTheme(); };
      if (darkMQ.addEventListener) darkMQ.addEventListener('change', onScheme);
      else if (darkMQ.addListener) darkMQ.addListener(onScheme);
    }
    const saved = LS.get(AUTH.session, null);
    if (saved === GUEST_EMAIL) { startGuest(); return; }
    if (API) {
      API.me().then(d => startSession(d.user, false)).catch(() => showLogin());
      return;
    }
    const acc = saved ? accounts().find(a => a.email.toLowerCase() === String(saved).toLowerCase()) : null;
    if (acc) startSession(acc, false);
    else showLogin();
  }

  /* ---------------- navigation ---------------- */
  function showView(name) {
    if (name === 'admin' && (!currentUser || currentUser.role !== 'admin')) return;
    document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + name));
    document.querySelectorAll('.nav-item').forEach(b => {
      if (!b.hasAttribute('aria-label')) b.setAttribute('aria-label', b.textContent.trim());
      const active = b.dataset.view === name;
      b.classList.toggle('active', active);
      if (active) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
    });
    state.currentView = name;
    window.scrollTo({ top: 0, behavior: 'instant' });
    if (name === 'admin') renderAdmin();
    if (VIEW_RENDERERS[name]) VIEW_RENDERERS[name]();
    document.querySelectorAll(`#view-${name} .table-wrap`).forEach(region => {
      if (region.hasAttribute('tabindex')) return;
      region.tabIndex = 0;
      region.setAttribute('role', 'region');
      const heading = region.closest('.card')?.querySelector('h3');
      region.setAttribute('aria-label', heading?.textContent.trim() || 'Results table');
    });
    const field = { predict: 'predictSelect', compare: 'cmpA', xai: 'xaiSelect', whatif: 'whatifUnit' }[name];
    if (field) {
      const select = document.getElementById(field);
      if (select.value !== state.unit) {
        select.value = state.unit;
        select.dispatchEvent(new Event('change'));
      } else if (name === 'predict' && !document.getElementById('predictResult').textContent.trim()) {
        renderPredict(state.unit);
      }
    }
    if (currentUser) logAction('Viewed ' + name + ' page');
    if (name === 'map' && map) setTimeout(() => map.invalidateSize(), 80);
  }

  function bindEvents() {
    const unitFields = new Set(['predictSelect', 'cmpA', 'xaiSelect', 'whatifUnit']);
    document.addEventListener('change', e => {
      if (unitFields.has(e.target.id) && Object.hasOwn(unitMap, e.target.value)) state.unit = e.target.value;
    });
    const mobileToggle = document.getElementById('mobileNavToggle');
    const mobileScrim = document.getElementById('mobileNavScrim');
    const closeMobileNav = (restoreFocus = false) => {
      document.body.classList.remove('mobile-nav-open');
      mobileToggle?.setAttribute('aria-expanded', 'false');
      mobileToggle?.setAttribute('aria-label', 'Open navigation menu');
      if (restoreFocus) mobileToggle?.focus();
    };
    mobileToggle?.addEventListener('click', () => {
      const open = !document.body.classList.contains('mobile-nav-open');
      document.body.classList.toggle('mobile-nav-open', open);
      mobileToggle.setAttribute('aria-expanded', String(open));
      mobileToggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
      if (open) document.querySelector('.sidebar .nav-item')?.focus();
    });
    mobileScrim?.addEventListener('click', () => closeMobileNav(true));
    document.querySelectorAll('.nav-item').forEach(b => b.addEventListener('click', () => { showView(b.dataset.view); closeMobileNav(); }));
    document.addEventListener('click', e => {
      const g = e.target.closest('[data-goto]');
      if (g) showView(g.dataset.goto);
    });

    document.querySelectorAll('#modeToggle .seg-btn').forEach(b => {
      b.addEventListener('click', () => {
        state.mode = b.dataset.mode;
        document.querySelectorAll('#modeToggle .seg-btn').forEach(x => x.classList.toggle('active', x === b));
        renderMapKpis();
        refreshRiskStyles();
        renderDetail();
      });
    });

    document.getElementById('detailPanel').addEventListener('click', e => {
      const fy = e.target.closest('[data-fyear]');
      if (fy) { state.factorYear = Number(fy.dataset.fyear); renderDetail(); return; }
      const st = e.target.closest('[data-station]');
      if (st) { chooseSearch('station', st.dataset.station); return; }
      const py = e.target.closest('[data-poly]');
      if (py) { chooseSearch('poly', py.dataset.poly); return; }
    });

    const metricSelect = document.getElementById('metricSelect');
    const timeline = document.getElementById('mapTimeline');
    let playback;
    for (const year of historyYears) {
      if (year !== 2024) metricSelect.add(new Option(`Colour: Total crashes ${year}`, 'crashes' + year));
    }
    function stopPlayback() {
      clearInterval(playback);
      playback = undefined;
      timeline.textContent = 'Play crash history';
      timeline.setAttribute('aria-pressed', 'false');
    }
    function setMetric(metric) {
      metricSelect.value = metric;
      state.metric = metric;
      const year = historicalYear();
      if (year) state.year = String(year);
      refreshRiskStyles();
      renderLegend();
    }
    metricSelect.addEventListener('change', () => {
      stopPlayback();
      setMetric(metricSelect.value);
    });
    timeline.addEventListener('click', () => {
      if (playback !== undefined) { stopPlayback(); return; }
      let index = 0;
      setMetric('crashes' + historyYears[index]);
      timeline.textContent = 'Pause crash history';
      timeline.setAttribute('aria-pressed', 'true');
      playback = setInterval(() => {
        if (state.currentView !== 'map') { stopPlayback(); return; }
        setMetric('crashes' + historyYears[++index]);
        if (index === historyYears.length - 1) stopPlayback();
      }, 1000);
    });
    document.getElementById('resetMapBtn').addEventListener('click', stopPlayback);

    document.getElementById('baseSelect').addEventListener('change', e => {
      if (!map) return;
      baseKind = e.target.value;
      applyBase();
    });

    document.getElementById('themeBtn').addEventListener('click', () => {
      UI.theme = effectiveTheme() === 'light' ? 'dark' : 'light';
      saveUI();
      applyTheme();
    });
    document.querySelectorAll('#themeSeg .seg-btn').forEach(b => b.addEventListener('click', () => {
      UI.theme = b.dataset.theme;
      saveUI();
      applyTheme();
      if (currentUser) logAction('Changed theme to ' + UI.theme);
    }));
    document.addEventListener('click', e => {
      const ou = e.target.closest('[data-open-unit]');
      const op = e.target.closest('[data-open-poly]');
      if (ou) { chooseSearch('poly', ou.dataset.openUnit); showView('map'); }
      else if (op) { chooseSearch('poly', op.dataset.openPoly); showView('map'); }
    });

    document.getElementById('sideToggle').addEventListener('click', () => {
      UI.sideMin = !UI.sideMin;
      saveUI();
      applySide();
      if (map) setTimeout(() => map.invalidateSize(), 220);
    });

    document.getElementById('fullMapBtn').addEventListener('click', () => toggleFullMap());
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        if (document.body.classList.contains('mobile-nav-open')) { closeMobileNav(true); return; }
        const card = document.querySelector('.map-card');
        if (card && card.classList.contains('fullscreen')) toggleFullMap(false);
      }
    });

    document.getElementById('resetMapBtn').addEventListener('click', () => {
      if (!map) return;
      state.metric = 'risk';
      document.getElementById('metricSelect').value = 'risk';
      state.area = 'karnataka';
      document.getElementById('areaSelect').value = 'karnataka';
      document.getElementById('mapSearch').value = '';
      document.getElementById('searchResults').hidden = true;
      map.setView([14.8, 76.2], 7);
      refreshRiskStyles();
      renderLegend();
      selectPoly('Bangalore');
    });

    document.getElementById('areaSelect').addEventListener('change', e => {
      if (!map) return;
      state.area = e.target.value;
      if (e.target.value === 'bengaluru') {
        map.setView([12.975, 77.595], 12);
        const cb = document.querySelector('.map-overlay input[data-layer="stations"]');
        if (cb && !cb.checked) { cb.checked = true; stationLayer.addTo(map); }
        selectPoly('Bangalore');
      } else {
        map.setView([14.8, 76.2], 7);
        refreshRiskStyles();
      }
    });
  }

  /* ---------------- RoadLens 2.0 pages (pages.js) ---------------- */
  const PAGES = window.RoadLensPages ? window.RoadLensPages.init({
    D, unitMap, stationMap, fmt, esc, pctChg,
    UI, saveUI, applyTheme, applySide, logAction, server: API,
    selectedUnit: () => state.unit, selectedYear: () => state.year,
    selectYear: year => {
      state.year = year;
      const metric = 'crashes' + year;
      if (METRICS[metric]) {
        const select = document.getElementById('metricSelect');
        select.value = metric;
        select.dispatchEvent(new Event('change'));
      }
    }
  }) : null;
  const VIEW_RENDERERS = PAGES ? PAGES.renderers : {};

  /* ---------------- boot ---------------- */
  function initDashboard() {
    if (dashboardReady) return;
    dashboardReady = true;
    initScrollControls();
    renderOverviewKpis();
    renderMapKpis();
    renderSeverityDonut();
    renderTrendChart();
    renderModelPerf();
    renderPredictSelect();
    renderModelTable();
    renderDistrictTable();
    renderSplits();
    renderSources();
    initMap();
    bindEvents();
    bindAdminEvents();
    initOverlayToggles();
    initLightbox();
    renderDetail();
    refreshOverview();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initAuth);
  else initAuth();
})();
