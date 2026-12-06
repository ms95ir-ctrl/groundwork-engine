import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { getHealth, getProjects, getTeam, getPrompts, getPlan, makePlan, startJob, answer, signOff } from './api.js';
import { useJob, LIVE } from './useJob.js';
import Projects from './components/Projects.jsx';
import { PmStrip, Prompts, RequestBox } from './components/Request.jsx';
import { TeamPicker, Organigram } from './components/Team.jsx';
import Display from './components/Display.jsx';
import ToolList from './components/ToolList.jsx';

const MODE = { mock: 'Demo mode: synthetic drafts, no model', live: 'Live model' };
const url = () => new URLSearchParams(window.location.search);
const setUrl = (k, v) => {
  const q = url(); if (v) q.set(k, v); else q.delete(k);
  window.history.replaceState(null, '', `${window.location.pathname}${q.toString() ? `?${q}` : ''}`);
};

export default function App() {
  const [projects, setProjects] = useState([]);
  const [team, setTeam] = useState({ project_managers: [], agents: [] });
  const [prompts, setPrompts] = useState([]);
  const [mode, setMode] = useState('');
  const [projectId, setProjectId] = useState(url().get('project') || '');
  const [pmId, setPmId] = useState('');
  const [pmChosen, setPmChosen] = useState(false);
  const [text, setText] = useState('');
  const [box, setBox] = useState([]);
  const [plan, setPlan] = useState(null);
  const [planning, setPlanning] = useState(false);
  const [starting, setStarting] = useState(false);
  const [jobId, setJobId] = useState(url().get('job') || '');
  const [error, setError] = useState('');
  const { job, error: jobError, refresh } = useJob(jobId);

  useEffect(() => {
    Promise.all([getProjects(), getTeam(), getPrompts()])
      .then(([p, t, pr]) => { setProjects(p); setTeam(t); setPrompts(pr); })
      .catch((e) => setError(`Cannot reach the engine: ${e.message}`));
    getHealth().then((h) => setMode(h.llm_mode || '')).catch(() => {});
  }, []);

  const project = projects.find((p) => p.id === projectId) || null;
  // The project's own sector PM, unless the user picked another one.
  useEffect(() => {
    if (!pmChosen && project) { const own = team.project_managers.find((m) => m.sector === project.sector); if (own) setPmId(own.id); }
  }, [project, team, pmChosen]);
  const pm = team.project_managers.find((m) => m.id === pmId) || null;

  // A reopened job (?job=…) brings its project and plan back.
  useEffect(() => {
    if (!job || job.status === 'starting') return;
    if (job.project_id && job.project_id !== projectId) setProjectId(job.project_id);
    if (job.pm?.id && job.pm.id !== pmId) { setPmId(job.pm.id); setPmChosen(true); }
    if (!plan || plan.id !== job.plan_id) getPlan(job.plan_id).then(setPlan).catch(() => {});
    if (!text) setText(job.prompt);
  }, [job]); // eslint-disable-line react-hooks/exhaustive-deps

  const live = !!job && LIVE.has(job.status);
  const busy = !!job && job.status !== 'signed_off' && job.status !== 'sent_back';

  const planSeq = useRef(0);
  const plan_ = useCallback(async (agents = box) => {
    if (!project || !text.trim()) return;
    const mine = ++planSeq.current;  // only the latest request's plan is shown
    setPlanning(true); setError('');
    try { const p = await makePlan(project.id, text.trim(), pm?.id, agents); if (mine === planSeq.current) setPlan(p); } catch (e) { if (mine === planSeq.current) setError(`No plan: ${e.message}`); }
    setPlanning(false);
  }, [project, text, pm, box]);

  // The plan follows the run box, the PM and the project while it is still a plan.
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    if (plan && !job) plan_(box);
  }, [box, pmId, projectId]); // eslint-disable-line react-hooks/exhaustive-deps

  const start = async () => {
    setStarting(true); setError('');
    try { const { job_id } = await startJob(plan.id); setJobId(job_id); setUrl('job', job_id); } catch (e) { setError(`Could not start: ${e.message}`); }
    setStarting(false);
  };
  const onAnswer = async (q, choice) => {
    try { await answer(job.id, q.id, choice); } catch (e) { setError(e.message); await refresh(); throw e; }
    await refresh();
  };
  const onSignOff = async (choice, note) => { await signOff(job.id, choice, note); await refresh(); };
  const onNew = () => { setJobId(''); setUrl('job', ''); setPlan(null); setText(''); setError(''); };
  // A new request after a finished run starts from the team picker again.
  const leaveJob = () => { if (jobId && !busy) { setJobId(''); setUrl('job', ''); } };

  const people = useMemo(() => {
    const m = {};
    team.project_managers.forEach((p) => { m[p.id] = { name: p.name, role: p.title }; });
    team.agents.forEach((a) => { m[a.id] = { name: a.name, role: a.title }; });
    return m;
  }, [team]);
  const who = (id) => people[id] || { name: 'Team', role: '' };
  const agentName = (id) => people[id]?.name || id;
  const toolName = (id) => team.agents.flatMap((a) => a.tools).find((t) => t.id === id)?.name || id;
  const shownPm = (job && job.pm) ? (team.project_managers.find((m) => m.id === job.pm.id) || job.pm) : pm;

  return (
    <div className="min-h-screen flex flex-col">
      <header data-testid="title-block" className="mx-3 mt-3 border border-ink bg-sheet flex flex-wrap items-stretch text-xs uppercase tracking-wide">
        <h1 className="px-3 py-2 border-r border-ink font-semibold text-sm tracking-widest">Groundwork</h1>
        <div className="px-3 py-2 flex-1 min-w-0 truncate normal-case tracking-normal text-sm">
          {project ? <><span className="text-ink-2">Project:</span> {project.name}</> : <span className="text-ink-2">Choose a project to start</span>}
        </div>
        <div className="px-3 py-2 border-l border-ink font-semibold max-sm:basis-full max-sm:border-l-0 max-sm:border-t" data-testid="mode-label" data-mode={mode || 'unknown'}>{MODE[mode] || '—'}</div>
      </header>
      <main className="flex-1 grid gap-3 p-3 grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1fr)_minmax(420px,40%)] items-start">
        <div className="grid gap-4 min-w-0 grid-cols-[minmax(0,1fr)] [&>*]:min-w-0">
          {/* Phone, during a run: the setup folds away so the organigram and the display window come first. */}
          <div className={`grid gap-4 grid-cols-[minmax(0,1fr)] [&>*]:min-w-0 ${busy ? 'max-lg:hidden' : ''}`}>
          <Projects projects={projects} selected={projectId} disabled={busy}
            onSelect={(id) => { if (busy) return; setProjectId(id); setUrl('project', id); }} />
          <PmStrip pms={team.project_managers} selected={shownPm?.id} project={project} disabled={busy}
            onSelect={(id) => { setPmId(id); setPmChosen(true); }} />
          <section className="grid gap-2" aria-label="Request">
            <Prompts prompts={prompts} disabled={busy} onPick={(t) => { leaveJob(); setText(t); setPlan(null); planSeq.current++; }} />
            <RequestBox value={text} onChange={(t) => { leaveJob(); setText(t); setPlan(null); planSeq.current++; }} onPlan={() => { leaveJob(); plan_(); }} pm={shownPm} project={project}
              disabled={busy} busy={planning} />
          </section>
          </div>
          {busy && <p className="lg:hidden text-xs text-ink-2" data-testid="run-summary">{project?.name} · {shownPm?.name} · “{job.prompt}”</p>}
          {!job && <TeamPicker agents={team.agents} box={box} setBox={setBox} missing={plan?.missing_agents || []} />}
          {plan && shownPm && <Organigram pm={shownPm} plan={plan} job={job && job.status !== 'starting' ? job : null} />}
          <ToolList agents={team.agents} />
        </div>
        <Display project={project} pm={shownPm} plan={plan} job={job} jobError={live ? jobError : ''} error={error} who={who}
          agentName={agentName} toolName={toolName} onStart={start} starting={starting}
          onAddMissing={() => setBox([...box, ...(plan?.missing_agents || []).filter((a) => !box.includes(a))])}
          onAnswer={onAnswer} onSignOff={onSignOff} onNew={onNew} />
      </main>
      <footer className="px-4 py-2 text-xs text-ink-2 border-t border-line">
        Synthetic projects and data only. Code calculates every figure, agents draft, a person signs off.
      </footer>
    </div>
  );
}
