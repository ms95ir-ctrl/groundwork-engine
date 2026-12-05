import React from 'react';
import { setFinding } from '../api.js';
import { text } from '../copy.js';
const SEV = { High: 'text-sev-high border-sev-high', Medium: 'text-sev-med border-sev-med', Low: 'text-sev-low border-sev-low', Info: 'text-info border-line' };
const ORDER = ['High', 'Medium', 'Low', 'Info'];
export const STATUSES = ['Open', 'Confirmed', 'Dismissed'];

export default function Findings({ state: s, ask }) {
  const rows = [...s.findings].sort((a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity));
  return (
    <section className="panel" aria-labelledby="f-h" data-testid="findings">
      <h2 id="f-h" className="panel-h">Findings <span>{rows.filter((f) => f.status !== 'Superseded').length}</span></h2>
      <ul className="p-2 space-y-2">
        {rows.length === 0 && <li className="text-sm text-ink-2 px-1">Findings appear here as the run checks the data.</li>}
        {rows.map((f) => (
          <li key={f.id} id={`finding-${f.id}`} tabIndex={-1} data-testid={`finding-${f.id}`} data-severity={f.severity} className={`border rounded p-2 focus:outline focus:outline-2 focus:outline-focus ${f.status === 'Dismissed' ? 'opacity-50' : ''} ${f.status === 'Superseded' ? 'opacity-40' : ''} border-line`}>
            <div className="flex items-center gap-2 mb-1">
              <span className={`text-xs font-mono border rounded px-1.5 ${SEV[f.severity]}`}>{f.severity.toUpperCase()}</span>
              <span className={`text-sm ${f.status === 'Superseded' ? 'line-through' : ''}`}>{text(f.title)}</span>{f.status === 'Superseded' && <span data-testid="superseded" className="ml-auto text-xs font-mono text-ink-2">superseded by re-run</span>}
            </div>
            <p className="text-xs text-ink-2 mb-2">{text(f.detail)}</p>
            {f.status !== 'Superseded' && (<div className="flex flex-wrap items-center gap-1" role="group" aria-label={`Status of ${text(f.title)}`}>
              {STATUSES.map((st) => (
                <button key={st} aria-pressed={f.status === st} onClick={() => setFinding(s.run, f.id, st).catch(() => {})}
                  className={`text-xs font-mono px-2 py-0.5 rounded border focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${f.status === st ? 'border-ink bg-paper' : 'border-line text-ink-2 hover:bg-paper'}`}>{st}</button>
              ))}
              <button data-testid={`explain-${f.id}`} className="ml-auto text-xs font-mono text-ink underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus"
                onClick={() => ask(`Explain finding ${f.id}`, { action: 'explain', finding_id: f.id }).catch(() => {})}>explain</button>
            </div>)}
          </li>
        ))}
      </ul>
    </section>
  );
}
