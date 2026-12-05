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
    if (v.length === 0) return <span className="text-ink-2">–</span>;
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
    if (entries.length === 0) return <span className="text-ink-2">–</span>;
    return <Dict entries={entries} depth={depth + 1} />;
  }
  const num = typeof v === 'number' || /^[-+]?[\d\s.,:/%€$£-]+$|^\d{4}-\d{2}-\d{2}/.test(String(v ?? ''));
  return <span className={`break-words whitespace-pre-wrap ${num ? 'font-mono' : ''}`}>{t(scalar(v))}</span>;
}

// Values that need the full row: nested dicts/lists of dicts, and long or multi-line text.
const isBlock = (v) => isObj(v) || (Array.isArray(v) && v.some((x) => x !== null && typeof x === 'object'))
  || (typeof v === 'string' && (v.length > 48 || v.includes('\n')));

function Dict({ entries, depth = 0 }) {
  return (
    <dl className={`grid grid-cols-[minmax(5rem,9rem)_minmax(0,1fr)] gap-x-2 gap-y-1 text-sm ${depth ? 'mt-0.5' : ''}`}>
      {entries.map(([k, v]) => (
        isBlock(v) ? (
          <React.Fragment key={k}>
            <dt className="col-span-2 text-ink-2 text-xs mt-1 break-words">{t(label(k))}</dt>
            <dd className="col-span-2 min-w-0 border-l border-line pl-2"><Value v={v} depth={depth} /></dd>
          </React.Fragment>
        ) : (
          <React.Fragment key={k}>
            <dt className="text-ink-2 text-xs pt-px break-words">{t(label(k))}</dt>
            <dd className="min-w-0"><Value v={v} depth={depth} /></dd>
          </React.Fragment>
        )
      ))}
    </dl>
  );
}

function Shows({ shows }) {
  return (
    <div className="max-h-64 max-sm:max-h-40 overflow-auto border border-line rounded p-2 mb-3" tabIndex={0} aria-label="What the signer sees" data-testid="signoff-shows">
      {isObj(shows) ? <Dict entries={Object.entries(shows)} /> : <Value v={shows} depth={0} />}
    </div>
  );
}

// Primary button: the approving option (or the first one). Stamp wording and colour follow the decision.
const APPROVE = /^(accept|approve|sign off|sign|confirm|agree)/i;
const stampOf = (choice) => {
  const c = String(choice || '');
  if (APPROVE.test(c)) return { word: 'APPROVED', cls: 'border-done text-done' };
  if (/back/i.test(c)) return { word: 'SENT BACK', cls: 'border-sev-high text-sev-high' };
  if (/reject/i.test(c)) return { word: 'REJECTED', cls: 'border-sev-high text-sev-high' };
  return { word: t(c).toUpperCase(), cls: 'border-ink text-ink' };
};
export const stampDate = (ts) => {
  const d = ts ? new Date(typeof ts === 'number' && ts < 1e12 ? ts * 1000 : ts) : new Date();
  if (Number.isNaN(d.getTime())) return '';
  const p = (n) => String(n).padStart(2, '0');
  return `${p(d.getDate())} ${d.toLocaleString('en-GB', { month: 'short' }).toUpperCase()} ${d.getFullYear()} ${p(d.getHours())}:${p(d.getMinutes())}`;
};
// Honest labels (U4): the engine records the choice and sends nothing, so outward-sounding options
// say what the button does. The value sent back to the API is always the original option.
const human = (o) => { const x = String(o).replace(/[_-]+/g, ' ').trim(); return x.charAt(0).toUpperCase() + x.slice(1); };
export const optionLabel = (o) => {
  const v = String(o).trim();
  if (/^(accept|approve|sign|sign off|confirm)$/i.test(v)) return 'Approve';
  if (/\b(send|issue|submit|notify|email|publish|forward|release)\b/i.test(v.replace(/[_-]+/g, ' ')) && !/\b(back|not)\b/i.test(v.replace(/[_-]+/g, ' '))) return `Record decision: ${t(human(v)).toLowerCase()}`;
  return t(human(v));
};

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
  const primary = so ? (so.options.find((o) => APPROVE.test(o)) || so.options[0]) : null;
  const done = s.signoffDone;
  const stamp = done && stampOf(done.choice);
  return (
    <section className={`panel ${so ? 'border-2 border-act shadow-[0_1px_4px_rgba(31,35,40,0.08)] max-sm:fixed max-sm:inset-x-0 max-sm:bottom-0 max-sm:z-20 max-sm:max-h-[70vh] max-sm:overflow-auto max-sm:rounded-none max-sm:border-x-0 max-sm:border-b-0 max-sm:shadow-[0_-2px_8px_rgba(31,35,40,0.12)]' : ''}`} aria-labelledby="so-h" data-testid="signoff-panel" data-state={so ? 'waiting' : 'idle'}>
      <h2 id="so-h" className="panel-h max-sm:sticky max-sm:top-0 max-sm:bg-sheet max-sm:z-10">{so ? <>Waiting for you: {role(so.by)}</> : 'Sign-off'}</h2>
      <div className="p-3 text-sm">
        {so ? (
          <>
            <p className="text-ink mb-2" title={synthNames(so.by) || undefined}>{t(so.question)}</p>
            <p className="text-xs text-ink-2 mb-1">What the {role(so.by)} sees</p>
            <Shows shows={so.shows} />
            <label className="block text-xs text-ink-2 mb-1" htmlFor="so-note">Note (optional)</label>
            <input id="so-note" data-testid="signoff-note" value={note} onChange={(e) => setNote(e.target.value)} className="w-full bg-sheet border border-line rounded px-2 py-1 mb-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus" />
            <div className="flex flex-wrap items-center gap-2">
              {so.options.map((o) => <button key={o} data-testid="signoff-option" data-option={o} disabled={busy} onClick={() => act(o)}
                className={o === primary ? 'px-4 py-1.5 rounded border-2 border-act bg-act text-white text-[19px] font-semibold disabled:opacity-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus' : 'btn'}>{optionLabel(o)}</button>)}
            </div>
            {err && <p role="alert" className="text-sev-high mt-2">{err}</p>}
          </>
        ) : done ? (
          <div data-testid="signoff-done">
            <p className="sr-only">{role(done.by)} chose {t(done.choice)}.</p>
            <div data-testid="signoff-stamp" data-choice={done.choice} aria-hidden
              className={`inline-block -rotate-3 my-2 border-2 rounded px-3 py-2 font-mono font-semibold text-sm tracking-wide ${stamp.cls}`}>
              {[stamp.word, role(done.by).toUpperCase(), stampDate(done.ts)].filter(Boolean).join(' · ')}
            </div>
            {done.note && <p className="text-ink-2 mt-1">Note: {t(done.note)}</p>}
          </div>
        ) : (
          <p className="text-ink-2">When a spec's sign-off point is reached, the run stops here and waits for the named person.</p>
        )}
      </div>
    </section>
  );
}
