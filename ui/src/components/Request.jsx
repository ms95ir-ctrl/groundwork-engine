import React from 'react';
import { SECTOR, initials } from '../format.js';

// The three project managers, side by side and scrollable. The project's own sector PM is chosen first.
export function PmStrip({ pms, selected, onSelect, project, disabled }) {
  return (
    <section aria-labelledby="pm-h" data-testid="pm-strip">
      <h2 id="pm-h" className="text-xs uppercase tracking-wide text-ink-2 mb-2">Project manager</h2>
      <div className="flex gap-2 overflow-x-auto snap-x pb-1">
        {pms.map((pm) => {
          const own = project && project.sector === pm.sector;
          return (
            <button key={pm.id} type="button" disabled={disabled} onClick={() => onSelect(pm.id)} aria-pressed={pm.id === selected}
              data-testid={`pm-${pm.id}`} title={`${pm.background}\n\nLooks at first: ${pm.looks_at_first}\n\n${pm.stance}`}
              className={`snap-start shrink-0 w-[260px] text-left panel p-2.5 flex gap-2.5 items-start hover:border-ink disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${pm.id === selected ? 'border-ink ring-1 ring-ink' : ''}`}>
              <span className="shrink-0 w-9 h-9 rounded-full bg-ink text-sheet grid place-items-center font-semibold" aria-hidden="true">{initials(pm.name)}</span>
              <span className="min-w-0 grid">
                <span className="font-semibold text-ink">{pm.name} <span className="font-normal text-ink-2 text-xs">· {SECTOR[pm.sector] || pm.sector}{own ? ', this project' : ''}</span></span>
                <span className="text-xs text-ink-2 line-clamp-2">{pm.looks_at_first}</span>
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

// Real requests an engineer gets: one-tool jobs and team jobs. A click puts the text in the request box.
export function Prompts({ prompts, onPick, disabled }) {
  return (
    <div className="grid gap-1 min-w-0">
    <div className="text-xs uppercase tracking-wide text-ink-2">Example requests <span className="normal-case tracking-normal">· {prompts.length}, scroll sideways for more</span></div>
    <div className="flex gap-2 overflow-x-auto pb-1" data-testid="prompts" aria-label="Example requests">
      {prompts.map((p) => (
        <button key={p.id} type="button" disabled={disabled} onClick={() => onPick(p.text)} data-testid={`prompt-${p.id}`}
          className="shrink-0 max-w-[300px] text-left text-xs px-2.5 py-1.5 rounded border border-line bg-sheet hover:border-ink disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus">
          <span className="block text-ink-2 uppercase tracking-wide text-[10px]">{p.kind === 'team' ? 'Team' : 'One tool'}</span>
          <span className="line-clamp-2">{p.text}</span>
        </button>
      ))}
    </div>
    </div>
  );
}

export function RequestBox({ value, onChange, onPlan, pm, project, disabled, busy }) {
  const ready = value.trim() && project && !disabled;
  return (
    <form className="grid gap-2" onSubmit={(e) => { e.preventDefault(); if (ready) onPlan(); }}>
      <label htmlFor="request" className="text-xs uppercase tracking-wide text-ink-2">
        Your request{pm ? ` to ${pm.name}` : ''}{project ? `, on ${project.name}` : ''}
      </label>
      <div className="flex gap-2 max-sm:flex-col">
        <textarea id="request" data-testid="request" rows={2} value={value} disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (ready) onPlan(); } }}
          placeholder={project ? 'Pick an example above or write your own, e.g. "Check this month\'s payment application"' : 'Choose a project first'}
          className="flex-1 panel px-3 py-2 text-sm resize-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus disabled:opacity-60" />
        <button type="submit" disabled={!ready || busy} data-testid="plan"
          className="btn sm:self-stretch font-semibold border-ink">{busy ? 'Planning…' : `Ask ${pm ? pm.name : 'the PM'} for a plan`}</button>
      </div>
    </form>
  );
}
