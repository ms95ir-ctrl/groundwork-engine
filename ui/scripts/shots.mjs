// Screenshots with system Chrome via playwright-core. Needs `npm run build`, a running API
// (real: `uv run uvicorn api.app:app --port 8000`, or fake: `npm run mock`) and `npm run preview`
// with the matching VITE_API_TARGET. Env: LABEL (file prefix), TOOL (button text regexp source).
// Synthetic data only.
import { chromium } from 'playwright-core';
const URL_ = process.env.UI_URL || 'http://localhost:4173';
const LABEL = process.env.LABEL || 'mock';
const TOOL = new RegExp(process.env.TOOL || 'Monthly valuation check');
const out = (n, w) => `docs/shots/${LABEL}-${n}-${w}.png`;
const browser = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errors = [];
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const page = await browser.newPage({ viewport: { width: w, height: h } });
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(String(e)));
  const signoff = (name) => page.getByRole('button', { name, exact: true });
  await page.goto(URL_);
  await page.getByRole('button', { name: TOOL }).click();
  await page.screenshot({ path: out('1-picker', w), fullPage: true });
  await page.getByRole('button', { name: /^Run:/ }).click();
  await page.locator('[data-testid=signoff-option]').first().waitFor({ timeout: 30000 });
  await page.getByPlaceholder('Message the Coordinator').fill('Where does the total come from?');
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: out('2-signoff-waiting', w), fullPage: true });
  await page.getByRole('button', { name: 'Confirmed' }).first().click();
  await page.locator('[data-testid=signoff-option]').first().click();
  await page.getByText('run: finished').waitFor({ timeout: 30000 });
  await page.waitForTimeout(500);
  await page.screenshot({ path: out('3-finished-findings', w), fullPage: true });
  // second run, sent back: Errors tab
  await page.getByRole('button', { name: /^Run:/ }).click();
  await signoff('Send back').waitFor({ timeout: 30000 });
  await signoff('Send back').click();
  await page.getByText('run: failed').waitFor({ timeout: 30000 });
  await page.getByRole('tab', { name: /Errors/ }).click();
  await page.screenshot({ path: out('4-errors-tab', w), fullPage: true });
  await page.close();
}
await browser.close();
console.log(errors.length ? 'console errors:\n' + errors.join('\n') : 'no console errors');
