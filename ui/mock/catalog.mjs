// Synthetic catalogue for the fake event stream. Names from docs/plans/engine.md.
// Signer per tool: catalog/<dept>/<tool>.yaml `signoff_by` wins if the file exists,
// otherwise the required sign-off in specs/<dept>/<tool>.md (recorded in signers.mjs).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { SIGNERS } from './signers.mjs';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
import { DEPARTMENTS } from '../src/departments.js';
export { DEPARTMENTS };

// Top-level `status:` and `starred:` from catalog/<dept>/<tool>.yaml (regex, no YAML dependency).
function yamlTop(dept, slug) {
  const y = path.join(ROOT, 'catalog', dept, `${slug}.yaml`);
  if (!fs.existsSync(y)) return {};
  const txt = fs.readFileSync(y, 'utf8');
  const pick = (k) => (txt.match(new RegExp(`^${k}:\\s*["']?([A-Za-z_-]+)["']?`, 'm')) || [])[1];
  return { status: pick('status'), starred: pick('starred') };
}

function signer(dept, slug) {
  const y = path.join(ROOT, 'catalog', dept, `${slug}.yaml`);
  if (fs.existsSync(y)) {
    const m = fs.readFileSync(y, 'utf8').match(/^signoff_by:\s*["']?([^"'\n#]+?)["']?\s*(#.*)?$/m);
    if (m) return { by: m[1].trim(), source: `catalog/${dept}/${slug}.yaml` };
  }
  const k = `${dept}.${slug}`;
  return SIGNERS[k] || { by: 'Unassigned', source: 'ASSUMPTION' };
}

export const TOOLS = DEPARTMENTS.flatMap((d) => d.tools.map(([slug, name, star]) => {
  const sg = signer(d.id, slug);
  const y = yamlTop(d.id, slug);
  return { id: `${d.id}.${slug}`, name, department: d.id, department_name: d.name,
    signoff_by: sg.by, signoff_source: sg.source, signoff_options: sg.options,
    starred: y.starred !== undefined ? y.starred === 'true' : !!star, status: y.status || 'spec' };
}));

const FINDINGS = [
  ['High', 'Forecast finish 10 days past the key date', 'Synthetic: Northgate block B finish is 10 working days after the key date.'],
  ['Medium', 'Valuation over-claims item 4.2', 'Synthetic: claimed 80% against 60% measured on the Helmsford sample.'],
  ['Low', 'Two activities have no successor', 'Synthetic: A114 and A131 are open-ended.'],
  ['Info', 'Data date is 28 days old', 'Synthetic: Willow Reach update is dated four weeks back.'],
];

export function buildSteps(tool) {
  const who = tool.signoff_by;
  return [
    { id: 's1', kind: 'code', title: 'Load synthetic input', detail: 'Read fixture for ' + tool.name },
    { id: 's2', kind: 'code', title: 'Calculate figures', detail: 'calc.py: every number comes from code',
      finding: FINDINGS[0] },
    { id: 's3', kind: 'agent', title: 'Draft wording', detail: 'Agent drafts text using only the code result',
      say: 'Draft: the forecast finish is 10 days past the key date (figure from code). Item 4.2 looks over-claimed.',
      finding: FINDINGS[1] },
    { id: 's4', kind: 'code', title: 'Check wording against figures', detail: 'Every figure in the draft matches the code result',
      finding: FINDINGS[2] },
    { id: 's5', kind: 'human', title: `${who} sign-off`, detail: `Run waits for the ${who}`,
      signoff: { by: who, question: `Does the ${who} accept this output?`,
        shows: ['Figures table (from code)', 'Agent draft wording', 'Findings list'],
        options: tool.signoff_options || ['Sign off', 'Send back', 'Annotate'] } },
    { id: 's6', kind: 'code', title: 'Write result', detail: 'Store result and findings', finding: FINDINGS[3] },
  ];
}
