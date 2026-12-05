// Fake engine API for Studio. Zero dependencies. Synthetic data only.
// Contract (v0, written by Studio from brief 8.1; see ui/README.md):
//   GET  /api/tools
//   POST /api/runs                 {tool_id, input?}   -> {run_id}
//   GET  /api/runs/:id/events      text/event-stream, replays history then follows
//   POST /api/runs/:id/signoff     {signoff_id, choice, note?}
//   POST /api/runs/:id/chat        {text}
//   PATCH /api/runs/:id/findings/:fid {status}
import http from 'node:http';
import { TOOLS, buildSteps } from './catalog.mjs';

const PORT = Number(process.env.MOCK_PORT || 8787);
const STEP_MS = Number(process.env.MOCK_STEP_MS || 1100);
const TERMINAL = new Set(['run.finished', 'run.failed']); // like the real API: the stream closes after these
const runs = new Map();
const routes = new Map();
let n = 0;

const send = (res, code, body) => {
  res.writeHead(code, { 'content-type': 'application/json', 'access-control-allow-origin': '*',
    'access-control-allow-headers': 'content-type', 'access-control-allow-methods': 'GET,POST,PATCH,OPTIONS' });
  res.end(JSON.stringify(body));
};
const body = (req) => new Promise((ok) => { let b = ''; req.on('data', (c) => (b += c)); req.on('end', () => { try { ok(JSON.parse(b || '{}')); } catch { ok({}); } }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const FALLBACK_REASON = { 'no key': 'no key', 'cap reached': 'cap reached', 'phase cap reached': 'phase cap reached' };
const fallbackReason = (v) => FALLBACK_REASON[String(v || process.env.MOCK_FALLBACK || '').replace(/-/g, ' ').trim().toLowerCase()] || null;
const llmFields = (run, s) => (run.llmFallback && s && s.kind === 'agent') ? { llm_mode: 'mock', llm_mode_reason: run.llmFallback } : {};

function emit(run, type, data = {}) {
  const ev = { type, run_id: run.id, seq: run.events.length + 1, ts: new Date().toISOString(), ...data };
  run.events.push(ev);
  const frame = `id: ${ev.seq}\nevent: ${type}\ndata: ${JSON.stringify(ev)}\n\n`;
  for (const c of run.clients) { c.write(frame); if (TERMINAL.has(type)) c.end(); }
  if (TERMINAL.has(type)) run.clients.clear();
  return ev;
}

// C1 verdict, agent steps only. valuation: fails after the retry; quote-levelling: passes on retry; others: clean.
function verdict(run, s) {
  if (s.kind !== 'agent') return {};
  if (run.unverified) return { verified: false, unsupported_figures: ['4,700'], retried: true };
  if (run.tool.id === 'buyer.quote-levelling') return { verified: true, unsupported_figures: [], retried: true };
  return { verified: true, unsupported_figures: [], retried: false };
}

async function drive(run) {
  const { tool } = run;
  emit(run, 'run.started', { tool_id: tool.id, department: tool.department, signoff_by: tool.signoff_by,
    steps: run.steps.map(({ id, kind, title }) => ({ id, kind, title })) });
  emit(run, 'agent.message', { actor: 'Coordinator', text: `Request received. Handing to ${tool.department_name} for ${tool.name}.` });
  emit(run, 'node.status', { node: 'coordinator', status: 'done' });
  emit(run, 'agent.handover', { from: 'Coordinator', to: tool.department_name, text: `Handing this to ${tool.department_name}: it owns ${tool.name} and its sign-off by ${tool.signoff_by}. (synthetic)` });
  emit(run, 'node.status', { node: `department:${tool.department}`, status: 'running' });
  const firstAgent = run.steps.find((x) => x.kind === 'agent');
  if (firstAgent) emit(run, 'agent.handover', { from: tool.department_name, to: firstAgent.title, text: `Start with "${firstAgent.title}". Use only figures from the code steps. (synthetic)` });
  // Live-to-mock fallback only (Platform: llm.mode is never sent when the run was mock from the start). step_id null = every later agent step.
  if (run.llmFallback) emit(run, 'llm.mode', { mode: 'mock', reason: run.llmFallback, step_id: null });
  return execSteps(run, run.steps);
}

// Runs steps in order; stops at a human step until /signoff answers; exactly one run.finished at the end.
async function execSteps(run, steps) {
  const { tool } = run;
  for (const s of steps) {
    emit(run, 'step.started', { step_id: s.id, kind: s.kind, title: s.title });
    emit(run, 'node.status', { node: `step:${s.id}`, status: 'running' });
    await sleep(STEP_MS);
    if (run.failAt === s.id) { emit(run, 'step.failed', { step_id: s.id, error: 'Synthetic failure injected' }); emit(run, 'run.failed', { error: 'Synthetic failure injected' }); return; }
    if (s.say) {
      const v = verdict(run, s);
      const bad = v.verified === false;
      emit(run, 'agent.message', { step_id: s.id, actor: tool.department_name, text: s.say, ...v, ...llmFields(run, s) });
      if (v.verified && v.retried) {
        const fid = `f${run.findings.length + 1}`;
        const f = { id: fid, step_id: s.id, code: 'figure_check', severity: 'info', title: 'Agent draft passed the figure check on retry', detail: 'Synthetic: the first draft quoted a figure that is not in the run data; the retry used only run data.', status: 'Open' };
        run.findings.push(f); emit(run, 'finding.created', { step_id: s.id, finding: f });
      }
      if (bad) {
        const fid = `f${run.findings.length + 1}`;
        const f = { id: fid, step_id: s.id, code: 'figure_check', severity: 'high', title: 'Draft contains a figure that is not in the run data', detail: 'Synthetic: the draft says 4,700, which no code step produced.', status: 'Open' };
        run.findings.push(f);
        emit(run, 'finding.created', { step_id: s.id, finding: f });
      }
    }
    if (s.kind === 'code') emit(run, 'code.result', { step_id: s.id, text: s.detail, data: { rows: 12, source: 'calc.py (synthetic)' } });
    if (s.finding) {
      const [severity, title, detail] = s.finding;
      const fid = `f${run.findings.length + 1}`;
      run.findings.push({ id: fid, severity, title, detail, status: 'Open' });
      emit(run, 'finding.created', { step_id: s.id, finding: { id: fid, severity: severity.toLowerCase(), title, detail, status: 'Open' } });
    }
    if (s.kind === 'human') {
      const so = { signoff_id: `so-${s.id}`, step_id: s.id, ...s.signoff };
      run.pending = so;
      emit(run, 'signoff.requested', so);
      run.state = 'waiting';
      emit(run, 'run.waiting', { step_id: s.id });
      const choice = await new Promise((r) => (run.resolve = r));
      run.pending = null; run.state = 'running';
      emit(run, 'signoff.resolved', { signoff_id: so.signoff_id, by: so.by, choice: choice.choice, note: choice.note || '' });
      if (choice.choice === 'Send back') { emit(run, 'step.failed', { step_id: s.id, error: `Sent back by ${so.by}` }); emit(run, 'run.failed', { error: `Sent back by ${so.by}` }); return; }
    }
    emit(run, 'step.finished', s.kind === 'agent' ? { step_id: s.id, ...verdict(run, s), ...llmFields(run, s) } : { step_id: s.id });
    emit(run, 'node.status', { node: `step:${s.id}`, status: 'done' });
  }
  emit(run, 'node.status', { node: `department:${tool.department}`, status: 'done' });
  emit(run, 'run.finished', { summary: 'Synthetic run complete.' });
}

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  const p = url.pathname;
  if (req.method === 'OPTIONS') return send(res, 204, {});
  if (p === '/api/tools') return send(res, 200, { tools: TOOLS.map((t) => ({ ...t, steps: buildSteps(t).map(({ id, kind, title }) => ({ id, kind, title })) })) });
  if (p === '/api/route' && req.method === 'POST') {
    const b = await body(req);
    const text = String(b.text || '').toLowerCase();
    const rules = [['valuation', 'qs-office.monthly-valuation-check'], ['payment', 'qs-office.monthly-valuation-check'], ['quote', 'buyer.quote-levelling'],
      ['programme', 'planner.programme-quality-check'], ['minutes', 'meeting-room.minutes-action-tracker'], ['action', 'meeting-room.minutes-action-tracker'],
      ['notice', 'contracts.notice-deadline-tracking'], ['deadline', 'contracts.notice-deadline-tracking'], ['site report', 'site-gate.daily-site-report'], ['daily', 'site-gate.daily-site-report']];
    const hit = rules.find(([k]) => text.includes(k));
    const route_id = `route-${++n}`;
    if (!hit) { routes.set(route_id, { tool_id: null }); return send(res, 200, { route_id, tool_id: null, department: null, reason: 'I could not match this request to one of the 18 tools with enough confidence. Please pick a tool.' }); }
    const tool = TOOLS.find((t) => t.id === hit[1]);
    routes.set(route_id, { tool_id: tool.id });
    return send(res, 200, { route_id, tool_id: tool.id, department: tool.department, reason: `Your request mentions "${hit[0]}", which is what ${tool.name} in ${tool.department_name} handles. (synthetic)` });
  }
  if (p === '/api/runs' && req.method === 'POST') {
    const b = await body(req);
    let toolId = b.tool_id;
    if (b.route_id) {
      const r = routes.get(b.route_id);
      if (!r) return send(res, 404, { detail: 'unknown route' });
      if (!r.tool_id) return send(res, 409, { detail: 'route has no matching tool; pick a tool by hand' });
      if (toolId && toolId !== r.tool_id) return send(res, 409, { detail: `route picked ${r.tool_id}, not ${toolId}` });
      if (r.used) return send(res, 409, { detail: 'route already used for a run' });
      r.used = true; toolId = r.tool_id;
    }
    const tool = TOOLS.find((t) => t.id === toolId);
    if (!tool) return send(res, 404, { detail: 'unknown tool' });
    const id = `run-${++n}`;
    const run = { id, tool, steps: buildSteps(tool), events: [], clients: new Set(), findings: [], failAt: b.input?.fail_at, unverified: b.input?.unverified ?? tool.id === 'qs-office.monthly-valuation-check', route_id: b.route_id, llmFallback: fallbackReason(b.llm_fallback) };
    runs.set(id, run);
    run.state = 'running'; drive(run).then(() => { run.state = run.events.some((e) => e.type === 'run.failed') ? 'failed' : 'finished'; });
    return send(res, 201, { run_id: id });
  }
  const one = p.match(/^\/api\/runs\/([^/]+)$/);
  if (one && req.method === 'GET') {
    const r = runs.get(one[1]);
    if (!r) return send(res, 404, { detail: 'unknown run' });
    return send(res, 200, { id: r.id, tool_id: r.tool.id, status: r.state, steps: r.steps.map((st) => ({ step_id: st.id, kind: st.kind, title: st.title, ...verdict(r, st), ...llmFields(r, st) })) });
  }
  let m = p.match(/^\/api\/runs\/([^/]+)\/(events|signoff|chat)$/);
  const run = m && runs.get(m[1]);
  if (m && !run) return send(res, 404, { error: 'unknown run' });
  if (m && m[2] === 'events') {
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive', 'access-control-allow-origin': '*' });
    const last = Number(req.headers['last-event-id'] || url.searchParams.get('after') || 0);
    for (const ev of run.events.slice(last)) {
      res.write(`id: ${ev.seq}\nevent: ${ev.type}\ndata: ${JSON.stringify(ev)}\n\n`);
      if (TERMINAL.has(ev.type)) return res.end();
    }
    run.clients.add(res); req.on('close', () => run.clients.delete(res));
    return;
  }
  if (m && m[2] === 'signoff' && req.method === 'POST') {
    const b = await body(req);
    if (!run.pending || !run.resolve) return send(res, 409, { error: 'no sign-off pending' });
    if (!run.pending.options.includes(b.choice)) return send(res, 400, { error: 'invalid choice' });
    run.resolve(b); run.resolve = null;
    return send(res, 200, { ok: true });
  }
  if (m && m[2] === 'chat' && req.method === 'POST') {
    const b = await body(req);
    const text = String(b.text || '');
    const rr = b.action === 'rerun' ? b.step_id : (text.match(/re-?run from step (\S+)/i) || [])[1];
    const ex = b.action === 'explain' ? b.finding_id : (text.match(/explain finding (\S+)/i) || [])[1];
    // Errors as in docs/api/chat.md: 404 unknown step/finding, 400 bad action, 409 re-run while running.
    if (b.action && !['rerun', 'explain'].includes(b.action)) return send(res, 400, { detail: `bad action '${b.action}': use 'rerun' or 'explain'` });
    if (rr && !run.steps.some((x) => x.id === rr)) return send(res, 404, { detail: `unknown step '${rr}'; steps are: ${run.steps.map((x) => x.id).join(', ')}` });
    if (rr && run.state === 'running') return send(res, 409, { detail: 're-run while the run is running' });
    if (ex && !run.findings.some((x) => x.id === ex)) return send(res, 404, { detail: `unknown finding '${ex}'; this run has ${run.findings.map((x) => x.id).join(', ')}` });
    emit(run, 'chat.message', { actor: 'You', text });
    send(res, 200, { ok: true });
    await sleep(400);
    if (rr) {
      const from = run.steps.findIndex((x) => x.id === rr);
      const redo = run.steps.slice(from);
      run.state = 'running';
      for (const f of run.findings.filter((f) => redo.some((x) => x.id === f.step_id) && f.status !== 'Superseded')) {
        f.status = 'Superseded'; emit(run, 'finding.updated', { finding_id: f.id, status: 'Superseded' });
      }
      emit(run, 'run.rerun', { from_step: rr, from_index: from, kept: run.steps.slice(0, from).map((x) => x.id), recomputed: redo.map((x) => x.id),
        superseded_findings: [], withdrawn_signoffs: [], previous_status: 'finished' });
      emit(run, 'agent.message', { actor: 'Coordinator', text: `Re-running from step ${rr}; earlier steps are kept.` });
      // As the real engine: same run continues, stops at the next sign-off (status waiting, no run.finished); one run.finished after sign-off.
      emit(run, 'chat.message', { actor: 'Coordinator', text: `Re-ran from step ${rr}; ${from} earlier step(s) kept.`, refs: [{ type: 'step', id: rr, label: run.steps[from].title }], intent: 'rerun_from', verified: true, unsupported_figures: [], retried: false, fallback: false });
      execSteps(run, redo).then(() => { run.state = run.events.some((x) => x.type === 'run.failed') ? 'failed' : run.state === 'waiting' ? 'waiting' : 'finished'; });
    } else if (ex) {
      const f = run.findings.find((x) => x.id === ex);
      emit(run, 'chat.message', { actor: 'Coordinator', text: `Finding ${f.id} (${String(f.severity).toLowerCase()}, ${f.status}): ${f.title}. ${f.detail} Source: step ${f.step_id || 's2'} (synthetic).`,
        refs: [{ type: 'finding', id: f.id, label: f.title }, { type: 'step', id: f.step_id || 's2', label: `step ${f.step_id || 's2'}` }], intent: 'explain_finding', verified: !/4,700/.test(text), unsupported_figures: [], retried: false, fallback: false });
    } else {
      const bad = /4,?700/.test(text);
      emit(run, 'chat.message', bad
        ? { actor: 'Coordinator', text: "I can't confirm that figure from this run's data, so I won't quote it. Ask about a named step, a finding, or the run status.", refs: [], intent: 'question', verified: false, unsupported_figures: ['4,700'], retried: true, fallback: true }
        : { actor: 'Coordinator', text: 'From this run: 12 rows were computed by code in step s2 (synthetic).', refs: [{ type: 'step', id: 's2', label: 'Calculate figures' }], intent: 'question', verified: true, unsupported_figures: [], retried: false, fallback: false });
    }
    return;
  }
  m = p.match(/^\/api\/runs\/([^/]+)\/findings\/([^/]+)$/);
  if (m && req.method === 'PATCH') {
    const r = runs.get(m[1]); const f = r?.findings.find((x) => x.id === m[2]);
    if (!f) return send(res, 404, { error: 'unknown finding' });
    const b = await body(req);
    if (!['Open', 'Confirmed', 'Dismissed'].includes(b.status)) return send(res, 400, { error: 'invalid status' });
    f.status = b.status; emit(r, 'finding.updated', { finding_id: f.id, status: f.status });
    return send(res, 200, f);
  }
  send(res, 404, { error: 'not found' });
}).listen(PORT, () => console.log(`mock engine API (synthetic) on http://localhost:${PORT}`));
