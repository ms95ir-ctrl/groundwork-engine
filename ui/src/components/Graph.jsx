import React, { useState } from 'react';
import Unverified from './Unverified.jsx';
import MockBadge from './MockBadge.jsx';
import { text, nodeLabel } from '../copy.js';
import { llmReason } from '../state.js';

const DOT = { idle: 'bg-line', running: 'bg-ink-2 pulse', done: 'bg-done', waiting: 'bg-ink-2 pulse', failed: 'bg-sev-high' };
const KIND = { code: 'Code', agent: 'Agent', human: 'Person' };

function Node({ title, sub, status = 'idle', kind, extra, id }) {
  return (
    <div data-testid={id ? `node-${id}` : undefined} className={`border rounded px-3 py-2 min-w-0 ${status === 'running' ? 'border-ink' : status === 'failed' ? 'border-sev-high' : status === 'waiting' ? 'border-ink' : 'border-line'}`}
      data-status={status}>
      <div className="flex items-center gap-2">
        <span className={`inline-block w-2.5 h-2.5 rounded-full shrink-0 ${DOT[status] || DOT.idle}`} aria-hidden />
        <span className="text-sm break-words min-w-0">{title}</span>
        {kind && <span className="ml-auto text-xs font-mono text-ink-2">{KIND[kind]}</span>}
      </div>
      <div className="text-xs font-mono text-ink-2 pl-[18px]">{sub || status}</div>
      {extra}
    </div>
  );
}

export default function Graph({ state: s, tool, ask }) {
  const [err, setErr] = useState('');
  const canRerun = !!s.run && s.status !== 'running';
  const rerun = (st) => ask(`Re-run from step ${st.id}`, { action: 'rerun', step_id: st.id })
  const dept = tool?.department_name || (s.department ? nodeLabel(`department:${s.department}`) : 'Department');
  const stepStatus = (id) => (s.status === 'waiting' && s.signoff?.step_id === id ? 'waiting' : s.stepStatus[id] || 'idle');
  return (
    <section className="panel" aria-labelledby="graph-h" data-testid="graph">
      <h2 id="graph-h" className="panel-h">Run graph <span>Coordinator → department → steps</span></h2>
      {s.handovers.length > 0 && (
        <div className="px-3 py-2 border-b border-line" data-testid="crew-handover" aria-label="Crew handover">
          <h3 className="text-xs font-mono text-ink-2 mb-1">Crew handover</h3>
          <ol className="space-y-1 text-sm">
            {s.handovers.map((h) => (
              <li key={h.seq} data-testid="handover-item" className="border-l-2 border-ink pl-2">
                <span className="font-mono text-xs"><b className="font-semibold">{h.from}</b> → <b className="font-semibold">{h.to}</b></span>
                <span className="block text-ink-2 break-words">{text(h.text)}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {s.run === null && !tool?.steps ? (
        <p className="p-4 text-sm text-ink-2">No run yet. Pick a tool on the left and press Run.</p>
      ) : (
        <div className="p-3 grid gap-3 md:grid-cols-[10rem_10rem_minmax(0,1fr)] items-start">
          <Node title="Coordinator" status={s.nodes.coordinator} />
          <Node id="department" title={text(dept)} sub={`${s.nodes[`department:${s.department}`] || 'idle'} · owner`} status={s.nodes[`department:${s.department}`]} />
          <ol className="grid gap-2 sm:grid-cols-2 md:grid-cols-1 xl:grid-cols-2" aria-label="Tool steps">
            {(s.run === null ? tool.steps : s.steps).map((st, i) => (
              <li key={st.id}><Node id={st.id} title={`${i + 1}. ${text(st.title)}`} kind={st.kind} status={stepStatus(st.id)}
                extra={s.run !== null && (
                  <div className="pl-[18px] mt-1 flex flex-wrap items-center gap-1.5">
                    <MockBadge stepId={st.id} reason={llmReason(s, st.id)} />
                    <Unverified stepId={st.id} flag={s.stepFlags[st.id]} findings={s.findings} />
                    {st.kind !== 'human' && <button data-testid={`rerun-${st.id}`} className="text-xs font-mono text-ink underline underline-offset-2 disabled:opacity-40 disabled:no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus"
                      disabled={!canRerun} title={canRerun ? 'Ask the Coordinator to re-run from this step' : 'Not while the run is running'} onClick={() => rerun(st)}>re-run from here</button>}
                  </div>)} /></li>
            ))}
          </ol>
        </div>
      )}
      {err && <p role="alert" className="px-3 pb-2 text-xs text-sev-high">{err}</p>}
    </section>
  );
}
