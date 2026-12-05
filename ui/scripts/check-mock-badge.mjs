// Browser check for the live-to-mock fallback badge (review item 2 on 7fcf11a).
// Serve ui/dist on :4173 against the mock (MOCK not required; pass fallback via the query):
//   node mock/server.mjs & PORT=4173 API=http://127.0.0.1:8787 node scripts/serve.mjs
//   node scripts/check-mock-badge.mjs
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const TOOL = process.env.TOOL || 'qs-office.monthly-valuation-check';
const T = (id) => `[data-testid="${id}"]`;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errs = [];
const check = async (p, where) => {
  const badges = p.locator(T('mock-badge'));
  await badges.first().waitFor({ timeout: 60000 });
  const n = await badges.count();
  const texts = [];
  for (let i = 0; i < n; i++) {
    const el = badges.nth(i);
    const reason = await el.getAttribute('data-reason');
    const step = await el.getAttribute('data-step');
    const label = await el.getAttribute('aria-label');
    const text = (await el.innerText()).replace(/\s+/g, ' ').trim();
    if (reason !== 'no key') throw new Error(`${where}: data-reason=${reason}`);
    if (!label || !/Synthetic text, not a model/.test(label) || !/no model key set/.test(label)) throw new Error(`${where}: aria-label=${label}`);
    if (!/Synthetic text, not a model/.test(text) || !/no model key set/.test(text)) throw new Error(`${where}: text=${text}`);
    if (/[✓✔✅✗✘❌]/.test(text)) throw new Error(`${where}: icon glyph in badge`);
    texts.push({ step, text });
  }
  const runLevel = await p.locator(`${T('mock-badge')}[data-step=""]`).count();
  const onGraph = await p.locator(`${T('graph')} ${T('mock-badge')}`).count();
  const onFeed = await p.locator(`${T('feed')} ${T('mock-badge')}`).count();
  if (!runLevel) throw new Error(`${where}: expected a run-level badge (data-step empty) for step_id null`);
  if (!onGraph) throw new Error(`${where}: expected a badge on a graph step`);
  if (!onFeed) throw new Error(`${where}: expected a badge on a feed draft`);
  return { n, runLevel, onGraph, onFeed };
};
for (const w of [1440, 390]) {
  const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
  p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
  let runId = null;
  p.on('response', async (r) => {
    if (r.request().method() === 'POST' && /\/api\/runs$/.test(r.url())) {
      try { runId = (await r.json()).run_id; } catch {}
    }
  });
  await p.goto(`${U}/?tool=${TOOL}&run=1&fallback=no-key`);
  await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
  const banned = await p.evaluate(() => {
    const BAD = /\b(demo|mock|verified|live|scripted|processing|certified)\b|[✓✔✅✗✘❌]/gi;
    const strings = [document.body.innerText, ...[...document.querySelectorAll('[title],[aria-label],[placeholder]')].map((e) => e.getAttribute('title') || e.getAttribute('aria-label') || e.getAttribute('placeholder'))];
    return strings.flatMap((s) => [...String(s).replace(/\b(DEMO MODE|LIVE MODEL|Demo mode|Live model)\b/g, '').matchAll(BAD)].map((m) => s.slice(Math.max(0, m.index - 24), m.index + m[0].length + 24).replace(/\s+/g, ' ')));
  });
  if (banned.length) throw new Error(`${w} banned visitor copy: ${banned.join(' | ')}`);
  const live = await check(p, `${w} live`);
  await p.locator(T('graph')).screenshot({ path: `docs/shots/llm-fallback-badge-${w}.png` });
  if (!runId) throw new Error('no run_id from POST /api/runs');
  console.log(`${w} live: ${live.n} badges (run-level ${live.runLevel}, graph ${live.onGraph}, feed ${live.onFeed}) run=${runId}`);
  await p.goto(`${U}/?run_id=${runId}`);
  await p.locator(T('mock-badge')).first().waitFor({ timeout: 20000 });
  const re = await check(p, `${w} reopen`);
  await p.locator(T('graph')).screenshot({ path: `docs/shots/llm-fallback-badge-reopen-${w}.png` });
  console.log(`${w} reopen: ${re.n} badges (run-level ${re.runLevel}, graph ${re.onGraph}, feed ${re.onFeed})`);
  await p.close();
}
await b.close();
console.log(errs.length ? errs.join('\n') : 'no console errors');
console.log('check-mock-badge: PASS');
