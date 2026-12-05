// Real unverified case: contracts.change-register replayed from the recorded B1 live drafts (no model call).
// Start the replay server first: uv run python ui/fixtures/replay_unverified.py --port 8010, then serve ui/dist on :4173.
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const T = (id) => `[data-testid="${id}"]`;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errs = []; let runId = null;
for (const w of [1440, 390]) {
  const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
  p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
  p.on('response', async (r) => { if (r.request().method() === 'POST' && /\/api\/runs$/.test(r.url())) runId = (await r.json()).run_id; });
  await p.goto(`${U}/?tool=contracts.change-register&run=1`);
  await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
  console.log(w, 'live-path department node:', JSON.stringify((await p.locator(T('node-department')).innerText()).split('\n')[0]));
  const badge = p.locator(T('unverified-badge')).first();
  console.log(w, 'badges:', await p.locator(T('unverified-badge')).count(), '| text:', (await badge.innerText()).replace(/\s+/g, ' '), '| title:', await badge.getAttribute('title'));
  await p.click(`${T('unverified-finding-link')} >> nth=0`);
  const focusedId = await p.evaluate(() => document.activeElement?.id);
  console.log(w, 'link focuses:', focusedId, '| severity:', await p.locator(`#${focusedId}`).getAttribute('data-severity'));
  if (w === 1440) await p.screenshot({ path: 'docs/shots/real-unverified-1440.png', fullPage: true });
  else {
    await p.locator(T('node-normalise')).scrollIntoViewIfNeeded();
    await p.locator(T('node-normalise')).screenshot({ path: 'docs/shots/real-unverified-390.png' });
    await p.locator(T('findings')).screenshot({ path: 'docs/shots/real-unverified-390-finding.png' });
  }
  await p.close();
}
// reopen the stored run: hydrate from GET /api/runs/:id and replay of the stream
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto(`${U}/?run_id=${runId}`); await p.waitForTimeout(2500);
console.log('reopen ?run_id=' + runId, 'badges:', await p.locator(T('unverified-badge')).count(), '| department node:', JSON.stringify((await p.locator(T('node-department')).innerText()).split('\n')[0]));
await b.close(); console.log(errs.length ? errs.join('\n') : 'no console errors');
