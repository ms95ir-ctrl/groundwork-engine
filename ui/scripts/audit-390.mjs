// 390 px audit: horizontal overflow, tap targets (>= 44 px), font sizes (>= 12 px), plus per-panel shots.
// SET=before|after  TOOL=<tool id>  UI_URL=...   Shots: docs/shots/390-<SET>-<tool>-<panel>.png
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const SET = process.env.SET || 'after';
const TOOL = process.env.TOOL || 'qs-office.monthly-valuation-check';
const SLUG = TOOL.split('.')[1];
const W = Number(process.env.W || 390);
const T = (id) => `[data-testid="${id}"]`;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const p = await b.newPage({ viewport: { width: W, height: 844 } });
const errs = []; p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
await p.goto(`${U}/?tool=${TOOL}&run=1`);
await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
const shot = async (sel, name) => { const l = p.locator(sel).first(); await l.scrollIntoViewIfNeeded(); await l.screenshot({ path: `docs/shots/${W}-${SET}-${SLUG}-${name}.png` }); };
await shot(T('graph'), 'graph');
await shot(T('findings'), 'findings');
await shot(T('chat'), 'chat');
await shot(T('signoff-panel'), 'signoff');
if (await p.locator(T('unverified-badge')).count()) await shot(`${T('graph')} ${T('unverified-badge')} >> xpath=ancestor::li[1]`, 'unverified');
for (const t of ['All', 'Agent', 'Crew', 'Code', 'Sign-off', 'Errors']) { await p.click(T(`feed-tab-${t}`)); await shot(T('feed'), `feed-${t.toLowerCase()}`); }
await p.click(T('feed-tab-All'));
const r = await p.evaluate(() => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const d = (e) => `${e.tagName.toLowerCase()}${e.dataset.testid ? '[' + e.dataset.testid + ']' : ''} "${(e.innerText || e.value || e.getAttribute('aria-label') || '').trim().slice(0, 28)}"`;
  const scrollers = (e) => { for (let a = e.parentElement; a; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if ((o === 'auto' || o === 'scroll') && a.scrollWidth > a.clientWidth) return true; } return false; };
  const out = { docOverflow: document.documentElement.scrollWidth - innerWidth, overflow: [], small: [], font: {} };
  document.querySelectorAll('body *').forEach((e) => {
    if (!vis(e)) return;
    const r = e.getBoundingClientRect();
    if (r.right > innerWidth + 1 && !scrollers(e)) out.overflow.push(d(e) + ` right=${Math.round(r.right)}`);
  });
  document.querySelectorAll('button, a[href], input, select, textarea, [role=tab], [role=button]').forEach((e) => {
    if (!vis(e)) return; const r = e.getBoundingClientRect();
    if (r.height < 43.5 || r.width < 43.5) out.small.push(`${d(e)} ${Math.round(r.width)}x${Math.round(r.height)}`);
  });
  document.querySelectorAll('body *').forEach((e) => {
    if (!vis(e) || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) return;
    const fs = parseFloat(getComputedStyle(e).fontSize); if (fs < 12) { const k = fs + 'px'; (out.font[k] ||= []).push(d(e)); }
  });
  return out;
});
console.log(`${W}px ${SET} ${TOOL}: doc overflow ${r.docOverflow}px | element overflow ${r.overflow.length} | tap targets < 44: ${r.small.length} | text < 12px: ${Object.entries(r.font).map(([k, v]) => `${k} x${v.length}`).join(', ') || 0}`);
if (process.env.VERBOSE) { console.log('overflow', r.overflow.slice(0, 10)); console.log('small', [...new Set(r.small)].slice(0, 40)); console.log('font', Object.fromEntries(Object.entries(r.font).map(([k, v]) => [k, [...new Set(v)].slice(0, 8)]))); }
console.log(errs.length ? errs.join('\n') : 'no console errors');
await b.close();
