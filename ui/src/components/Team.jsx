import React, { useState } from 'react';
import { initials } from '../format.js';

const Avatar = ({ name, dark }) => (
  <span aria-hidden="true" className={`shrink-0 w-8 h-8 rounded-full grid place-items-center font-semibold text-sm ${dark ? 'bg-ink text-sheet' : 'bg-paper border border-ink text-ink'}`}>{initials(name)}</span>
);

function AgentChip({ a, inBox, needed, onToggle, disabled }) {
  return (
    <button type="button" draggable={!disabled} disabled={disabled}
      onDragStart={(e) => { e.dataTransfer.setData('text/plain', a.id); e.dataTransfer.effectAllowed = 'move'; }}
      onClick={() => onToggle(a.id)} data-testid={`agent-${a.id}`} data-in-box={inBox ? '1' : '0'}
      aria-label={`${a.name}, ${a.title}. ${inBox ? 'In the run box; press to take out.' : 'Press to put in the run box.'}`}
      title={`${a.specialty}\n\nTools: ${a.tools.map((t) => t.name).join('; ')}`}
      className={`text-left panel p-2 flex gap-2 items-center cursor-grab active:cursor-grabbing hover:border-ink disabled:opacity-60 disabled:cursor-default focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${needed ? 'border-act ring-1 ring-act' : ''}`}>
      <Avatar name={a.name} dark={inBox} />
      <span className="min-w-0 grid leading-tight">
        <span className="font-semibold text-ink text-sm">{a.name}</span>
        <span className="text-xs text-ink-2 truncate">{a.title.replace(' agent', '')}</span>
        {needed && <span className="text-[11px] text-act font-semibold">needed for this plan</span>}
      </span>
    </button>
  );
}

// The six agents on the bench, and the run box they are dragged into (or tapped into, on a phone).
export function TeamPicker({ agents, box, setBox, missing = [], disabled }) {
  const [over, setOver] = useState('');
  const toggle = (id) => setBox(box.includes(id) ? box.filter((x) => x !== id) : [...box, id]);
  const drop = (where) => (e) => {
    e.preventDefault(); setOver('');
    const id = e.dataTransfer.getData('text/plain');
    if (!agents.some((a) => a.id === id)) return;
    if (where === 'box' && !box.includes(id)) setBox([...box, id]);
    if (where === 'bench' && box.includes(id)) setBox(box.filter((x) => x !== id));
  };
  const zone = (where) => ({ onDragOver: (e) => { if (!disabled) { e.preventDefault(); setOver(where); } }, onDragLeave: () => setOver(''), onDrop: drop(where) });
  const bench = agents.filter((a) => !box.includes(a.id));
  const inBox = agents.filter((a) => box.includes(a.id));
  return (
    <section aria-labelledby="team-h" className="grid gap-2" data-testid="team">
      <div className="flex items-baseline justify-between gap-2">
        <h2 id="team-h" className="text-xs uppercase tracking-wide text-ink-2">Agents</h2>
        {!disabled && <span className="text-xs text-ink-2">
          drag into the run box, or tap ·{' '}
          <button type="button" className="underline hover:text-ink" onClick={() => setBox(agents.map((a) => a.id))} data-testid="all-agents">all six</button>
          {box.length > 0 && <> · <button type="button" className="underline hover:text-ink" onClick={() => setBox([])}>clear</button></>}
        </span>}
      </div>
      <div {...zone('bench')} data-testid="bench"
        className={`grid grid-cols-3 max-sm:grid-cols-2 gap-2 min-h-[52px] rounded ${over === 'bench' ? 'bg-grid' : ''}`}>
        {bench.map((a) => <AgentChip key={a.id} a={a} inBox={false} needed={missing.includes(a.id)} onToggle={toggle} disabled={disabled} />)}
        {bench.length === 0 && <span className="col-span-full text-xs text-ink-2 self-center">All six agents are in the run box.</span>}
      </div>
      <div {...zone('box')} data-testid="run-box" aria-label="Run box"
        className={`rounded border-2 border-dashed p-2 min-h-[72px] grid gap-2 grid-cols-3 max-sm:grid-cols-2 content-start ${over === 'box' ? 'border-ink bg-grid' : 'border-line'}`}>
        <span className="col-span-full text-xs uppercase tracking-wide text-ink-2">Run box{inBox.length ? ` · ${inBox.length} agent${inBox.length > 1 ? 's' : ''}` : ''}</span>
        {inBox.map((a) => <AgentChip key={a.id} a={a} inBox onToggle={toggle} disabled={disabled} />)}
        {inBox.length === 0 && <span className="col-span-full text-sm text-ink-2">Drag the agents you want on this job here. Your project manager tells you if someone is missing.</span>}
      </div>
    </section>
  );
}

