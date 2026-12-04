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
export const text = (s) => (typeof s === 'string' ? scrub(s) : s);

// Handover endpoints arrive as node ids (`coordinator`, `department:<id>`, `step:<id>`); show readable names.
import { DEPARTMENTS } from './departments.js';
const nice = (id) => id.replace(/[-_]+/g, ' ').replace(/^./, (c) => c.toUpperCase());
const key = (z) => String(z).replace(/[-_\s]+/g, '_');
export function nodeLabel(raw, steps = []) {
  const v = String(raw ?? '');
  if (v === 'coordinator') return 'Coordinator';
  if (v.startsWith('department:')) { const id = v.slice(11); const d = DEPARTMENTS.find((x) => key(x.id) === key(id)); return d ? d.name : nice(id); }
  if (v.startsWith('step:')) { const id = v.slice(5); const st = steps.find((x) => x.id === id) || steps.find((x) => key(x.id) === key(id)); return st ? st.title : nice(id); }
  return v;
}
