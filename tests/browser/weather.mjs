import { readFile } from 'node:fs/promises';
﻿import {createRequire} from 'node:module';
const require=createRequire(import.meta.url); const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
const p=await b.newPage({viewport:{width:1440,height:900}});let checks=0;const assert=(ok,msg)=>{if(!ok)throw Error(msg);console.log('PASS '+msg);checks++};
// Live provider calls require separate authorization and WEATHER_LIVE=1.
if(process.env.WEATHER_LIVE!=='1'){const fixture=await readFile(new URL('../fixtures/weather-response.json',import.meta.url),'utf8');await p.route('**/api/weather?**',route=>route.fulfill({status:200,contentType:'application/json',body:fixture}));}
await p.goto(process.env.BASE_URL || 'http://127.0.0.1:3000');await p.click('#guestBtn');await p.click('[data-view="weather"]');
await p.click('#weatherLoad');await p.waitForFunction(()=>!document.querySelector('#weatherStatus').textContent.startsWith('Loading'));
assert((await p.locator('#weatherOut').innerText()).includes('Bangalore'),'weather API response renders (mocked by default)');
assert(await p.locator('#weatherOut tbody tr').count()===14,'past and forecast daily rows render');
for(const theme of ['dark','light'])for(const width of [1440,820,390]){await p.setViewportSize({width,height:900});await p.evaluate(light=>document.body.classList.toggle('light',light),theme==='light');await p.waitForTimeout(100);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth),theme+' weather fits '+width);}
await p.selectOption('#weatherLayer','rain');assert(await p.locator('#weatherMap .leaflet-interactive').count()>0,'map layer remains interactive');
await p.route('**/api/weather?**',r=>r.fulfill({status:503,contentType:'application/json',body:JSON.stringify({error:'Provider unavailable'})}));await p.click('#weatherLoad');await p.waitForFunction(()=>document.querySelector('#weatherStatus').textContent.includes('Provider unavailable'));assert(await p.locator('#weatherOut').innerText()==='','failed load clears old values');
console.log(checks+' weather browser checks passed');await b.close();
