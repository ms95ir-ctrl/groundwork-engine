import React, { useEffect, useRef, useState } from 'react';
const TABS = ['All', 'Agent', 'Code', 'Sign-off', 'Errors'];
const COL = { Agent: 'text-info', Code: 'text-ok', 'Sign-off': 'text-run', Errors: 'text-bad', System: 'text-mute' };

export default function Feed({ feed }) {
  const [tab, setTab] = useState('All');
  const box = useRef(null);
  const rows = tab === 'All' ? feed : feed.filter((f) => f.cat === tab);
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight; }, [rows.length, tab]);
  return (
    <section className="panel" aria-labelledby="feed-h" data-testid="feed">
      <h2 id="feed-h" className="panel-h">Activity feed</h2>
      <div role="tablist" aria-label="Feed filter" className="flex gap-1 px-2 pt-2 overflow-x-auto">
        {TABS.map((t) => {
          const n = t === 'All' ? feed.length : feed.filter((f) => f.cat === t).length;
          return (
            <button key={t} data-testid={`feed-tab-${t}`} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
              className={`px-2.5 py-1 rounded text-xs font-mono whitespace-nowrap border focus-visible:outline focus-visible:outline-2 focus-visible:outline-info ${tab === t ? 'border-info bg-info/10' : 'border-line text-mute hover:bg-line/60'}`}>
              {t} <span className={t === 'Errors' && n ? 'text-bad' : 'text-mute'}>{n}</span>
            </button>
          );
        })}
      </div>
      <ul ref={box} role="tabpanel" aria-live="polite" className="p-2 h-64 overflow-auto font-mono text-xs space-y-1">
        {rows.length === 0 && <li className="text-mute">Nothing here yet.</li>}
        {rows.map((f) => (
          <li key={f.seq + f.type} className="flex gap-2">
            <span className="text-mute shrink-0">{new Date(f.ts).toLocaleTimeString('en-GB')}</span>
            <span className={`${COL[f.cat]} shrink-0 w-[4.5rem] whitespace-nowrap`}>{f.cat}</span>
            <span className="break-words min-w-0">{f.actor ? <b className="font-semibold">{f.actor}: </b> : null}{f.text}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
