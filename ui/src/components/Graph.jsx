import React from 'react';

const DOT = { idle: 'bg-line', running: 'bg-run pulse', done: 'bg-ok', waiting: 'bg-info pulse', failed: 'bg-bad' };
const KIND = { code: 'CODE', agent: 'AGENT', human: 'PERSON' };

function Node({ title, sub, status = 'idle', kind }) {
  return (
    <div className={`border rounded px-3 py-2 min-w-0 ${status === 'running' ? 'border-run' : status === 'failed' ? 'border-bad' : status === 'waiting' ? 'border-info' : 'border-line'}`}
      data-status={status}>
      <div className="flex items-center gap-2">
        <span className={`inline-block w-2.5 h-2.5 rounded-full shrink-0 ${DOT[status] || DOT.idle}`} aria-hidden />
        <span className="text-sm break-words min-w-0">{title}</span>
        {kind && <span className="ml-auto text-[10px] font-mono text-mute">{KIND[kind]}</span>}
      </div>
      <div className="text-[11px] font-mono text-mute pl-4.5 pl-[18px]">{sub || status}</div>
    </div>
  );
}

export default function Graph({ state: s, tool }) {
  const dept = (s.run === null && tool?.department_name) || tool?.department_name || s.department || 'Department';
  const stepStatus = (id) => (s.status === 'waiting' && s.signoff?.step_id === id ? 'waiting' : s.stepStatus[id] || 'idle');
  return (
    <section className="panel" aria-labelledby="graph-h" data-testid="graph">
      <h2 id="graph-h" className="panel-h">Live graph <span>Coordinator → department → steps</span></h2>
      {s.run === null && !tool?.steps ? (
        <p className="p-4 text-sm text-mute">No run yet. Pick a tool on the left and press Run.</p>
      ) : (
        <div className="p-3 grid gap-3 md:grid-cols-[10rem_10rem_minmax(0,1fr)] items-start">
          <Node title="Coordinator" status={s.nodes.coordinator} />
          <Node title={dept} sub={`${s.nodes[`department:${s.department}`] || 'idle'} · owner`} status={s.nodes[`department:${s.department}`]} />
          <ol className="grid gap-2 sm:grid-cols-2 md:grid-cols-1 xl:grid-cols-2" aria-label="Tool steps">
            {(s.run === null ? tool.steps : s.steps).map((st, i) => (
              <li key={st.id}><Node title={`${i + 1}. ${st.title}`} kind={st.kind} status={stepStatus(st.id)} /></li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
