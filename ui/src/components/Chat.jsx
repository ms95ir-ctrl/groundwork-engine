import React, { useState } from 'react';
import { text as t } from '../copy.js';
import Unverified from './Unverified.jsx';
import MockBadge from './MockBadge.jsx';
import { llmReason } from '../state.js';

function RefChip({ r }) {
  const o = typeof r === 'string' ? { label: r } : r;
  const target = o.finding_id || (o.type === 'finding' && o.id) ? `finding-${o.finding_id || o.id}` : null;
  const label = o.label || o.ref || o.id || o.step_id || o.finding_id;
  const cls = 'text-xs font-mono border border-line rounded px-1.5 py-px text-ink-2';
  return target
    ? <a href={`#${target}`} className={`${cls} underline`} onClick={(e) => { e.preventDefault(); const el = document.getElementById(target); if (el) { el.scrollIntoView({ block: 'center' }); el.focus({ preventScroll: true }); } }}>{t(String(label))}</a>
    : <span className={cls}>{String(label)}</span>;
}

export default function Chat({ state: s, ask, error }) {
  const [text, setText] = useState('');
  const [err, setErr] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    if (!text.trim() || !s.run) return;
    await ask(text.trim()); setText(''); setErr('');
  };
  return (
    <section className="panel" aria-labelledby="chat-h" data-testid="chat">
      <h2 id="chat-h" className="panel-h">Chat <span>ask · instruct · re-run</span></h2>
      <ul className="p-2 h-40 overflow-auto text-sm space-y-1" aria-live="polite">
        {s.chat.length === 0 && <li className="text-ink-2">{s.run ? 'Ask the Coordinator about this run.' : 'Start a run to chat.'}</li>}
        {s.chat.map((m) => {
          const stepRef = (m.refs || []).find((r) => r.type === 'step');
          const why = m.llm_mode === 'mock' ? m.llm_mode_reason : (stepRef && llmReason(s, stepRef.id));
          return <li key={m.seq} data-testid="chat-message"><b className={m.actor === 'You' ? 'text-done' : 'text-ink'}>{m.actor}: </b>{t(m.text)}{why && <> <MockBadge stepId={stepRef?.id || m.step_id} reason={why} /></>}{m.verified === false && <> <Unverified flag={{ verified: false, unsupported: m.unsupported, retried: m.retried }} findings={s.findings} /></>}{m.refs?.length > 0 && <span className="flex flex-wrap gap-1 mt-0.5" data-testid="chat-refs">{m.refs.map((r, i) => <RefChip key={i} r={r} />)}</span>}</li>;
        })}
      </ul>
      <form onSubmit={submit} className="p-2 border-t border-line flex gap-2">
        <label htmlFor="chat-in" className="sr-only">Message</label>
        <input id="chat-in" data-testid="chat-input" value={text} onChange={(e) => setText(e.target.value)} disabled={!s.run} placeholder="Message the Coordinator"
          className="flex-1 min-w-0 bg-sheet border border-line rounded px-2 py-1 text-base sm:text-sm disabled:opacity-40" />
        <button data-testid="chat-send" className="btn" disabled={!s.run || !text.trim()}>Send</button>
      </form>
      {(error || err) && <p role="alert" data-testid="chat-error" className="px-3 pb-2 text-xs text-sev-high">{error || err}</p>}
    </section>
  );
}