const STATE = { waiting: 'waiting', working: 'working', asking: 'asking you', done: 'done', stopped: 'stopped', missing: 'not in the run box', ready: 'ready' };
const STATE_CLS = { working: 'border-act ring-1 ring-act', asking: 'border-act ring-2 ring-act', done: 'border-done', stopped: 'border-sev-high', missing: 'border-dashed border-sev-high opacity-80' };
const STEP_MARK = { done: '✓', running: '▸', 'sent back': '✕', failed: '✕' };

// PM on top, the agents on this job under it. Before the run: who does which tool. During the run: each
// box shows the step of the tool running now.
export function Organigram({ pm, plan, job }) {
  const steps = (job ? job.steps : plan.steps) || [];
  const live = job ? job.organigram : null;
  const missing = new Set(plan.missing_agents || []);
  const ids = live ? Object.keys(live) : plan.organigram.agents.map((a) => a.id);
  const agents = ids.map((id) => {
    const base = plan.organigram.agents.find((a) => a.id === id) || {};
    const l = live ? live[id] : {};
    return { id, name: l.name || base.name, title: l.title || base.title, steps: l.steps || base.steps || [],
      state: live ? l.state : (missing.has(id) ? 'missing' : 'ready'), now: live ? l.now : null };
  });
  const handoffs = plan.handoffs || [];
  const stepOf = (n) => steps.find((s) => s.n === n);
  return (
    <section aria-labelledby="org-h" data-testid="organigram" className="grid gap-2">
      <h2 id="org-h" className="text-xs uppercase tracking-wide text-ink-2">Organigram{job ? '' : ' (planned)'}</h2>
      <div className="flex justify-center">
        <div className="panel px-3 py-2 flex gap-2 items-center border-ink" data-testid="org-pm">
          <Avatar name={pm.name} dark />
          <span className="grid leading-tight"><span className="font-semibold">{pm.name}</span><span className="text-xs text-ink-2">{pm.title}</span></span>
        </div>
      </div>
      {/* connector: a line down from the PM and a bar across the agents */}
      <div aria-hidden="true" className="relative h-4"><span className="absolute left-1/2 top-0 h-full border-l border-ink" /></div>
      <div className={`grid gap-2 pt-3 border-t border-ink relative`} style={{ gridTemplateColumns: `repeat(${Math.min(agents.length, 3)}, minmax(0, 1fr))` }}>
        {agents.map((a) => (
          <div key={a.id} data-testid={`org-${a.id}`} data-state={a.state}
            className={`relative panel p-2 grid gap-1 content-start transition-colors ${STATE_CLS[a.state] || ''}`}>
            <span aria-hidden="true" className="absolute left-1/2 -top-3 h-3 border-l border-ink" />
            <div className="flex gap-2 items-center">
              <Avatar name={a.name} dark={a.state !== 'missing'} />
              <span className="grid leading-tight min-w-0">
                <span className="font-semibold text-sm">{a.name}</span>
                <span className={`text-xs ${a.state === 'working' || a.state === 'asking' ? 'text-act font-semibold' : a.state === 'missing' || a.state === 'stopped' ? 'text-sev-high' : 'text-ink-2'}`}>{STATE[a.state] || a.state}</span>
              </span>
            </div>
            <ul className="grid gap-0.5 text-xs">
              {a.steps.map((n) => {
                const s = stepOf(n) || {};
                return (
                  <li key={n} className={`flex gap-1 ${s.status === 'running' ? 'text-ink font-semibold' : 'text-ink-2'}`}>
                    <span className="font-mono w-3 shrink-0">{STEP_MARK[s.status] || n}</span><span>{s.tool_name}</span>
                  </li>
                );
              })}
            </ul>
            {a.now && <div className="text-xs border-t border-line pt-1 line-clamp-3" data-testid={`org-now-${a.id}`}><span className="text-ink-2">Now: </span>{a.now}</div>}
          </div>
        ))}
      </div>
      {handoffs.length > 0 && (
        <ul className="grid gap-0.5 text-xs text-ink-2 mt-1" data-testid="handoffs">
          {handoffs.map((h) => {
            const a = stepOf(h.from) || {}; const b = stepOf(h.to) || {};
            return (
              <li key={`${h.from}-${h.to}`}><span className="text-ink">{a.agent?.name}'s {String(a.tool_name).toLowerCase()} → {b.agent?.name}'s {String(b.tool_name).toLowerCase()}</span>: {h.what}</li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
