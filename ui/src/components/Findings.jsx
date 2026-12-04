import React from 'react';
import { setFinding } from '../api.js';
const SEV = { High: 'text-bad border-bad/60', Medium: 'text-run border-run/60', Low: 'text-info border-info/60', Info: 'text-mute border-line' };
const ORDER = ['High', 'Medium', 'Low', 'Info'];
export const STATUSES = ['Open', 'Confirmed', 'Dismissed'];

export default function Findings({ state: s }) {
  const rows = [...s.findings].sort((a, b) => ORDER.indexOf(a.severity) - ORDER.indexOf(b.severity));
  return (
    <section className="panel" aria-labelledby="f-h" data-testid="findings">
      <h2 id="f-h" className="panel-h">Findings <span>{rows.length}</span></h2>
      <ul className="p-2 space-y-2">
        {rows.length === 0 && <li className="text-sm text-mute px-1">No findings yet.</li>}
        {rows.map((f) => (
          <li key={f.id} className={`border rounded p-2 ${f.status === 'Dismissed' ? 'opacity-50' : ''} border-line`}>
            <div className="flex items-center gap-2 mb-1">
              <span className={`text-[10px] font-mono border rounded px-1.5 ${SEV[f.severity]}`}>{f.severity.toUpperCase()}</span>
              <span className="text-sm">{f.title}</span>
            </div>
            <p className="text-xs text-mute mb-2">{f.detail}</p>
            <div className="flex gap-1" role="group" aria-label={`Status of ${f.title}`}>
              {STATUSES.map((st) => (
                <button key={st} aria-pressed={f.status === st} onClick={() => setFinding(s.run, f.id, st).catch(() => {})}
                  className={`text-xs font-mono px-2 py-0.5 rounded border focus-visible:outline focus-visible:outline-2 focus-visible:outline-info ${f.status === st ? 'border-info bg-info/10' : 'border-line text-mute hover:bg-line/60'}`}>{st}</button>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
