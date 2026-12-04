import React, { useState } from 'react';
import { sendChat } from '../api.js';

export default function Chat({ state: s }) {
  const [text, setText] = useState('');
  const [err, setErr] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    if (!text.trim() || !s.run) return;
    try { await sendChat(s.run, text.trim()); setText(''); setErr(''); } catch (x) { setErr(x.message); }
  };
  return (
    <section className="panel" aria-labelledby="chat-h" data-testid="chat">
      <h2 id="chat-h" className="panel-h">Chat <span>ask · instruct · re-run</span></h2>
      <ul className="p-2 h-40 overflow-auto text-sm space-y-1" aria-live="polite">
        {s.chat.length === 0 && <li className="text-mute">{s.run ? 'Ask the Coordinator about this run.' : 'Start a run to chat.'}</li>}
        {s.chat.map((m) => <li key={m.seq}><b className={m.actor === 'You' ? 'text-ok' : 'text-info'}>{m.actor}: </b>{m.text}</li>)}
      </ul>
      <form onSubmit={submit} className="p-2 border-t border-line flex gap-2">
        <label htmlFor="chat-in" className="sr-only">Message</label>
        <input id="chat-in" value={text} onChange={(e) => setText(e.target.value)} disabled={!s.run} placeholder="Message the Coordinator"
          className="flex-1 min-w-0 bg-bg border border-line rounded px-2 py-1 text-sm disabled:opacity-40" />
        <button className="btn" disabled={!s.run || !text.trim()}>Send</button>
      </form>
      {err && <p role="alert" className="px-3 pb-2 text-xs text-bad">{err}</p>}
    </section>
  );
}
