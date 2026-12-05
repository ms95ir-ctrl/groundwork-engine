import React, { useEffect, useReducer, useRef, useState, useCallback } from 'react';
import { getTools, startRun, openEvents, sendChat, getRun } from './api.js';
import { reduce, initial } from './state.js';
import ToolPicker from './components/ToolPicker.jsx';
import Graph from './components/Graph.jsx';
import Feed from './components/Feed.jsx';
import SignOff from './components/SignOff.jsx';
import Findings from './components/Findings.jsx';
import Chat from './components/Chat.jsx';
import RequestBox from './components/RequestBox.jsx';
import MockBadge from './components/MockBadge.jsx';

const STATUS_COLOUR = { idle: 'text-ink-2', running: 'text-ink', waiting: 'text-ink font-semibold', finished: 'text-done', failed: 'text-sev-high' };

export default function App() {
  const [tools, setTools] = useState([]);
  const [err, setErr] = useState('');
  const [sel, setSel] = useState(null);
  const [conn, setConn] = useState('');
  const [chatErr, setChatErr] = useState('');
  const [s, dispatch] = useReducer(reduce, initial);
  const close = useRef(null);
  const lastSeq = useRef(0);
  const connRef = useRef('');
  const runRef = useRef(null);

  useEffect(() => { getTools().then(setTools).catch((e) => setErr(`Cannot reach the engine API: ${e.message}`)); }, []);
  const preset = useRef(false);
  useEffect(() => () => close.current && close.current(), []);

  const start = useCallback(async (tool, routeId) => {
    if (close.current) close.current();
    dispatch({ type: 'reset' }); setChatErr('');
    setErr('');
    try {
      const raw = new URLSearchParams(window.location.search).get('fallback');
      const allow = { 'no key': 'no key', 'no-key': 'no key', 'cap reached': 'cap reached', 'cap-reached': 'cap reached',
        'phase cap reached': 'phase cap reached', 'phase-cap-reached': 'phase cap reached' };
      const fallback = allow[String(raw || '').replace(/\+/g, ' ').trim().toLowerCase()];
      const { run_id } = await startRun(tool.id, {}, routeId, fallback ? { llm_fallback: fallback } : {});
      lastSeq.current = 0; runRef.current = run_id;
      getRun(run_id).then((d) => dispatch({ type: 'hydrate.steps', steps: d.steps })).catch(() => {});
      close.current = openEvents(run_id, (e) => { lastSeq.current = Math.max(lastSeq.current, e.seq || 0); dispatch(e); }, (c) => { connRef.current = c; setConn(c); });
    } catch (e) { setErr(`Could not start the run: ${e.message}`); }
  }, []);

  // ?run_id=<id> reopens an existing run (stream replays from the start; step verdicts also hydrate from GET /api/runs/:id).
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('run_id');
    if (!id || runRef.current) return;
    runRef.current = id; lastSeq.current = 0;
    getRun(id).then((d) => dispatch({ type: 'hydrate.steps', steps: d.steps })).catch(() => {});
    close.current = openEvents(id, (e) => { lastSeq.current = Math.max(lastSeq.current, e.seq || 0); dispatch(e); }, (c) => { connRef.current = c; setConn(c); });
  }, []);

  // ?tool=<tool_id> preselects a tool; ?run=1 also starts it (once, when the tool list has loaded).
  useEffect(() => {
    if (preset.current || tools.length === 0) return;
    const q = new URLSearchParams(window.location.search);
    const t = tools.find((x) => x.id === q.get('tool'));
    if (!t) return;
    preset.current = true;
    setSel(t.id);
    if (q.get('run') === '1') start(t);
  }, [tools, start]);

  // Chat, re-run and explain answers arrive after the run's stream has closed (the API closes it at
  // run.finished / run.failed), so reopen the stream after the last seen event once a message is sent.
  const ask = useCallback(async (text, extra) => {
    const run = runRef.current;
    setChatErr('');
    try { await sendChat(run, text, extra); } catch (e) { setChatErr(e.message); return; }
    if (connRef.current === 'ended' && run === runRef.current) {
      if (close.current) close.current();
      close.current = openEvents(run, (e) => { lastSeq.current = Math.max(lastSeq.current, e.seq || 0); dispatch(e); }, (c) => { connRef.current = c; setConn(c); }, lastSeq.current);
    }
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 border-b border-line">
        <h1 className="font-mono font-semibold tracking-wide">GROUNDWORK <span className="text-ink-2">/ war room</span></h1>
        <span className="text-xs text-ink-2">Code calculates. The agent drafts. A person signs off.</span>
        <span className="ml-auto text-xs font-mono flex items-center gap-2">
          <span className="border border-line rounded px-2 py-0.5 text-ink-2">synthetic data</span>
          <span className={STATUS_COLOUR[s.status]} role="status" data-testid="run-status" data-status={s.status}>run: {s.status}</span>
          {s.runLlm && <MockBadge reason={s.runLlm.reason} />}
          {conn && <span className="text-ink-2">stream: {conn}</span>}
        </span>
      </header>
      {err && <div role="alert" className="px-4 py-2 text-sm bg-sheet text-sev-high border-b border-sev-high">{err}</div>}
      <div className="px-3 pt-3">
        <RequestBox tools={tools} running={s.status === 'running' || s.status === 'waiting'}
          onConfirm={(t, rid) => { setSel(t.id); start(t, rid); }}
          onChange={() => { const b = document.querySelector('[data-testid=tool-picker] button:not([disabled])'); if (b) { b.scrollIntoView({ block: 'center' }); b.focus(); } }} />
      </div>
      <main className="flex-1 grid grid-cols-[minmax(0,1fr)] gap-3 p-3 lg:grid-cols-[18rem_minmax(0,1fr)_22rem] items-start">
        <ToolPicker tools={tools} selected={sel} onSelect={setSel} onRun={start} running={s.status === 'running' || s.status === 'waiting'} />
        <div className="grid grid-cols-[minmax(0,1fr)] gap-3 min-w-0">
          <Graph ask={ask} state={s} tool={tools.find((t) => t.id === sel)} />
          <Feed feed={s.feed} state={s} />
        </div>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-3 min-w-0">
          <SignOff state={s} />
          <Findings ask={ask} state={s} />
          <Chat ask={ask} state={s} error={chatErr} />
        </div>
      </main>
      <footer className="px-4 py-2 text-xs text-ink-2 border-t border-line">
        Synthetic data only. Not deployed. Engine architecture based on Peon by Salto7.
      </footer>
    </div>
  );
}
