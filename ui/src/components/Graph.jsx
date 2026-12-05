import React, { useState } from 'react';
import Unverified from './Unverified.jsx';
import MockBadge from './MockBadge.jsx';
import { text, nodeLabel, role } from '../copy.js';
import { llmReason } from '../state.js';

// Step kinds, drawn like drawing callouts: code = solid ink box, agent = dashed draft box, human = sign-off box.
export const KIND = {
  code: { tag: () => 'CALCULATED', box: 'border-[1.5px] border-solid border-ink', tagCls: 'text-ink' },
  agent: { tag: () => 'DRAFT', box: 'border-[1.5px] border-dashed border-ink-2', tagCls: 'text-ink-2' },
  human: { tag: (r) => `SIGN-OFF: ${r || 'person'}`, box: 'border-2 border-act', tagCls: 'text-ink' },
};
const pad = (n) => String(n).padStart(2, '0');

function Tick() {
  return <svg aria-hidden width="12" height="12" viewBox="0 0 12 12" className="shrink-0"><path d="M2 6.5 5 9.5 10 3" fill="none" stroke="#2F7D4F" strokeWidth="2" /></svg>;
}
function Status({ status }) {
  if (status === 'running') return <span className="flex items-center gap-1.5 text-xs text-ink"><span aria-hidden className="inline-block w-3 h-3 rounded-full border-2 border-line border-t-ink animate-spin motion-reduce:animate-none" />Running</span>;
  if (status === 'done') return <span className="flex items-center gap-1.5 text-xs text-done"><Tick />Done</span>;
  if (status === 'failed') return <span className="text-xs text-sev-high font-semibold">Failed</span>;
  if (status === 'waiting') return <span className="text-xs text-ink font-semibold">Waiting for you</span>;
  return <span className="text-xs text-ink-2">Not started</span>;
}

function Swatch({ cls }) { return <span aria-hidden className={`inline-block w-3 h-3 rounded-sm bg-sheet align-[-2px] mr-1 ${cls}`} />; }

export default function Graph({ state: s, tool, ask }) {
  const [err] = useState('');
  const canRerun = !!s.run && s.status !== 'running';
  const rerun = (st) => ask(`Re-run from step ${st.id}`, { action: 'rerun', step_id: st.id });
  const dept = tool?.department_name || (s.department ? nodeLabel(`department:${s.department}`) : 'Department');
  const signer = role(s.signoffBy || tool?.signoff_by || '');
  const stepStatus = (id) => (s.status === 'waiting' && s.signoff?.step_id === id ? 'waiting' : s.stepStatus[id] || 'idle');
  const steps = s.run === null ? tool?.steps : s.steps;
  return (
    <section className="panel" aria-labelledby="graph-h" data-testid="graph">
      <h2 id="graph-h" className="panel-h">The run <span data-testid="node-department" data-status={s.nodes[`department:${s.department}`] || 'idle'}>Coordinator → {text(dept)}</span></h2>
      {s.handovers.length > 0 && (
        <div className="px-3 py-2 border-b border-line" data-testid="crew-handover" aria-label="Crew handover">
          <h3 className="text-xs text-ink-2 mb-1">Crew handover</h3>
          <ol className="space-y-1 text-sm">
            {s.handovers.map((h) => (
              <li key={h.seq} data-testid="handover-item" className="border-l-2 border-line pl-2">
                <span className="text-xs"><b className="font-semibold">{h.from}</b> → <b className="font-semibold">{h.to}</b></span>
                <span className="block text-ink-2 break-words">{text(h.text)}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
      {!steps ? (
        <p className="p-4 text-sm text-ink-2">Type a request above or pick a tool on the left.</p>
      ) : (
        <div className="p-3">
          <p className="text-xs text-ink-2 mb-2" data-testid="step-legend">
            <Swatch cls={KIND.code.box} />Calculated by code · <Swatch cls={KIND.agent.box} />Drafted by AI · <Swatch cls={KIND.human.box} />Signed by a person
          </p>
          <ol className="space-y-2" aria-label="Tool steps">
            {steps.map((st, i) => {
              const k = KIND[st.kind] || KIND.code;
              const status = stepStatus(st.id);
              return (
                <li key={st.id} data-testid={`node-${st.id}`} data-status={status} data-kind={st.kind}
                  className={`bg-sheet rounded px-3 py-2 min-w-0 ${k.box}`}>
                  <div className="flex items-baseline gap-3 min-w-0">
                    <span className="font-mono text-sm text-ink-2 shrink-0">{pad(i + 1)}</span>
                    <span className="text-sm break-words min-w-0 flex-1">{text(st.title)}</span>
                    <span data-testid={`step-kind-${st.id}`} data-kind={st.kind} className={`text-xs font-mono shrink-0 ${k.tagCls}`}>{k.tag(signer)}</span>
                  </div>
                  <div className="pl-8 mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                    <Status status={status} />
                    {s.run !== null && <>
                      <MockBadge stepId={st.id} reason={llmReason(s, st.id)} />
                      <Unverified stepId={st.id} flag={s.stepFlags[st.id]} findings={s.findings} />
                      {st.kind !== 'human' && <button data-testid={`rerun-${st.id}`} className="text-xs text-ink underline underline-offset-2 disabled:opacity-50 disabled:no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus"
                        disabled={!canRerun} title={canRerun ? 'Ask the Coordinator to re-run from this step' : 'Not while the run is running'} onClick={() => rerun(st)}>re-run from here</button>}
                    </>}
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      )}
      {err && <p role="alert" className="px-3 pb-2 text-xs text-sev-high">{err}</p>}
    </section>
  );
}
