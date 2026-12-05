// 390 px audit: overflow, tap targets (>= 44 px), font sizes (>= 12 px), plus clipping:
//   - scrollWidth > clientWidth with overflow hidden or clip
//   - text or a control running past its container or panel edge
//   - sibling tab or label boxes that overlap, or sit on the same row with no gap
// SET=before|after  TOOL=<tool id>  UI_URL=...  W=390|1440
// Shots: docs/shots/{W}-{SET}-{tool}-{panel}.png and 390-{SET}-request-box-long.png, 390-{SET}-feed-tabs.png
import { chromium } from 'playwright-core';
const U = process.env.UI_URL || 'http://127.0.0.1:4173';
const SET = process.env.SET || 'after';
const TOOL = process.env.TOOL || 'qs-office.monthly-valuation-check';
const SLUG = TOOL.split('.')[1];
const W = Number(process.env.W || 390);
const LONG = process.env.REQUEST || "Check this month's valuation against the measured quantities and last quarter's figures for the west outfall and the trial pits";
const T = (id) => `[data-testid="${id}"]`;

const clipCheck = () => {
  const vis = (e) => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const d = (e) => `${e.tagName.toLowerCase()}${e.dataset.testid ? '[' + e.dataset.testid + ']' : e.getAttribute('role') ? '[' + e.getAttribute('role') + ']' : ''} "${(e.value || e.innerText || e.getAttribute('aria-label') || e.getAttribute('placeholder') || '').trim().slice(0, 40)}"`;
  const hidden = (v) => v === 'hidden' || v === 'clip';
  const skip = (e) => {
    if (e.classList.contains('sr-only')) return true;
    if (e.clientWidth < 8 || e.clientHeight < 8) return true;
    const cs = getComputedStyle(e);
    if (cs.clipPath && cs.clipPath !== 'none') return true;
    const clip = cs.clip || '';
    if (clip && clip !== 'auto' && /rect\s*\(/i.test(clip)) return true;
    return false;
  };
  const out = { clipped: [], overlap: [] };
  document.querySelectorAll('body *').forEach((e) => {
    if (!vis(e) || skip(e)) return;
    const cs = getComputedStyle(e);
    const x = (hidden(cs.overflowX) || hidden(cs.overflow)) && e.scrollWidth > e.clientWidth + 1;
    const y = (hidden(cs.overflowY) || hidden(cs.overflow)) && e.scrollHeight > e.clientHeight + 1;
    if (x || y) out.clipped.push(`hidden-overflow ${d(e)} scroll ${e.scrollWidth}x${e.scrollHeight}>client ${e.clientWidth}x${e.clientHeight}`);
  });
  document.querySelectorAll('input, textarea, [role=tab], [data-testid="request-input"], [data-testid="request-box"], [data-testid="feed"]').forEach((e) => {
    if (!vis(e)) return;
    const panel = e.closest('.panel') || e.parentElement;
    if (!panel) return;
    const pr = panel.getBoundingClientRect();
    const r = e.getBoundingClientRect();
    if (r.right > pr.right + 1.5) out.clipped.push(`past-panel ${d(e)} right ${Math.round(r.right)} > panel ${Math.round(pr.right)}`);
  });
  // Tab (or a tab's label) cut off by the tablist or the feed panel, even when the bar scrolls.
  document.querySelectorAll('[role=tab]').forEach((e) => {
    if (!vis(e)) return;
    const bar = e.parentElement;
    const br = bar.getBoundingClientRect();
    const r = e.getBoundingClientRect();
    if (r.right > br.right + 1.5 || r.left < br.left - 1.5) out.clipped.push(`tab-cut ${d(e)} box ${Math.round(r.left)}-${Math.round(r.right)} bar ${Math.round(br.left)}-${Math.round(br.right)}`);
    if (e.scrollWidth > e.clientWidth + 1) out.clipped.push(`tab-text-clip ${d(e)} scroll ${e.scrollWidth}>client ${e.clientWidth}`);
  });
  const boxes = [...document.querySelectorAll('[role=tab], [data-testid="request-box"] label, .panel-h span')].filter(vis);
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      if (boxes[i].parentElement !== boxes[j].parentElement) continue;
      const a = boxes[i].getBoundingClientRect(), b = boxes[j].getBoundingClientRect();
      const ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (ox > 0.5 && oy > 0.5) out.overlap.push(`${d(boxes[i])} overlaps ${d(boxes[j])} by ${Math.round(ox)}x${Math.round(oy)}`);
      else if (Math.abs(a.top - b.top) < 8) {
        const gap = a.left < b.left ? b.left - a.right : a.left - b.right;
        if (gap < 1) out.overlap.push(`no-gap ${d(boxes[i])} / ${d(boxes[j])} gap=${gap.toFixed(1)}`);
      }
    }
  }
  return out;
};

const logClip = (screen, c) => {
  const n = c.clipped.length + c.overlap.length;
  console.log(`${W}px ${SET} screen ${screen}: ${c.clipped.length} clipped, ${c.overlap.length} overlap/no-gap | ${n ? 'FAIL' : 'PASS'}`);
  if (n && (process.env.VERBOSE || process.env.EXPECT !== 'fail')) {
    if (c.clipped.length) console.log('  clipped:', c.clipped);
    if (c.overlap.length) console.log('  overlap:', c.overlap);
  }
  return c;
};

