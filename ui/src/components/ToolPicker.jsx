import React, { useState } from 'react';
import { DEPARTMENTS } from '../departments.js';
import { role, synthNames, text } from '../copy.js';

// Catalog vocabulary (live|engine|calc|spec) shown in plain words; 'live' is not shown as a claim.
// U4 honest labels: tools the engine runs show the real mode from /api/health, not 'model run' on everything.
const STATUS_LABEL = { calc: 'Calculated only', spec: 'Spec only', 'not built': 'Not built' };
const MODE_LABEL = { mock: 'Demo mode', live: 'Live model' };
const modeLabel = (t, mode) => (t.unavailable ? 'Not built' : STATUS_LABEL[t.status] || MODE_LABEL[mode] || '');

export default function ToolPicker({ tools, selected, onSelect, onRun, running, mode }) {
  // Always show the 6 x 3 catalogue; tools the engine does not serve yet are listed but disabled.
  const served = new Map(tools.map((t) => [t.id, t]));
  const known = DEPARTMENTS.map((d) => [d.id, d.name, d.tools.map(([slug, name, star]) => (served.has(`${d.id}.${slug}`) ? { ...served.get(`${d.id}.${slug}`), starred: !!served.get(`${d.id}.${slug}`).starred } : null) || { id: `${d.id}.${slug}`, name, department: d.id, starred: false, status: 'not built', unavailable: true })]);
  const extra = [...new Set(tools.filter((t) => !DEPARTMENTS.some((d) => d.id === t.department)).map((t) => t.department))]
    .map((id) => [id, tools.find((t) => t.department === id).department_name, tools.filter((t) => t.department === id)]);
  const depts = [...known, ...extra].sort((a, b) => b[2].filter((t) => !t.unavailable).length - a[2].filter((t) => !t.unavailable).length);
  const sel = tools.find((t) => t.id === selected);
  // Phone (< 640 px): the tool list starts collapsed, like a dropdown; desktop starts open.
  const [open] = useState(() => typeof window === 'undefined' || !window.matchMedia || window.matchMedia('(min-width: 640px)').matches);
  return (
    <details open={open} className="panel group" data-testid="tool-picker">
      <summary className="panel-h cursor-pointer list-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus"><h2 id="picker-h" className="inline">Tools</h2> <span>{tools.length} served · <span aria-hidden className="group-open:hidden">show</span><span aria-hidden className="hidden group-open:inline">hide</span></span></summary>
      <div className="p-2 space-y-3 max-h-[60vh] lg:max-h-none overflow-auto">
        {depts.map(([id, name, list]) => (
          <div key={id}>
            <h3 className="text-xs font-semibold text-ink-2 px-1 mb-1">{name}</h3>
            <ul className="space-y-1">
              {list.map((t) => (
                <li key={t.id}>
                  <button data-testid={`tool-${t.id}`} data-starred={t.starred ? 'true' : 'false'} data-available={t.unavailable ? 'false' : 'true'} disabled={t.unavailable} onClick={() => onSelect(t.id)} aria-pressed={t.id === selected}
                    className={`w-full text-left px-2 py-1.5 rounded border text-sm flex items-center justify-between gap-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${t.id === selected ? 'border-ink bg-paper' : 'border-line hover:bg-paper'} disabled:opacity-40 disabled:hover:bg-transparent`}>
                    <span className="min-w-0"><span className="block">{t.starred && <span aria-label="first tool to run end to end" className="text-ink-2">★ </span>}{text(t.name)}</span><span className="block text-xs text-ink-2" title={synthNames(t.signoff_by) || undefined}>{t.unavailable ? 'not served by the engine yet' : `signs off: ${role(t.signoff_by)}`}</span></span>
                    <span data-testid={`tool-mode-${t.id}`} className="text-xs text-ink-2 shrink-0">{modeLabel(t, mode)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="p-2 border-t border-line">
        <button data-testid="run-start" className="btn w-full border-ink disabled:opacity-40" disabled={!sel || running} onClick={() => onRun(sel)}>
          {running ? 'Run in progress' : sel ? `Run: ${sel.name}` : 'Pick a tool to run'}
        </button>
      </div>
    </details>
  );
}
