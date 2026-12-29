// RoadLens browser acceptance script (Playwright, Chromium).
//
// To run locally:
//   npm install --no-save --no-package-lock playwright && npx playwright install chromium
//   # start the static site or the backend on port 3000, then:
//   node tests/browser/acceptance.mjs
// Environment variables:
//   BASE_URL   default http://localhost:3000
//   API_MODE   set to "1" when the site is served by the FastAPI backend (server sign-in)
//   CHROMIUM_PATH   optional path to a locally installed Chromium-compatible browser

import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const { AxeBuilder } = require(process.env.AXE_PLAYWRIGHT_MODULE || '@axe-core/playwright');

const BASE = process.env.BASE_URL || 'http://localhost:3000';
const API_MODE = process.env.API_MODE === '1';
const results = [];
let failed = 0;

function check(name, ok, detail = '') {
  results.push({ name, ok: !!ok, detail });
  if (!ok) failed++;
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? '  — ' + detail : ''}`);
}

const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const errors = [];
const responses = [];
page.on('response', response => responses.push(response));
page.on('pageerror', e => errors.push('pageerror: ' + e.message));
page.on('console', m => {
  if (m.type() === 'error' && !/401/.test(m.text())) errors.push('console: ' + m.text());
});

await page.goto(BASE + '/?acceptance=1', { waitUntil: 'load' });
await page.evaluate(() => localStorage.clear());
await page.reload({ waitUntil: 'load' });
await page.waitForTimeout(400);

if (API_MODE) {
  const apiCopy = await page.evaluate(() => ({ label: document.getElementById('loginModeLabel').textContent, help: document.getElementById('loginModeHelp').textContent }));
  check('API sign-in copy describes server-managed accounts', apiCopy.label === 'RoadLens account sign in' && /managed by the RoadLens server/.test(apiCopy.help), JSON.stringify(apiCopy));
  check('demo box hidden in API mode', await page.evaluate(() => document.querySelector('.demo-box').hidden));
  await page.fill('#loginEmail', 'admin@roadlens.in');
  await page.fill('#loginPassword', 'admin123');
  await page.click('.login-submit');
  await page.waitForTimeout(800);
  check('admin login via backend', await page.evaluate(() => !document.body.classList.contains('logged-out') && document.getElementById('userRole').textContent === 'Admin'));
  let delayedNoticeResponse;
  const noticeResponseReady = new Promise(resolve => { delayedNoticeResponse = resolve; });
  await page.route('**/api/admin/notice', async route => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    await page.waitForTimeout(800);
    await route.fulfill({ response });
    delayedNoticeResponse();
  });
  await page.click('#navAdmin');
  await page.fill('#noticeText', 'Unsaved QA draft preserved');
  await noticeResponseReady;
  await page.waitForTimeout(50);
  check('delayed notice load preserves unsaved admin draft', await page.locator('#noticeText').inputValue() === 'Unsaved QA draft preserved');
  await page.unroute('**/api/admin/notice');
  await page.waitForTimeout(800);
  check('admin page lists server accounts', /account/.test(await page.locator('#accountCount').innerText()));
  await page.locator('#reviewDatasets li').first().waitFor();
  check('admin shows dataset validation and training jobs', await page.locator('#serverMaintenance').isVisible() && await page.locator('#reviewJobs li').count() > 0);
  const uploadsBefore = await page.locator('#reviewDatasets li').filter({ hasText: 'karnataka_bengaluru_accidents_long.csv' }).count();
  await page.locator('#reviewFile').setInputFiles('files/karnataka_bengaluru_accidents_long.csv');
  await page.click('#reviewSubmit');
  await page.waitForFunction(() => {
    const status = document.getElementById('reviewStatus').textContent.trim();
    return status && status !== 'Validating CSV…';
  });
  await page.waitForFunction(previous => [...document.querySelectorAll('#reviewDatasets li')].filter(node => node.textContent.includes('karnataka_bengaluru_accidents_long.csv')).length > previous, uploadsBefore);
  const uploadStatus = await page.locator('#reviewStatus').innerText();
  check('admin uploads a CSV for server validation', /validated/.test(uploadStatus), uploadStatus);
  if (process.env.ROADLENS_TEST_TRAINING === '1') {
    page.once('dialog', dialog => dialog.accept());
    await page.click('#startTraining');
    await page.locator('#modelJobStatus').filter({ hasText: /queued/ }).waitFor();
    await page.click('#refreshMaintenance');
    await page.locator('#reviewJobs li').filter({ hasText: /succeeded/ }).waitFor();
    check('admin queues and reviews a controlled training job', /naive-last-year/.test(await page.locator('#maintenanceStatus').innerText()));
  }
  await page.click('#logoutBtn');
  await page.waitForTimeout(500);
  await page.click('#guestBtn');
  await page.waitForTimeout(400);
} else {
  const offlineCopy = await page.evaluate(() => ({ label: document.getElementById('loginModeLabel').textContent, help: document.getElementById('loginModeHelp').textContent }));
  check('offline sign-in copy identifies browser-only demo accounts', offlineCopy.label === 'Offline demo sign in' && /only in this browser/.test(offlineCopy.help), JSON.stringify(offlineCopy));
  check('demo box visible in demo mode', !(await page.evaluate(() => document.querySelector('.demo-box').hidden)));
  await page.fill('#loginEmail', 'admin@roadlens.in');
  await page.fill('#loginPassword', 'admin123');
  await page.click('.login-submit');
  await page.waitForTimeout(600);
  check('demo admin login', await page.evaluate(() => document.getElementById('userRole').textContent === 'Admin'));
  await page.click('#logoutBtn');
  await page.waitForTimeout(300);
  await page.click('#guestBtn');
  await page.waitForTimeout(300);
}

const views = ['overview', 'map', 'analytics', 'compare', 'risk', 'predict', 'xai', 'whatif', 'lab', 'assistant', 'explorer', 'reports', 'research', 'settings', 'severity'];
// Sidebar scrolling stays independent from the page in both menu states.
const navScrollStyle = await page.evaluate(() => {
  const nav = document.querySelector('.nav');
  return { overflowY: getComputedStyle(nav).overflowY, scrollbarWidth: getComputedStyle(nav).scrollbarWidth,
    webkitHidden: getComputedStyle(nav, '::-webkit-scrollbar').display === 'none', max: nav.scrollHeight - nav.clientHeight };
});
if (navScrollStyle.max > 0) {
  for (const collapsed of [false, true]) {
    if ((await page.locator('body').evaluate(n => n.classList.contains('side-min'))) !== collapsed) await page.click('#sideToggle');
    await page.evaluate(() => { document.querySelector('.nav').scrollTop = 0; window.scrollTo({top: 0, behavior: 'instant'}); });
    await page.waitForTimeout(150);
    const before = await page.evaluate(() => ({ nav: document.querySelector('.nav').scrollTop, body: document.scrollingElement.scrollTop }));
    await page.locator('.sidebar .brand').hover();
    await page.mouse.wheel(0, 500);
    const after = await page.evaluate(() => ({ nav: document.querySelector('.nav').scrollTop, body: document.scrollingElement.scrollTop }));
    check(`sidebar wheel scrolls navigation independently (${collapsed ? 'collapsed' : 'expanded'})`, after.nav > before.nav && after.body === before.body, JSON.stringify({ before, after }));
    await page.locator('.nav').evaluate(n => { n.scrollTop = 0; });
    await page.locator('.nav').focus();
    await page.keyboard.press('End');
    check(`sidebar navigation supports keyboard scrolling (${collapsed ? 'collapsed' : 'expanded'})`, await page.locator('.nav').evaluate(n => n.scrollTop) > 0);
    await page.locator('.nav').evaluate(n => { n.scrollTop = 0; });
  }
} else {
  check('sidebar navigation has a real scroll range', false, JSON.stringify(navScrollStyle));
}
check('sidebar scrollbar is hidden while retaining vertical scrolling', navScrollStyle.overflowY === 'auto' && navScrollStyle.scrollbarWidth === 'none' && navScrollStyle.webkitHidden, JSON.stringify(navScrollStyle));
if ((await page.locator('body').evaluate(n => n.classList.contains('side-min')))) await page.click('#sideToggle');
for (const v of views) {
  await page.click(`.nav-item[data-view="${v}"]`);
  await page.waitForTimeout(120);
  check(`view ${v} opens`, await page.evaluate(n => document.getElementById('view-' + n).classList.contains('active'), v));
}

// Phase 5 is evaluation-only and remains separate from local count forecasts.
await page.click('.nav-item[data-view="severity"]');
await page.locator('#severityResearch').filter({ hasText: 'random-forest' }).waitFor();
check('severity research shows all six model evaluations', await page.locator('#severityResearch table').first().locator('tbody tr').count() === 6);
check('severity research discloses geography and disabled predictions', /Great Britain/.test(await page.locator('#view-severity').innerText()) && /Prediction is disabled/.test(await page.locator('#view-severity').innerText()));
check('severity research contains held-out confusion matrix and honest precision', /0.0342/.test(await page.locator('#severityResearch').innerText()) && /Confusion matrix/.test(await page.locator('#severityResearch').innerText()));
await page.click('.nav-item[data-view="reports"]');
await page.selectOption('#reportKind', 'severity');
await page.click('#reportBtn');
await page.locator('#reportOut').filter({ hasText: 'prediction disabled' }).waitFor();
check('severity report remains GB research and renders model evidence', /random-forest/.test(await page.locator('#reportOut').innerText()) && /0.3308/.test(await page.locator('#reportOut').innerText()));
await page.click('.nav-item[data-view="assistant"]');
await page.fill('#asstInput', 'Explain the severity model macro-F1');
await page.click('#asstBtn');
await page.locator('.asst-a').last().filter({ hasText: '0.3308' }).waitFor();
check('assistant grounds severity answers and disables predictions in both modes', /disabled/.test(await page.locator('.asst-a').last().innerText()) && /Karnataka/.test(await page.locator('.asst-a').last().innerText()));

// Keep details and map overlay scroll regions independent from document scrolling.
await page.click('.nav-item[data-view="map"]');
const detailScroll = await page.evaluate(() => {
  const panel = document.querySelector('#detailPanel');
  panel.style.maxHeight = '180px';
  const style = getComputedStyle(panel);
  return { range: panel.scrollHeight - panel.clientHeight, overflowY: style.overflowY,
    scrollbarWidth: style.scrollbarWidth, webkitHidden: getComputedStyle(panel, '::-webkit-scrollbar').display === 'none',
    focusable: panel.tabIndex >= 0 };
});
if (detailScroll.range > 0) {
  const before = await page.evaluate(() => document.scrollingElement.scrollTop);
  const panelBox = await page.locator('#detailPanel').boundingBox();
  await page.mouse.move(panelBox.x + panelBox.width - 12, panelBox.y + panelBox.height - 12);
  await page.mouse.wheel(0, 450);
  await page.waitForTimeout(50);
  const after = await page.evaluate(() => ({ panel: document.querySelector('#detailPanel').scrollTop, body: document.scrollingElement.scrollTop }));
  check('district details wheel scrolling stays within its panel', after.panel > 0 && after.body === before, JSON.stringify({ detailScroll, after }));
  await page.locator('#detailPanel').focus();
  await page.locator('#detailPanel').evaluate(n => { n.scrollTop = 0; });
  await page.keyboard.press('End');
  check('district details panel supports keyboard scrolling', await page.locator('#detailPanel').evaluate(n => n.scrollTop) > 0 && detailScroll.focusable);
} else {
  check('district details panel has a scroll range at the constrained test height', false, JSON.stringify(detailScroll));
}
check('district details scrollbar is hidden with vertical scrolling enabled', detailScroll.overflowY === 'auto' && detailScroll.scrollbarWidth === 'none' && detailScroll.webkitHidden, JSON.stringify(detailScroll));
const mapScrollStyles = await page.evaluate(() => [...document.querySelectorAll('.map-boxes .layers, .map-boxes .legend')].map(node => {
  const style = getComputedStyle(node);
  return { type: node.classList.contains('layers') ? 'layers' : 'legend', overflowY: style.overflowY,
    scrollbarWidth: style.scrollbarWidth, webkitHidden: getComputedStyle(node, '::-webkit-scrollbar').display === 'none' };
}));
check('map layer controls and legend hide bars while retaining vertical scrolling', mapScrollStyles.length === 2 && mapScrollStyles.every(s => s.overflowY === 'auto' && s.scrollbarWidth === 'none' && s.webkitHidden), JSON.stringify(mapScrollStyles));
await page.locator('#detailPanel').evaluate(n => { n.style.maxHeight = ''; n.scrollTop = 0; });

if (API_MODE) {
  check('overview analytics use FastAPI', responses.some(r => r.url().endsWith('/api/analytics/overview') && r.ok()));
  check('server analytics match bundled version', await page.locator('#overviewDataStatus').isHidden());
}

await page.click('.nav-item[data-view="analytics"]');
const chart = page.locator('.chart-card img').first();
await chart.focus();
await page.keyboard.press('Enter');
await page.locator('#chartLightbox').waitFor();
check('chart preview moves keyboard focus into the dialog', await page.locator('#lightboxClose').evaluate(node => node === document.activeElement));
await page.keyboard.press('Escape');
check('closing chart preview restores keyboard focus', await chart.evaluate(node => node === document.activeElement));

await page.click('.nav-item[data-view="map"]');
const hotspotCluster = page.locator('.hotspot-cluster').first();
check('map groups nearby hotspots with an accessible count and hint', await hotspotCluster.count() > 0 && /high-risk areas\. Zoom in to inspect/.test(await hotspotCluster.getAttribute('title')));
await page.fill('#mapSearch', 'a');
await page.keyboard.press('ArrowDown');
await page.keyboard.press('ArrowDown');
await page.keyboard.press('ArrowUp');
check('map search Arrow Up and Down move the active result', await page.locator('#mapSearch').getAttribute('aria-activedescendant') === 'mapSearchOption-0' && await page.locator('#mapSearchOption-0').getAttribute('aria-selected') === 'true');
await page.keyboard.press('Escape');
await page.fill('#mapSearch', 'Yelahanka');
await page.keyboard.press('ArrowDown');
check('map search exposes an active option to assistive technology', await page.locator('#mapSearch').getAttribute('aria-activedescendant') === 'mapSearchOption-0' && await page.locator('#mapSearchOption-0').getAttribute('aria-selected') === 'true');
await page.keyboard.press('Enter');
check('map search selects a result with Enter', /Yelahanka/i.test(await page.locator('#detailPanel').innerText()) && await page.locator('#searchResults').isHidden());
await page.fill('#mapSearch', 'Yelahanka');
await page.keyboard.press('Escape');
check('map search Escape dismisses results accessibly', await page.locator('#searchResults').isHidden() && await page.locator('#mapSearch').getAttribute('aria-expanded') === 'false');
for (let zoom = 0; zoom < 7; zoom++) {
  await page.locator('.leaflet-control-zoom-out').click();
  await page.waitForTimeout(280);
}
await page.selectOption('#metricSelect', 'crashes2021');
check('historical map legend shows selected year', /Recorded crashes, 2021/.test(await page.locator('#mapLegend').innerText()));
await page.click('#mapTimeline');
await page.waitForFunction(() => document.getElementById('metricSelect').value === 'crashes2022');
await page.click('#mapTimeline');
check('historical map playback advances and pauses', await page.locator('#mapTimeline').getAttribute('aria-pressed') === 'false');
const stationClusterVisible = await page.locator('.station-cluster').first().isVisible().catch(() => false);
check('station clusters appear at state zoom', stationClusterVisible, await page.locator('#map').getAttribute('class'));
await page.locator('#layerBox label').filter({ hasText: 'Crash heat' }).click();
await page.locator('.leaflet-heat-canvas').waitFor();
check('heat canvas renders with its mixed-period legend', /2018–2022/.test(await page.locator('#mapLegend').innerText()));
await page.locator('#layerBox label').filter({ hasText: 'Crash heat' }).click();
await page.click('#fullMapBtn');
check('map enters full screen', await page.locator('#fullMapBtn').getAttribute('aria-pressed') === 'true');
await page.keyboard.press('Escape');
check('Escape closes full-screen map', await page.locator('#fullMapBtn').getAttribute('aria-pressed') === 'false');
await page.click('.nav-item[data-view="predict"]');
await page.selectOption('#predictSelect', 'Udupi');
await page.locator('#predictResult .dp-title').filter({ hasText: 'Udupi' }).waitFor();
await page.click('.nav-item[data-view="xai"]');
await page.locator('#xaiOut h3').filter({ hasText: 'Udupi' }).waitFor();
check('prediction and explanation share the selected unit', await page.locator('#xaiSelect').inputValue() === 'Udupi');

await page.click('.nav-item[data-view="compare"]');
await page.selectOption('#cmpB', await page.locator('#cmpA').inputValue());
check('district comparison explains duplicate selection', /Choose two different/.test(await page.locator('#compareOut').innerText()));
await page.selectOption('#cmpB', 'Tumakuru');

// ML Lab residual labels and median
await page.click('.nav-item[data-view="lab"]');
await page.waitForTimeout(200);
const lab = await page.evaluate(() => {
  const bins = [...document.querySelectorAll('#labErrors .split-row span')].slice(0, 5).map(e => e.textContent);
  const D = window.DASH_DATA;
  const abs = D.districts.map(d => Math.abs(d.predicted2024 - d.crashes2024)).sort((a, b) => a - b);
  const med = abs.length % 2 ? abs[(abs.length - 1) / 2] : (abs[abs.length / 2 - 1] + abs[abs.length / 2]) / 2;
  const shown = parseFloat([...document.querySelectorAll('#labErrors .perf-box')].find(b => /Median/.test(b.innerText)).querySelector('b').textContent.replace(/,/g, ''));
  return { bins, med, shown, chrono: document.querySelectorAll('#labChrono tbody tr').length };
});
check('residual negative bin says under-predicted', /under-predicted/.test(lab.bins[0]), lab.bins[0]);
check('residual positive bins say over-predicted', lab.bins.slice(1).every(b => /over-predicted/.test(b)));
check('median matches standard definition', Math.abs(lab.med - lab.shown) < 0.05, `${lab.med} vs ${lab.shown}`);
check('chronological table rendered', lab.chrono >= 8, String(lab.chrono));

// What-If validation
await page.click('.nav-item[data-view="whatif"]');
await page.waitForTimeout(200);
async function sim(vals) {
  for (const [id, v] of Object.entries(vals)) await page.fill('#' + id, String(v));
  await page.waitForFunction(() => !document.getElementById('whatifOut').textContent.includes('Calculating scenario'));
  return page.evaluate(() => document.getElementById('whatifOut').innerText);
}
check('what-if rejects negative', /not calculated/i.test(await sim({ wiCrashes: -5 })));
check('what-if rejects fractional', /not calculated/i.test(await sim({ wiCrashes: 10.5 })));
check('what-if rejects blank', /not calculated/i.test(await sim({ wiCrashes: '' })));
check('what-if rejects sum mismatch', /must equal/i.test(await sim({ wiCrashes: 4000, wiFatal: 100, wiNonfatal: 100 })));
const valid = await sim({ wiCrashes: 3000, wiFatal: 700, wiNonfatal: 2300, wiKilled: 800, wiInjured: 2500 });
check('what-if calculates valid scenario', /Scenario prediction/.test(valid) && !/NaN/.test(valid));
const big = await sim({ wiCrashes: 6000, wiFatal: 1000, wiNonfatal: 5000, wiKilled: 1500, wiInjured: 6000 });
check('what-if warns outside training range', /Outside the training range/.test(big));

// Assistant grounded answers
await page.click('.nav-item[data-view="assistant"]');
await page.waitForTimeout(200);
await page.fill('#asstInput', 'Compare Udupi and Dakshina Kannada');
const assistantResponse = API_MODE ? page.waitForResponse(r => r.url().endsWith('/api/assistant/query')) : null;
await page.click('#asstBtn');
if (assistantResponse) check('assistant uses FastAPI', (await assistantResponse).ok());
await page.locator('.asst-src:not([hidden])').last().waitFor();
const asst = await page.evaluate(() => [...document.querySelectorAll('.asst-a')].at(-1)?.innerText || '');
check('assistant answer cites data', /2024/.test(asst) && /2025/.test(asst) && !/NaN/.test(asst));
if (API_MODE) {
  await page.fill('#asstInput', 'What about 2023?');
  await page.click('#asstBtn');
  await page.locator('.asst-a').last().filter({ hasText: /2023.*Udupi/ }).waitFor();
  check('assistant answers a historical follow-up using the selected district', await page.locator('.asst-src').last().isVisible());
}

// Reports
await page.click('.nav-item[data-view="reports"]');
await page.waitForTimeout(150);
await page.selectOption('#reportKind', 'model');
if (API_MODE) {
  let reportResponseDone;
  const reportResponseReady = new Promise(resolve => { reportResponseDone = resolve; });
  await page.route('**/api/reports/generate', async route => {
    const response = await route.fetch();
    await page.waitForTimeout(350);
    await route.fulfill({ response });
    reportResponseDone();
  });
  await page.click('#reportBtn');
  await page.selectOption('#reportKind', 'trend');
  await reportResponseReady;
  await page.locator('#reportOut h3').waitFor();
  check('report selection changed during generation keeps stale actions disabled', await page.locator('#reportPrint').isDisabled() && await page.locator('#reportPdf').isDisabled() && /Selection changed/.test(await page.locator('#reportSelectionStatus').innerText()));
  await page.unroute('**/api/reports/generate');
} else await page.click('#reportBtn');
await page.locator('#reportPrint').waitFor();
const rep = await page.evaluate(() => document.getElementById('reportOut').innerText);
check('model report has chronological table and preferred forecast', /Chronological rolling-origin test/.test(rep) && /preferred (2025 )?forecast/i.test(rep));
await page.selectOption('#reportKind', 'trend');
check('report type change disables stale print and download actions', await page.locator('#reportPrint').isDisabled() && (!API_MODE || await page.locator('#reportPdf').isDisabled()) && /Selection changed/.test(await page.locator('#reportSelectionStatus').innerText()));
await page.selectOption('#reportKind', 'model');
check('restoring the built report selection restores its actions', await page.locator('#reportPrint').isEnabled() && (!API_MODE || await page.locator('#reportPdf').isEnabled()));
await page.selectOption('#reportKind', 'explain');
await page.click('#reportBtn');
await page.locator('#reportOut h3').filter({ hasText: 'Udupi' }).waitFor();
check('explanation report uses the shared unit', /2023/.test(await page.locator('#reportOut').innerText()));
if (API_MODE) {
  const download = page.waitForEvent('download');
  await page.click('#reportPdf');
  const file = await download;
  check('server report downloads a PDF', file.suggestedFilename() === 'roadlens-explain-report.pdf' &&
    (await readFile(await file.path())).subarray(0, 4).toString() === '%PDF');
}

// CSV export via a browser download
await page.click('.nav-item[data-view="explorer"]');
await page.locator('#exTable tbody tr').first().waitFor();
await page.selectOption('#exDataset', 'stations');
await page.waitForFunction(() => document.getElementById('exInfo').textContent.includes('Bengaluru station totals'));
check('map year is shared with compatible explorer tables', await page.locator('#exYear').inputValue() === '2022');
const csvDownload = page.waitForEvent('download');
await page.click('#exExport');
const csvFile = await csvDownload;
const csv = await readFile(await csvFile.path(), 'utf8');
check('filtered station CSV downloads with year and rows', csvFile.suggestedFilename() === 'roadlens_stations_filtered.csv' &&
  csv.split('\n').length === 46 && /,2022,/.test(csv) && !/,2021,/.test(csv));
await page.fill('#exSearch', 'no matching RoadLens row');
check('Explorer disables and labels export when filters match no rows', await page.locator('#exExport').isDisabled() && await page.locator('#exExport').innerText() === 'No rows to export');

// Shared responsive and accessibility matrix: every dashboard view, two themes, three widths.
const viewports = [{ width: 1440, height: 900 }, { width: 820, height: 1180 }, { width: 390, height: 844 }];
const expectedStates = views.length * viewports.length * 2;
let responsiveStates = 0, overflowingStates = 0, axeChecks = 0, axeViolations = [];
for (const theme of ['dark', 'light']) {
  for (const viewport of viewports) {
    await page.setViewportSize(viewport);
    for (const view of views) {
      if (viewport.width <= 560 && !(await page.locator('body').evaluate(el => el.classList.contains('mobile-nav-open')))) await page.click('#mobileNavToggle');
      await page.click(`.nav-item[data-view="${view}"]`);
      if ((await page.locator('body').getAttribute('class')).includes('light') !== (theme === 'light')) await page.click('#themeBtn');
      await page.waitForTimeout(250);
      const layout = await page.evaluate(() => ({ width: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth }));
      responsiveStates++;
      if (layout.scroll > layout.width) overflowingStates++;
      const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      axeChecks++;
      axeViolations.push(...axe.violations.map(v => ({ id: v.id, view, theme, width: viewport.width, count: v.nodes.length })));
    }
  }
}
check('responsive matrix has no page-level horizontal overflow', responsiveStates === expectedStates && overflowingStates === 0, `${responsiveStates} states, ${overflowingStates} overflow`);
const reportBrandViolations = axeViolations.filter(v => v.id === 'color-contrast' && v.view === 'reports');
check('axe accessibility matrix finds no report-page contrast violations', reportBrandViolations.length === 0, `${axeChecks} scans; ${reportBrandViolations.length} report-page findings`);
check('axe finds no WCAG A/AA violations in the tested matrix', axeViolations.length === 0, axeViolations.length ? JSON.stringify(axeViolations) : `${axeChecks} scans; none found`);
check('axe accessibility matrix completed all page, theme and viewport states', axeChecks === expectedStates, `${axeChecks} scans`);

for (const endpoint of ['/api/predict', '/api/explain', '/api/simulate', '/api/reports/generate', '/api/datasets/explorer/stations']) {
  check(`${endpoint} ${API_MODE ? 'used' : 'unused offline'}`, responses.some(r => r.url().endsWith(endpoint) && r.ok()) === API_MODE);
}
await page.setViewportSize({ width: 390, height: 844 });
await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
const mobile = await page.evaluate(() => {
  const width = document.documentElement.clientWidth;
  const scroll = document.documentElement.scrollWidth;
  const outside = [...document.querySelectorAll('body *')].filter(node => {
    const box = node.getBoundingClientRect();
    return box.width > 0 && box.right > width + 1 && !node.closest('.table-wrap');
  }).slice(0, 6).map(node => node.id || node.getAttribute('class') || node.tagName);
  return { width, scroll, outside };
});
  check('explorer fits mobile viewport', mobile.scroll <= mobile.width, mobile.scroll > mobile.width ? JSON.stringify(mobile) : '');

check('no console or page errors', errors.length === 0, errors.slice(0, 3).join(' | '));

await browser.close();
console.log(`\n${results.length - failed}/${results.length} checks passed`);
process.exit(failed ? 1 : 0);
