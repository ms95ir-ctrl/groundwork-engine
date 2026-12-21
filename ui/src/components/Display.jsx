import React, { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { getRun } from '../api.js';
import { initials, label } from '../format.js';

// "Ines: here is how…" under Ines's name reads "Here is how…".
const unname = (t, name) => { const x = String(t).startsWith(`${name}: `) ? t.slice(name.length + 2) : String(t); return x.charAt(0).toUpperCase() + x.slice(1); };
const SEV = { high: 'text-sev-high', medium: 'text-sev-med', low: 'text-sev-low', info: 'text-info' };

// Narration text from the engine: plain lines; "- " lines are a list.
function Lines({ text }) {
  const out = []; let list = [];
  const flush = () => { if (list.length) { out.push(<ul key={`l${out.length}`} className="list-disc pl-5 grid gap-0.5">{list}</ul>); list = []; } };
  String(text).split('\n').forEach((ln, i) => {
    if (ln.startsWith('- ')) {
      const m = ln.match(/^- (.*) \((high|medium|low)\)$/);
      list.push(<li key={i}>{m ? <>{m[1]} <span className={`text-xs font-semibold uppercase ${SEV[m[2]]}`}>{m[2]}</span></> : ln.slice(2)}</li>);
    } else { flush(); if (ln.trim()) out.push(<p key={i}>{ln}</p>); }
  });
  flush();
  return <div className="grid gap-1">{out}</div>;
}

function Speaker({ name, role, dark = true }) {
  return (
    <div className="flex items-center gap-2 text-xs text-ink-2 mb-1">
      <span aria-hidden="true" className={`w-5 h-5 rounded-full grid place-items-center text-[11px] font-semibold ${dark ? 'bg-ink text-sheet' : 'border border-ink text-ink'}`}>{initials(name)}</span>
      <span><span className="text-ink font-semibold">{name}</span>{role ? `, ${role}` : ''}</span>
    </div>
  );
}

function AllFindings({ runId }) {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState(null);
  const [err, setErr] = useState('');
  const toggle = async () => {
    setOpen(!open);
    if (!list && !open) { try { setList((await getRun(runId)).findings || []); } catch (e) { setErr(e.message); } }
  };
  return (
    <div className="mt-1">
      <button type="button" onClick={toggle} aria-expanded={open} className="text-xs underline text-ink-2 hover:text-ink" data-testid="all-findings">
        {open ? 'Hide the findings' : 'Show every finding'}
      </button>
      {open && (err ? <p className="text-xs text-sev-high">{err}</p> : !list ? <p className="text-xs text-ink-2">Loading…</p> : (
        <ul className="mt-1 grid gap-1 text-xs">
          {list.map((f) => (
            <li key={f.id} className="border-l-2 border-line pl-2">
              <span className={`font-semibold uppercase mr-1 ${SEV[f.severity] || ''}`}>{f.severity}</span>{f.title}
              {f.detail && <span className="block text-ink-2">{f.detail}</span>}
            </li>
          ))}
        </ul>
      ))}
    </div>
  );
}

function Entry({ e, who, runOf }) {
  const sp = who(e.agent);
  if (e.phase === 'answer' && e.text.startsWith('You chose: ')) return <div className="text-sm pl-7" data-phase="answer"><span className="font-semibold">You</span>: {e.text.replace(/^You chose: /, '')}</div>;
  if (e.phase === 'default' || e.phase === 'answer') return <div className="text-xs text-ink-2 pl-7 border-l-2 border-line ml-2.5 py-0.5" data-phase="default">{e.text}</div>;
  const box = { before: 'border-l-2 border-ink pl-3', result: 'panel p-3', end: 'panel p-3 border-ink', signoff: 'panel p-3' }[e.phase] || '';
  return (
    <div data-phase={e.phase} className={`text-sm ${box}`}>
      <Speaker name={sp.name} role={sp.role} />
      <Lines text={unname(e.text, sp.name)} />
      {e.phase === 'result' && runOf(e.n) && <AllFindings runId={runOf(e.n)} />}
    </div>
  );
}

function Countdown({ deadline, seconds }) {
  const end = new Date(deadline).getTime();
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 250); return () => clearInterval(t); }, [deadline]);
  const left = Math.max(0, Math.min(seconds, (end - now) / 1000));
  return (
    <div className="grid gap-1" data-testid="countdown">
      <div className="h-1.5 bg-grid rounded-sm overflow-hidden" aria-hidden="true">
        <div className="h-full bg-act" style={{ width: `${(left / seconds) * 100}%`, transition: 'width 250ms linear' }} />
      </div>
      <div className="text-xs text-ink-2" role="timer" aria-live="off">
        {left > 0 ? <><span className="font-mono text-ink">{Math.ceil(left)}</span>&nbsp;s left, then the team takes the recommended answer</> : 'Time is up: the team takes the recommended answer…'}
      </div>
    </div>
  );
}

