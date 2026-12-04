// Collects every rendered string (text, title, aria-label, placeholder) at several moments of a run and
// greps for words banned in visitor copy. Usage: UI_URL=... TOOLS=id1,id2 node scripts/copy-audit.mjs
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const TOOLS = (process.env.TOOLS || 'qs-office.monthly-valuation-check').split(',');
const BAD = /\b(demo|mock|verified|live|scripted|processing|certified)\b|[✓✔✅✗✘❌]/gi;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const hits = new Map();
const grab = async (p, where) => {
  const strings = await p.evaluate(() => [document.body.textContent, ...[...document.querySelectorAll('[title],[aria-label],[placeholder]')].map((e) => e.getAttribute('title') || e.getAttribute('aria-label') || e.getAttribute('placeholder'))]);
  for (const s of strings) for (const m of s.matchAll(BAD)) {
    const ctx = s.slice(Math.max(0, m.index - 30), m.index + m[0].length + 30).replace(/\s+/g, ' ');
    if (/not live/i.test(ctx) && m[0].toLowerCase() === 'live') continue;
    hits.set(`${where}: ${ctx}`, 1);
  }
};
for (const id of TOOLS) {
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
  await p.goto(`${U}/?tool=${id}`);
  await grab(p, `${id} picker`);
  await p.fill('[data-testid=request-input]', process.env.REQUEST || 'Check this month\u2019s valuation against the measured quantities'); await p.click('[data-testid=request-submit]'); await p.waitForTimeout(1200);
  await grab(p, `${id} route pick`);
  await p.click('[data-testid=run-start]');
  await p.locator('[data-testid=handover-item]').first().waitFor({ timeout: 4000 }).catch(() => {});
  await grab(p, `${id} running`);
  await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
  await grab(p, `${id} sign-off`);
  await p.locator('[data-testid=signoff-option]').first().click();
  await p.locator('[data-testid=run-status][data-status=finished],[data-testid=run-status][data-status=waiting],[data-testid=run-status][data-status=failed]').first().waitFor({ timeout: 60000 });
  await p.waitForTimeout(800);
  for (const tab of ['Agent', 'Code', 'Sign-off', 'Errors', 'All']) { await p.click(`[data-testid="feed-tab-${tab}"]`); await grab(p, `${id} feed ${tab}`); }
  await p.fill('#chat-in', 'Where does the total come from?'); await p.click('button:has-text("Send")'); await p.waitForTimeout(1200);
  await grab(p, `${id} chat`);
  await p.close();
}
await b.close();
console.log(hits.size ? 'BANNED WORDS RENDERED:\n' + [...hits.keys()].join('\n') : 'copy audit: no banned words rendered');
