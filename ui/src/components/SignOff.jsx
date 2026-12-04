import React, { useState } from 'react';
import { signOff } from '../api.js';
import { text as t, role, synthNames } from '../copy.js';

// The contract allows shows to be a dict, list or string (engine/contract.py).
// Dicts become a key/value <dl>; lists one item per line; nested values recurse. Never JSON.
const label = (k) => {
  const t = String(k).replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/[_\-.]+/g, ' ').trim().toLowerCase();
  return t.charAt(0).toUpperCase() + t.slice(1);
};
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const scalar = (v) => (v === null || v === undefined || v === '' ? '–' : typeof v === 'boolean' ? (v ? 'yes' : 'no') : String(v));

function Value({ v, depth }) {
  if (Array.isArray(v)) {
    if (v.length === 0) return <span className="text-mute">–</span>;
    return (
      <ul className="space-y-0.5">
        {v.map((x, i) => (
          <li key={i} className={isObj(x) || Array.isArray(x) ? 'border-l border-line pl-2 my-1' : 'break-words'}><Value v={x} depth={depth + 1} /></li>
        ))}
      </ul>
    );
  }
  if (isObj(v)) {
    const entries = Object.entries(v);
    if (entries.length === 0) return <span className="text-mute">–</span>;
    return <Dict entries={entries} depth={depth + 1} />;
  }
  return <span className="break-words whitespace-pre-wrap">{t(scalar(v))}</span>;
}

// Values that need the full row: nested dicts/lists of dicts, and long or multi-line text.
const isBlock = (v) => isObj(v) || (Array.isArray(v) && v.some((x) => x !== null && typeof x === 'object'))
  || (typeof v === 'string' && (v.length > 48 || v.includes('\n')));

function Dict({ entries, depth = 0 }) {
  return (
    <dl className={`grid grid-cols-[minmax(5rem,9rem)_minmax(0,1fr)] gap-x-2 gap-y-1 text-[13px] ${depth ? 'mt-0.5' : ''}`}>
      {entries.map(([k, v]) => (
        isBlock(v) ? (
          <React.Fragment key={k}>
            <dt className="col-span-2 text-mute text-xs mt-1 break-words">{t(label(k))}</dt>
            <dd className="col-span-2 min-w-0 border-l border-line pl-2"><Value v={v} depth={depth} /></dd>
          </React.Fragment>
        ) : (
          <React.Fragment key={k}>
            <dt className="text-mute text-xs pt-px break-words">{t(label(k))}</dt>
            <dd className="min-w-0"><Value v={v} depth={depth} /></dd>
          </React.Fragment>
        )
      ))}
    </dl>
  );
}

function Shows({ shows }) {
  return (
    <div className="max-h-64 overflow-auto border border-line rounded p-2 mb-3" tabIndex={0} aria-label="What the signer sees" data-testid="signoff-shows">
      {isObj(shows) ? <Dict entries={Object.entries(shows)} /> : <Value v={shows} depth={0} />}
    </div>
  );
}

export default function SignOff({ state: s }) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const so = s.signoff;
  const act = async (choice) => {
    setBusy(true); setErr('');
    try { await signOff(s.run, so.signoff_id, choice, note); setNote(''); } catch (e) { setErr(e.message); }
    setBusy(false);
  };
  return (
    <section className={`panel ${so ? 'border-info' : ''}`} aria-labelledby="so-h" data-testid="signoff-panel" data-state={so ? 'waiting' : 'idle'}>
      <h2 id="so-h" className="panel-h">Sign-off {so && <span className="text-info pulse">waiting</span>}</h2>
      <div className="p-3 text-sm">
        {so ? (
          <>
            <p className="font-semibold" title={synthNames(so.by) || undefined}>{role(so.by)}</p>
            <p className="text-mute mb-2">{t(so.question)}</p>
            <p className="text-xs font-mono text-mute mb-1">WHAT THE {role(so.by).toUpperCase()} SEES</p>
            <Shows shows={so.shows} />
            <label className="block text-xs font-mono text-mute mb-1" htmlFor="so-note">Note (optional)</label>
            <input id="so-note" data-testid="signoff-note" value={note} onChange={(e) => setNote(e.target.value)} className="w-full bg-bg border border-line rounded px-2 py-1 mb-3" />
            <div className="flex flex-wrap gap-2">
              {so.options.map((o) => <button key={o} data-testid="signoff-option" data-option={o} className="btn" disabled={busy} onClick={() => act(o)}>{t(o)}</button>)}
            </div>
            {err && <p role="alert" className="text-bad mt-2">{err}</p>}
          </>
        ) : s.signoffDone ? (
          <p>{role(s.signoffDone.by)} chose <b>{t(s.signoffDone.choice)}</b>.{s.signoffDone.note && <span className="text-mute"> Note: {t(s.signoffDone.note)}</span>}</p>
        ) : (
          <p className="text-mute">When a spec's sign-off point is reached, the run stops here and waits for the named person.</p>
        )}
      </div>
    </section>
  );
}