// Phone: the page scrolls, not the window, so bring a new question (or the sign-off) into view.
function useIntoView(key) {
  const ref = useRef(null);
  useEffect(() => {
    if (ref.current && window.matchMedia('(max-width: 1023px)').matches) ref.current.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }, [key]);
  return ref;
}

function Question({ q, who, onAnswer }) {
  const [sending, setSending] = useState('');
  const sp = who(q.agent?.id);
  useEffect(() => setSending(''), [q.id]);
  const ref = useIntoView(q.id);
  return (
    <div ref={ref} className="panel p-3 border-act ring-1 ring-act grid gap-2" data-testid="question" data-question={q.id}>
      <Speaker name={sp.name} role={`${sp.role} · asks you`} />
      <p className="text-sm font-semibold text-ink">{q.question}</p>
      {q.context && <p className="text-xs text-ink-2">{q.context}</p>}
      <div className="flex flex-wrap gap-2">
        {q.options.map((o, i) => (
          <button key={o} type="button" disabled={!!sending} data-testid="answer" data-option={o}
            onClick={async () => { setSending(o); try { await onAnswer(q, o); } catch { setSending(''); } }}
            className={`btn ${o === q.default ? 'border-ink font-semibold' : ''}`}>
            {(q.labels && q.labels[i]) || label(o)}{o === q.default ? ' (recommended)' : ''}
          </button>
        ))}
      </div>
      <p className="text-xs text-ink-2">Recommended: {label(q.default)}, because {q.default_why}.</p>
      <Countdown deadline={q.deadline} seconds={q.seconds || 30} />
    </div>
  );
}

function FinalSignOff({ job, onSignOff }) {
  const f = job.final;
  const [note, setNote] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const send = async (choice, i) => {
    if (i === 1 && !note.trim()) { setErr('Say what is wrong, so the team knows what to change.'); return; }
    setBusy(true); setErr('');
    try { await onSignOff(choice, note); } catch (e) { setErr(e.message); setBusy(false); }
  };
  const ref = useIntoView(job.id);
  return (
    <div ref={ref} className="panel p-3 border-act ring-2 ring-act grid gap-2" data-testid="final-signoff">
      <Speaker name={job.pm.name} role={job.pm.title} />
      <p className="text-base font-semibold">{f.question}</p>
      {f.defaults_to_confirm?.length > 0 && (
        <div className="text-xs">
          <p className="text-ink-2 mb-1">Your sign-off also confirms the recommended answers the team took:</p>
          <ul className="grid gap-1">
            {[...f.defaults_to_confirm].sort((a, b) => a.n - b.n).map((d, i) => (
              <li key={i} className="border-l-2 border-line pl-2">Step {d.n}: {d.question} <span className="whitespace-nowrap">Answer: <span className="font-semibold">{label(d.answer)}</span></span>
                {d.why && <span className="text-ink-2">, because {d.why}</span>}</li>
            ))}
          </ul>
        </div>
      )}
      <textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} data-testid="final-note"
        placeholder="A note (needed if you send it back)" className="panel px-2 py-1.5 text-sm resize-none" />
      <div className="flex flex-wrap gap-2">
        {f.options.map((o, i) => (
          <button key={o} type="button" disabled={busy} data-testid="final-option" data-option={o} onClick={() => send(o, i)}
            className={i === 0 ? 'btn bg-done text-sheet border-done font-semibold hover:bg-done hover:opacity-90' : 'btn'}>{o}</button>
        ))}
      </div>
      {err && <p className="text-xs text-sev-high" role="alert">{err}</p>}
    </div>
  );
}

function PlanView({ plan, pm, onStart, starting, onAddMissing, agentName, toolName }) {
  const missing = plan.missing_agents || [];
  return (
    <div className="grid gap-3" data-testid="plan-view">
      <div className="text-sm panel p-3 border-ink">
        <Speaker name={pm.name} role={pm.title} />
        <Lines text={unname(plan.intro, pm.name)} />
        {plan.pm_sector_fits === false && <p className="text-xs text-ink-2 mt-1">This project is outside {pm.name}'s sector; the plan is the same, the project's own people still sign off.</p>}
      </div>
      <ol className="grid gap-2">
        {plan.steps.map((s) => (
          <li key={s.n} className="text-sm border-l-2 border-ink pl-3">
            <div><span className="font-mono text-ink-2 mr-1">{s.n}</span><span className="font-semibold">{s.agent.name}</span> runs the {s.tool_name.toLowerCase()}</div>
            <div className="text-xs text-ink-2">Why: {s.why}</div>
            {s.receives.map((r) => <div key={r.from} className="text-xs text-ink-2">Takes from step {r.from}: {r.what}</div>)}
            {s.measures.map((m) => <div key={m.id} className="text-xs text-ink-2">Measures {m.id}: {m.text}</div>)}
            <div className="text-xs text-ink-2">Signs off: {s.signoff.role}{s.signoff.person ? ` (${s.signoff.person})` : ''}</div>
          </li>
        ))}
      </ol>
      {plan.left_out?.length > 0 && <p className="text-xs text-ink-2">Left out to keep the job to six tools: {plan.left_out.map((x) => toolName(x.tool_id)).join(', ')}.</p>}
      {missing.length > 0 ? (
        <div className="panel p-3 border-act grid gap-2" data-testid="missing">
          <p className="text-sm"><span className="font-semibold">{pm.name}:</span> I need {missing.map(agentName).join(' and ')} for this. Drag {missing.length > 1 ? 'them' : agentName(missing[0])} into the run box.</p>
          <button type="button" className="btn justify-self-start" onClick={onAddMissing} data-testid="add-missing">Put {missing.map(agentName).join(' and ')} in the run box</button>
        </div>
      ) : (
        <button type="button" disabled={starting} onClick={onStart} data-testid="start"
          className="btn bg-ink text-sheet border-ink font-semibold justify-self-start hover:bg-ink hover:opacity-90">{starting ? 'Starting…' : 'Start the run'}</button>
      )}
    </div>
  );
}

