// Real-API chat smoke (explain finding + re-run from a step) at 1440 and 390, with README shots.
// UI_URL default http://127.0.0.1:4173, TOOL id, LABEL file prefix. Synthetic data only.
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const TOOL = process.env.TOOL || 'qs-office.monthly-valuation-check';
const LABEL = process.env.LABEL || 'real';
const T = (id) => `[data-testid="${id}"]`;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errs = []; let fail = 0;
const ok = (c, m) => { console.log(c ? 'PASS' : 'FAIL', m); if (!c) fail++; };
for (const w of [1440, 390]) {
  const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
  p.on('console', (m) => m.type() === 'error' && !/status of 409|Failed to load resource/.test(m.text()) && errs.push(m.text()));
  p.on('pageerror', (e) => errs.push(String(e)));
  await p.goto(`${U}/?tool=${TOOL}&run=1`);
  await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
  // explain the first finding while the run waits
  const fid = (await p.locator('[data-testid^="finding-"]').first().getAttribute('data-testid')).replace('finding-', '');
  await p.click(T(`explain-${fid}`));
  await p.locator(T('chat-message')).nth(1).waitFor({ timeout: 15000 });
  ok((await p.locator(T('chat-refs')).count()) > 0, `${w} explain ${fid}: answer has refs`);
  await p.screenshot({ path: `docs/shots/${LABEL}-chat-explain-${w}.png`, fullPage: w === 1440 });
  await p.locator(T('signoff-option')).first().click();
  await p.locator('[data-testid=run-status][data-status=finished]').waitFor({ timeout: 60000 });
  // re-run from the first non-human step
  const step = (await p.locator('[data-testid^="rerun-"]:not([disabled])').first().getAttribute('data-testid')).replace('rerun-', '');
  await p.click(T(`rerun-${step}`));
  await p.waitForFunction(() => document.querySelector('[data-testid=superseded]') || document.querySelector('[data-testid=chat-error]'), null, { timeout: 15000 });
  ok(await p.locator(T('superseded')).count() > 0 || (await p.locator(T('chat-error')).count()) > 0, `${w} re-run from ${step}: superseded or inline error shown`);
  await p.waitForFunction(() => ['waiting', 'finished', 'failed'].includes(document.querySelector('[data-testid=run-status]').dataset.status), null, { timeout: 60000 });
  await p.waitForTimeout(1200);
  console.log(w, 'status after re-run:', await p.locator(T('run-status')).getAttribute('data-status'), '| superseded:', await p.locator(T('superseded')).count(), '| chat msgs:', await p.locator(T('chat-message')).count());
  await p.locator(T('findings')).scrollIntoViewIfNeeded();
  await p.screenshot({ path: `docs/shots/${LABEL}-chat-rerun-${w}.png`, fullPage: w === 1440 });
  // 404 inline: unknown finding via typed text
  await p.locator('[data-testid=tab-chat]').click().catch(() => {});
  await p.fill('#chat-in', 'Explain finding f99'); await p.getByRole('button', { name: 'Send', exact: true }).click();
  await p.locator(T('chat-error')).waitFor({ timeout: 8000 });
  ok(true, `${w} inline error: ${await p.locator(T('chat-error')).innerText()}`);
  await p.close();
}
await b.close();
console.log(errs.length ? 'console errors:\n' + errs.join('\n') : 'no console errors'); process.exit(fail ? 1 : 0);
