// Crew flow check + README shots (request box, crew handover, unverified, chat re-run/explain).
// UI_URL default http://127.0.0.1:4173; LABEL prefix (mock|real); REQUEST text; synthetic data only.
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const LABEL = process.env.LABEL || 'mock';
const REQUEST = process.env.REQUEST || 'Check this month\u2019s valuation against the measured quantities';
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errs = []; const T = (id) => `[data-testid="${id}"]`;
for (const w of [1440, 390]) {
  const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
  p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
  p.on('pageerror', (e) => errs.push(String(e)));
  let startBody = null; let runId = null;
  p.on('request', (r) => { if (r.method() === 'POST' && /\/api\/runs$/.test(r.url())) startBody = r.postData(); });
  p.on('response', async (r) => { if (r.request().method() === 'POST' && /\/api\/runs$/.test(r.url())) runId = (await r.json()).run_id; });
  await p.goto(U);
  // unmatched request falls back to the picker, no Confirm
  await p.fill(T('request-input'), 'Please order lunch');
  await p.click(T('request-submit'));
  await p.locator(T('route-reason')).waitFor();
  if (await p.locator(T('route-confirm')).count()) throw new Error('Confirm shown for a null route');
  await p.click(T('route-change'));
  // matched request
  await p.fill(T('request-input'), REQUEST);
  await p.click(T('request-submit'));
  await p.locator(T('route-confirm')).waitFor();
  console.log(w, 'pick:', await p.locator(T('route-pick')).innerText(), '|', await p.locator(T('route-reason')).innerText());
  await p.screenshot({ path: `docs/shots/${LABEL}-request-box-${w}.png`, fullPage: w === 1440 });
  await p.click(T('route-confirm'));
  await p.locator(T('handover-item')).first().waitFor({ timeout: 30000 });
  await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 40000 });
  await p.waitForTimeout(300);
  await p.locator(T('graph')).scrollIntoViewIfNeeded();
  if (w === 390) await p.locator(T('graph')).screenshot({ path: `docs/shots/${LABEL}-crew-handover-${w}.png` });
  else await p.screenshot({ path: `docs/shots/${LABEL}-crew-handover-${w}.png`, fullPage: true });
  await p.locator(T('feed-tab-Agent')).click();
  console.log(w, 'handover items:', await p.locator(T('handover-item')).count(), 'feed handover rows:', await p.locator(T('feed-handover')).count());
  await p.locator(T('signoff-option')).first().click();
  await p.locator('[data-testid=run-status][data-status=finished]').waitFor({ timeout: 40000 });
  const badge = await p.locator(T('unverified-badge')).count();
  console.log(w, 'unverified badges:', badge);
  // explain the first High finding, re-run from a step
  const high = p.locator('[data-severity=High]').first();
  if (await high.count()) {
    const id = (await high.getAttribute('data-testid')).replace('finding-', '');
    await p.click(T(`explain-${id}`));
    await p.locator(T('chat-refs')).first().waitFor({ timeout: 10000 });
  }
  await p.locator('[data-testid^=rerun-]:not([disabled])').first().click();
  await p.locator(T('feed-tab-All')).click();
  await p.getByText(/ kept, \d+ recomputed/).first().waitFor({ timeout: 20000 });
  await p.waitForFunction(() => ['waiting', 'finished', 'failed'].includes(document.querySelector('[data-testid=run-status]').dataset.status) && document.querySelectorAll('[data-testid=chat-message]').length >= 3, null, { timeout: 60000 });
  await p.waitForTimeout(500);
  await p.locator(T('feed-tab-Agent')).click();
  await p.locator(T('findings')).scrollIntoViewIfNeeded();
  await p.screenshot({ path: `docs/shots/${LABEL}-${LABEL === 'mock' ? 'unverified-chat' : 'chat-rerun-flow'}-${w}.png`, fullPage: w === 1440 });
  // after a re-run the run stops at the next sign-off (status waiting, no run.finished); one run.finished after sign-off
  const st = await p.locator(T('run-status')).getAttribute('data-status');
  console.log(w, 'status after re-run:', st);
  if (st === 'waiting') {
    await p.locator(T('signoff-option')).first().click();
    await p.locator('[data-testid=run-status][data-status=finished]').waitFor({ timeout: 40000 });
  }
  // The stream stops at each run.finished, so read it in two parts: up to the first, then after it (one more expected after the re-run's sign-off).
  const part1 = await (await fetch(`${U}/api/runs/${runId}/events?after=0`)).text();
  const seq1 = Number((part1.match(/"type": ?"run\.finished"[^\n]*?"seq": ?(\d+)/) || part1.match(/"seq": ?(\d+)[^\n]*"type": ?"run\.finished"/) || [])[1]);
  const part2 = await (await fetch(`${U}/api/runs/${runId}/events?after=${seq1}`)).text();
  console.log(w, 'run.finished: first at seq', seq1, '| after re-run + sign-off:', (part2.match(/^event: run\.finished$/gm) || []).length, '| signoff.requested after re-run:', (part2.match(/^event: signoff\.requested$/gm) || []).length, '| POST /api/runs body:', startBody);
  if (!/route_id/.test(startBody || '')) throw new Error('route_id did not reach POST /api/runs');
  console.log(w, 'chat messages:', await p.locator(T('chat-message')).count());
  await p.close();
}
await b.close(); console.log(errs.length ? 'console errors:\n' + errs.join('\n') : 'no console errors');
