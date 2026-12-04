// Display-only copy rules for text that comes from the engine, catalog or specs (never edited at the source).
// Banned in visitor copy: demo, mock, verified (own word), live, scripted, processing, certified, tick glyphs.
// Values sent back to the API (choices, ids) must NOT go through these helpers.

// "Quantity surveyor (the QS recommends; ...)" -> role "Quantity surveyor"; names in "(demo: X)" -> tooltip "synthetic: X".
export const role = (s) => scrub(String(s ?? '').replace(/\s*\([^)]*\)/g, '').trim());
export const synthNames = (s) => {
  const out = [];
  for (const m of String(s ?? '').matchAll(/\(\s*demo\s*:\s*([^)]*)\)/gi)) out.push(m[1].trim());
  return out.length ? `synthetic: ${out.join('; ')}` : '';
};

const RULES = [
  [/\(\s*demo\s*:\s*/gi, '(synthetic: '],
  [/\bmock draft\b/gi, 'synthetic draft'],
  [/\b(mock|demo)\b/gi, 'synthetic'],
  [/\bverified\b/gi, 'checked'],
  [/\bscripted\b/gi, 'canned'],
  [/\bprocessing\b/gi, 'working'],
  [/\bcertified\b/gi, 'approved'],
  [/\blive\b/gi, 'model-run'],
  [/[✓✔✅✗✘❌]/g, ''],
];
export function scrub(s) {
  if (typeof s !== 'string') return s;
  let t = s;
  for (const [re, to] of RULES) t = t.replace(re, to);
  return t;
}
// "not live" is an allowed disclosure; keep it.
const keepNotLive = (s) => scrub(String(s).replace(/\bnot live\b/gi, '\u0000'))
  .replace(/\u0000/g, 'not live');
export const text = (s) => (typeof s === 'string' ? keepNotLive(s) : s);
