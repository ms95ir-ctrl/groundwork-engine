import React, { useEffect, useReducer, useRef, useState, useCallback } from 'react';
import { getHealth, getTools, startRun, openEvents, sendChat, getRun } from './api.js';
import { reduce, initial } from './state.js';
import { text } from './copy.js';
import ToolPicker from './components/ToolPicker.jsx';
import Graph from './components/Graph.jsx';
import Feed from './components/Feed.jsx';
import SignOff from './components/SignOff.jsx';
import Findings from './components/Findings.jsx';
import Chat from './components/Chat.jsx';
import RequestBox from './components/RequestBox.jsx';
import MockBadge from './components/MockBadge.jsx';

// Faint drawing grid, 24 px squares, behind the run column only.
const GRID = { backgroundColor: '#F7F5F0', backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24'%3E%3Cpath d='M24 0H0V24' fill='none' stroke='%23ECE8E0'/%3E%3C/svg%3E\")", backgroundSize: '24px 24px' };
const MODE = { mock: 'DEMO MODE', live: 'LIVE MODEL' };

function Cell({ label, children, testid, className = '' }) {
  return (
    <div data-testid={testid} className={`px-3 py-1.5 sm:py-2 border-ink border-r last:border-r-0 min-w-0 truncate ${className}`}>
      {label && <span className="text-ink-2 mr-1">{label}</span>}{children}
    </div>
  );
}

export default function App() {
  const [tools, setTools] = useState([]);
  const [err, setErr] = useState('');
  const [sel, setSel] = useState(null);
  const [conn, setConn] = useState('');
  const [chatErr, setChatErr] = useState('');
  const [tab, setTab] = useState('activity');
  const [mode, setMode] = useState('');
  const [s, dispatch] = useReducer(reduce, initial);
  const close = useRef(null);
  const lastSeq = useRef(0);
  const connRef = useRef('');
  const runRef = useRef(null);

  useEffect(() => { getHealth().then((h) => setMode(h.llm_mode || '')).catch(() => {}); }, []);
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
    setChatErr(''); setTab('chat');
    try { await sendChat(run, text, extra); } catch (e) { setChatErr(e.message); return; }
    if (connRef.current === 'ended' && run === runRef.current) {
      if (close.current) close.current();
      close.current = openEvents(run, (e) => { lastSeq.current = Math.max(lastSeq.current, e.seq || 0); dispatch(e); }, (c) => { connRef.current = c; setConn(c); }, lastSeq.current);
    }
  }, []);

  const busy = s.status === 'running' || s.status === 'waiting';
  const runTool = s.run ? tools.find((t) => t.id === s.toolId) || tools.find((t) => t.id === sel) : null;
  const signoff = <SignOff key="signoff" state={s} />;
  const findings = <Findings key="findings" ask={ask} state={s} />;
  return (
    <div className="min-h-screen flex flex-col">
      <header data-testid="title-block" aria-label="Title block" className="mx-3 mt-3 border border-ink bg-sheet flex flex-wrap text-xs uppercase tracking-wide">
        <Cell className="grow sm:grow-0 font-semibold text-ink text-sm tracking-widest"><h1>GROUNDWORK</h1></Cell>
        {/* Phone: project, tool and run share the second line; from 640 px up they are cells of one row. */}
        <div className="order-3 sm:order-none basis-full sm:basis-auto sm:grow flex sm:contents border-t border-ink sm:border-t-0 min-w-0">
          <Cell label="PROJECT:" testid="tb-project" className="shrink-0"><span className="font-mono">{s.project || '—'}</span></Cell>
          <Cell label="TOOL:" testid="tb-tool" className="flex-1"><span>{s.run && runTool ? text(runTool.name).toUpperCase() : '—'}</span></Cell>
          <Cell label="RUN" testid="tb-run" className="shrink-0 sm:!border-r"><span className="font-mono" title={s.run || undefined}>{s.run ? String(s.run).slice(0, 8) : '—'}</span>
            <span className="ml-2 text-ink-2" role="status" data-testid="run-status" data-status={s.status}>{s.status === 'idle' ? '' : s.status.toUpperCase()}</span></Cell>
        </div>
        <Cell testid="mode-label" className="order-2 sm:order-none font-semibold"><span data-mode={mode || 'unknown'}>{MODE[mode] || '—'}</span></Cell>
      </header>
      {err && <div role="alert" className="mx-3 mt-2 px-3 py-2 text-sm bg-sheet text-sev-high border border-sev-high rounded">{err}</div>}
      <div className="px-3 pt-3">
        <RequestBox tools={tools} running={busy}
          onConfirm={(t, rid) => { setSel(t.id); start(t, rid); }}
          onChange={() => { const b = document.querySelector('[data-testid=tool-picker] button:not([disabled])'); if (b) { b.scrollIntoView({ block: 'center' }); b.focus(); } }} />
      </div>
      <main className={`flex-1 grid ${s.signoff ? 'max-sm:pb-[72vh]' : ''}`.trim() + '  grid-cols-[minmax(0,1fr)] gap-3 p-3 lg:grid-cols-[240px_minmax(0,1fr)_360px] items-start'}>
        <ToolPicker tools={tools} selected={sel} onSelect={setSel} onRun={start} running={busy} mode={mode} />
        <div className="min-w-0 grid gap-3 p-3 border border-line rounded" style={GRID} data-testid="run-column">
          {s.runLlm && <div><MockBadge reason={s.runLlm.reason} /></div>}
          <Graph ask={ask} state={s} tool={tools.find((t) => t.id === sel)} />
        </div>
        <div className="grid grid-cols-[minmax(0,1fr)] gap-3 min-w-0">
          {s.signoff ? [signoff, findings] : [findings, signoff]}
        </div>
      </main>
      <section className="px-3 pb-3" aria-label="Activity and chat">
        <div role="tablist" aria-label="Activity and chat" className="flex gap-1 border-b border-line mb-3">
          {[['activity', 'Activity'], ['chat', 'Chat']].map(([k, l]) => (
            <button key={k} role="tab" data-testid={`tab-${k}`} aria-selected={tab === k} onClick={() => setTab(k)}
              className={`px-4 py-2 text-sm -mb-px border-b-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-focus ${tab === k ? 'border-ink text-ink font-semibold' : 'border-transparent text-ink-2 hover:text-ink'}`}>{l}</button>
          ))}
        </div>
        <div hidden={tab !== 'activity'}><Feed feed={s.feed} state={s} /></div>
        <div hidden={tab !== 'chat'}><Chat ask={ask} state={s} error={chatErr} /></div>
      </section>
      <footer className="px-4 py-2 text-xs text-ink-2 border-t border-line">
        Synthetic data only. Not deployed. Engine architecture based on Peon by Salto7.
      </footer>
    </div>
  );
}
