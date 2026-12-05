// WCAG 2.1 contrast check of the design tokens (ui/tailwind.config.js). Prints each text/background pair and AA result.
// Usage: node scripts/contrast.mjs   (exit 1 if a normal-text pair is below 4.5:1 or a large-text/UI pair below 3:1)
import cfg from '../tailwind.config.js';
const c = cfg.theme.extend.colors;
const L = (hex) => { const v = hex.slice(1).match(/../g).map((x) => parseInt(x, 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
const ratio = (a, b) => { const [x, y] = [L(a), L(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };
// [fg, bg, need, use]
const PAIRS = [
  ['ink', 'paper', 4.5, 'body text on page'], ['ink', 'sheet', 4.5, 'body text on cards'],
  ['ink-2', 'paper', 4.5, 'secondary text on page'], ['ink-2', 'sheet', 4.5, 'secondary text on cards'],
  ['done', 'sheet', 4.5, 'done tick, APPROVED stamp'], ['sev-high', 'sheet', 4.5, 'HIGH tag, SENT BACK stamp, failed'],
  ['sev-med', 'sheet', 4.5, 'MEDIUM tag'], ['sev-low', 'sheet', 4.5, 'LOW / INFO tag'],
  ['act', 'sheet', 3, 'sign-off border (UI component, non-text)'], ['act', 'paper', 3, 'sign-off border on page (non-text)'],
  ['white', 'act', 3, 'primary sign-off button text (large: 19 px semibold)'],
  ['focus', 'sheet', 3, 'focus ring (non-text)'], ['line', 'sheet', 1, 'divider (decorative, no requirement)'],
];
const col = (k) => (k === 'white' ? '#FFFFFF' : c[k]);
let bad = 0;
for (const [f, g, need, use] of PAIRS) { const r = ratio(col(f), col(g)); const pass = r >= need; if (!pass) bad++; console.log(`${f} on ${g}: ${r.toFixed(2)}:1 need ${need} ${pass ? 'PASS' : 'FAIL'} (${use})`); }
console.log(bad ? `contrast: ${bad} FAIL` : 'contrast: all AA pairs pass');
process.exit(bad ? 1 : 0);
