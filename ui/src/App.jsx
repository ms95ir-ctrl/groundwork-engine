import React, { useEffect, useReducer, useRef, useState, useCallback } from 'react';
import { getTools, startRun, openEvents } from './api.js';
import { reduce, initial } from './state.js';
import ToolPicker from './components/ToolPicker.jsx';
import Graph from './components/Graph.jsx';
import Feed from './components/Feed.jsx';
import SignOff from './components/SignOff.jsx';
import Findings from './components/Findings.jsx';
import Chat from './components/Chat.jsx';

const STATUS_COLOUR = { idle: 'text-mute', running: 'text-run', waiting: 'text-info', finished: 'text-ok', failed: 'text-bad' };

export default function App() {
  const [tools, setTools] = useState([]);
  const [err, setErr] = useState('');
  const [sel, setSel] = useState(null);
  const [conn, setConn] = useState('');
  const [s, dispatch] = useReducer(reduce, initial);
  const close = useRef(null);

  useEffect(() => { getTools().then(setTools).catch((e) => setErr(`Cannot reach the engine API: ${e.message}`)); }, []);
  const preset = useRef(false);
  useEffect(() => () => close.current && close.current(), []);

  const start = useCallback(async (tool) => {
    if (close.current) close.current();
    dispatch({ type: 'reset' });
    setErr('');
    try {
      const { run_id } = await startRun(tool.id);
      close.current = openEvents(run_id, dispatch, setConn);
    } catch (e) { setErr(`Could not start the run: ${e.message}`); }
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

  return (
    <div className="min-h-screen flex flex-col">
      <header className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 border-b border-line">
        <h1 className="font-mono font-semibold tracking-wide">GROUNDWORK <span className="text-mute">/ war room</span></h1>
        <span className="text-xs text-mute">Code calculates. The agent drafts. A person signs off.</span>
        <span className="ml-auto text-xs font-mono flex items-center gap-2">
          <span className="border border-line rounded px-2 py-0.5 text-run">synthetic data</span>
          <span className={STATUS_COLOUR[s.status]} role="status" data-testid="run-status" data-status={s.status}>run: {s.status}</span>
          {conn && <span className="text-mute">stream: {conn}</span>}
        </span>
      </header>
      {err && <div role="alert" className="px-4 py-2 text-sm bg-bad/10 text-bad border-b border-bad/40">{err}</div>}
      <main className="flex-1 grid gap-3 p-3 lg:grid-cols-[18rem_minmax(0,1fr)_22rem] items-start">
        <ToolPicker tools={tools} selected={sel} onSelect={setSel} onRun={start} running={s.status === 'running' || s.status === 'waiting'} />
        <div className="grid gap-3 min-w-0">
          <Graph state={s} tool={tools.find((t) => t.id === sel)} />
          <Feed feed={s.feed} />
        </div>
        <div className="grid gap-3 min-w-0">
          <SignOff state={s} />
          <Findings state={s} />
          <Chat state={s} />
        </div>
      </main>
      <footer className="px-4 py-2 text-xs text-mute border-t border-line">
        Synthetic data only. The engine is not live. Engine architecture based on Peon by Salto7.
      </footer>
    </div>
  );
}
