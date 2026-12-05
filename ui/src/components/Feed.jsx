import React, { useEffect, useRef, useState } from 'react';
import Unverified from './Unverified.jsx';
import MockBadge from './MockBadge.jsx';
import { text } from '../copy.js';
import { llmReason } from '../state.js';
const TABS = ['All', 'Agent', 'Crew', 'Code', 'Sign-off', 'Errors'];
const inTab = (f, t) => (t === 'All' ? true : t === 'Crew' ? !!f.handover : f.cat === t);
const COL = { Agent: 'text-info', Code: 'text-ok', 'Sign-off': 'text-run', Errors: 'text-bad', System: 'text-mute' };

export default function Feed({ feed, state }) {
  const [tab, setTab] = useState('All');
  const box = useRef(null);
  const rows = feed.filter((f) => inTab(f, tab));
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, [rows.length, tab]);
  return (
    <section className="panel" aria-labelledby="feed-h" data-testid="feed">
      <h2 id="feed-h" className="panel-h">Activity feed</h2>
      <div role="tablist" aria-label="Feed filter" className="flex flex-wrap gap-2 px-2 pt-2 pb-1 min-w-0">
        {TABS.map((t) => {
          const n = feed.filter((f) => inTab(f, t)).length;
          return (
            <button key={t} data-testid={`feed-tab-${t}`} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
              className={`px-2.5 py-1 rounded text-xs font-mono whitespace-nowrap shrink-0 border focus-visible:outline focus-visible:outline-2 focus-visible:outline-info ${tab === t ? 'border-info bg-info/10' : 'border-line text-mute hover:bg-line/60'}`}>
              {t} <span className={t === 'Errors' && n ? 'text-bad' : 'text-mute'}>{n}</span>
            </button>
          );
        })}
      </div>
      <ul ref={box} role="tabpanel" aria-live="polite" className="p-2 h-64 overflow-auto font-mono text-xs space-y-1">
        {rows.length === 0 && <li className="text-mute">Nothing here yet.</li>}
        {rows.map((f) => (
          <li key={f.seq + f.type} data-testid={f.handover ? 'feed-handover' : undefined} className={`flex flex-col sm:flex-row sm:gap-2 ${f.handover ? 'border-l-2 border-info pl-1' : ''}`}>
            <span className="flex gap-2 shrink-0"><span className="text-mute">{new Date(f.ts).toLocaleTimeString('en-GB')}</span>
            <span className={`${COL[f.cat]} sm:w-[4.5rem] whitespace-nowrap`}>{f.cat}</span></span>
            <span className="break-words min-w-0">{f.actor ? <b className="font-semibold">{text(f.actor)}: </b> : null}{text(f.text)}{f.type === 'agent.message' && <><MockBadge stepId={f.step_id} reason={llmReason(state, f.step_id)} />{state?.stepFlags[f.step_id] && <> <Unverified stepId={f.step_id} flag={state.stepFlags[f.step_id]} findings={state.findings} /></>}</>}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