const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const p = await b.newPage({ viewport: { width: W, height: 844 } });
const errs = []; p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
const shot = async (sel, name) => { const l = p.locator(sel).first(); await l.scrollIntoViewIfNeeded(); await l.screenshot({ path: `docs/shots/${W}-${SET}-${name}.png` }); };

const allClips = [];
const collect = (screen, c) => { allClips.push({ screen, ...c }); return logClip(screen, c); };

// (a) picker, then request box with long text, then route pick (Enter still submits)
await p.goto(U + '/');
await p.locator(T('tool-picker')).waitFor({ timeout: 15000 });
await shot(T('tool-picker'), 'picker');
collect('picker', await p.evaluate(clipCheck));

await p.locator(T('request-input')).fill(LONG);
await p.waitForFunction((sel) => { const el = document.querySelector(sel); return el && el.scrollWidth <= el.clientWidth + 1 && el.scrollHeight <= el.clientHeight + 1; }, T('request-input'), { timeout: 3000 }).catch(() => {});
await shot(T('request-box'), 'request-box-long');
collect('request-box-long', await p.evaluate(clipCheck));
// Enter should still submit the request (it did when this was a single-line input).
await p.locator(T('request-input')).press('Enter');
let enterOk = false;
try { await p.locator(`${T('route-pick')}, ${T('route-reason')}`).first().waitFor({ timeout: 8000 }); enterOk = true; } catch { enterOk = false; }
if (enterOk && await p.locator(T('route-pick')).count()) await shot(T('route-pick'), 'route-pick');
const clipReq = collect('route-pick', await p.evaluate(clipCheck));

// existing run-flow checks (graph, handover, findings, chat, feed tabs, unverified)
await p.goto(`${U}/?tool=${TOOL}&run=1`);
await p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
await shot(T('graph'), `${SLUG}-graph`);
collect('graph', await p.evaluate(clipCheck));
if (await p.locator(T('crew-handover')).count()) {
  await shot(T('crew-handover'), `${SLUG}-handover`);
  collect('crew-handover', await p.evaluate(clipCheck));
}
await shot(T('findings'), `${SLUG}-findings`);
collect('findings', await p.evaluate(clipCheck));
await shot(T('chat'), `${SLUG}-chat`);
collect('chat', await p.evaluate(clipCheck));
await shot(T('signoff-panel'), `${SLUG}-signoff`);
collect('sign-off', await p.evaluate(clipCheck));
if (await p.locator(T('unverified-badge')).count()) {
  await shot(`${T('graph')} ${T('unverified-badge')} >> xpath=ancestor::li[1]`, `${SLUG}-unverified`);
  collect('unverified-badge', await p.evaluate(clipCheck));
} else {
  console.log(`${W}px ${SET} screen unverified-badge: SKIP (not on this tool/run)`);
}
for (const t of ['All', 'Agent', 'Crew', 'Code', 'Sign-off', 'Errors']) {
  await p.click(T(`feed-tab-${t}`));
  await shot(T('feed'), `${SLUG}-feed-${t.toLowerCase()}`);
  collect(`feed-tab-${t}`, await p.evaluate(clipCheck));
}
await p.click(T('feed-tab-All'));
await shot(`${T('feed')} [role=tablist]`, 'feed-tabs');
const clipFeed = collect('feed-tabs', await p.evaluate(clipCheck));

// mock-badge: mock server emits llm.mode when the UI starts a run with ?fallback=no-key
await p.goto(`${U}/?tool=${TOOL}&run=1&fallback=no-key`);
try {
  await p.locator(T('mock-badge')).first().waitFor({ timeout: 60000 });
  await shot(T('graph'), `${SLUG}-mock-badge`);
  collect('mock-badge', await p.evaluate(clipCheck));
} catch {
  console.log(`${W}px ${SET} screen mock-badge: SKIP (badge not shown; serve the mock with this UI)`);
}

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

const clipped = allClips.flatMap((c) => c.clipped);
const overlap = allClips.flatMap((c) => c.overlap);
const issues = { requestBox: clipped.filter((s) => /request-input|request-box|Ask the Coordinator/i.test(s)), tabs: [...clipped.filter((s) => /tab|feed-tab|Sign-off|Errors|feed\]/i.test(s)), ...overlap] };
const fail = clipped.length + overlap.length;
console.log(`${W}px ${SET} ${TOOL}: doc overflow ${r.docOverflow}px | element overflow ${r.overflow.length} | tap targets < 44: ${r.small.length} | text < 12px: ${Object.entries(r.font).map(([k, v]) => `${k} x${v.length}`).join(', ') || 0}`);
console.log(`${W}px ${SET} clip: ${clipped.length} clipped, ${overlap.length} overlap/no-gap | Enter submits: ${enterOk} | request-box issues: ${issues.requestBox.length} | tab issues: ${issues.tabs.length} | ${fail ? 'FAIL' : 'PASS'}`);
if (process.env.VERBOSE || fail) {
  if (clipped.length) console.log('clipped:', clipped);
  if (overlap.length) console.log('overlap:', overlap);
}
if (process.env.VERBOSE) { console.log('overflow', r.overflow.slice(0, 10)); console.log('small', [...new Set(r.small)].slice(0, 20)); }
console.log(errs.length ? errs.join('\n') : 'no console errors');
await b.close();
if (fail && process.env.EXPECT !== 'fail') process.exitCode = 1;
if (!fail && process.env.EXPECT === 'fail') { console.log('expected FAIL but got PASS'); process.exitCode = 1; }
