// Sign-off panel shots against the real API for the README. UI_URL default http://127.0.0.1:4173.
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const errs = [];
for (const [slug, id] of [['daily-site-report', 'site-gate.daily-site-report'], ['monthly-valuation-check', 'qs-office.monthly-valuation-check']]) {
  for (const w of [1440, 390]) {
    const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
    p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
    await p.goto(`${U}/?tool=${id}&run=1`);
    await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 30000 });
    await p.waitForTimeout(400);
    await p.locator('[data-testid=signoff-panel]').scrollIntoViewIfNeeded();
    await p.screenshot({ path: `docs/shots/real-signoff-${slug}-${w}.png`, fullPage: w === 1440 });
    await p.locator('[data-testid=signoff-panel]').screenshot({ path: `docs/shots/real-signoff-${slug}-${w}-panel.png` });
    await p.close();
  }
}
await b.close(); console.log(errs.length ? errs.join('\n') : 'no console errors');