function Welcome({ project, pm }) {
  return (
    <div className="text-sm grid gap-2 text-ink-2" data-testid="welcome">
      <p className="text-ink">How it works</p>
      <ol className="list-decimal pl-5 grid gap-1">
        <li>Choose a project{project ? <> (now: <span className="text-ink">{project.name}</span>)</> : ''}. Hover over it to see its facts, its objectives and what its data contains.</li>
        <li>Pick an example request or write your own. {pm ? `${pm.name}` : 'The project manager'} turns it into a plan: which agents, which tools, in what order.</li>
        <li>Drag the agents you want into the run box. The project manager tells you who is missing.</li>
        <li>Start the run. This window explains each step as it happens. A few questions come to you; each waits 30 seconds, then the team takes the recommended answer and carries on.</li>
        <li>At the end you say whether you are happy with the result, and sign it off.</li>
      </ol>
      <p className="text-xs">Code calculates every figure; agents draft; a person signs off. All project data is synthetic.</p>
    </div>
  );
}

export default function Display({ project, pm, plan, job, jobError, error, who, agentName, toolName, onStart, starting, onAddMissing, onAnswer, onSignOff, onNew }) {
  const scroller = useRef(null);
  const n = job ? job.narration.length + (job.open_question ? 1 : 0) + (job.status === 'signoff' ? 1 : 0) : 0;
  useLayoutEffect(() => { const el = scroller.current; if (el) el.scrollTop = el.scrollHeight; }, [n, plan?.id]);
  const runOf = (k) => job?.steps.find((s) => s.n === k)?.run_id;
  const finished = job && (job.status === 'signed_off' || job.status === 'sent_back');
  return (
    <section aria-labelledby="display-h" data-testid="display" className="panel flex flex-col min-h-0 lg:h-[calc(100vh-88px)] lg:sticky lg:top-3">
      <div className="panel-h">
        <h2 id="display-h">Display window</h2>
        <span data-testid="job-status" data-status={job?.status || (plan ? 'planned' : 'idle')}>
          {job ? ({ starting: 'starting', running: 'running', asking: 'waiting for your answer', signoff: 'waiting for your sign-off', signed_off: 'signed off', sent_back: 'sent back' }[job.status] || job.status) : plan ? 'plan ready' : ''}
        </span>
      </div>
      <div ref={scroller} className="flex-1 overflow-y-auto p-3 grid gap-3 content-start" aria-live="polite">
        {error && <p role="alert" className="text-sm text-sev-high">{error}</p>}
        {!plan && !job && <Welcome project={project} pm={pm} />}
        {plan && !job && <PlanView plan={plan} pm={pm} onStart={onStart} starting={starting} onAddMissing={onAddMissing} agentName={agentName} toolName={toolName} />}
        {job && <div className="text-xs text-ink-2 border-b border-line pb-2">Request: <span className="text-ink">{job.prompt}</span> · {job.project_name}</div>}
        {job?.status === 'starting' && <p className="text-sm text-ink-2">The team is getting ready…</p>}
        {job?.narration?.map((e, i) => <Entry key={i} e={e} who={who} runOf={runOf} />)}
        {job?.open_question && <Question q={job.open_question} who={who} onAnswer={onAnswer} />}
        {job?.status === 'signoff' && <FinalSignOff job={job} onSignOff={onSignOff} />}
        {finished && (
          <div className={`panel p-3 grid gap-2 ${job.status === 'signed_off' ? 'border-done' : 'border-sev-high'}`} data-testid="finished">
            <p className={`text-sm font-semibold uppercase tracking-wide ${job.status === 'signed_off' ? 'text-done' : 'text-sev-high'}`}>{job.status === 'signed_off' ? 'Signed off' : 'Sent back'}</p>
            {job.final?.note && <p className="text-sm">Your note: {job.final.note}</p>}
            <button type="button" className="btn justify-self-start" onClick={onNew} data-testid="new-request">New request</button>
          </div>
        )}
        {jobError && <p className="text-xs text-sev-high">Lost touch with the engine: {jobError}. Retrying…</p>}
      </div>
    </section>
  );
}
