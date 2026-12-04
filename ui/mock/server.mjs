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
const runs = new Map();
let n = 0;

const send = (res, code, body) => {
  res.writeHead(code, { 'content-type': 'application/json', 'access-control-allow-origin': '*',
    'access-control-allow-headers': 'content-type', 'access-control-allow-methods': 'GET,POST,PATCH,OPTIONS' });
  res.end(JSON.stringify(body));
};
const body = (req) => new Promise((ok) => { let b = ''; req.on('data', (c) => (b += c)); req.on('end', () => { try { ok(JSON.parse(b || '{}')); } catch { ok({}); } }); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function emit(run, type, data = {}) {
  const ev = { type, run_id: run.id, seq: run.events.length + 1, ts: new Date().toISOString(), ...data };
  run.events.push(ev);
  const frame = `id: ${ev.seq}\nevent: ${type}\ndata: ${JSON.stringify(ev)}\n\n`;
  for (const c of run.clients) c.write(frame);
  return ev;
}

async function drive(run) {
  const { tool } = run;
  emit(run, 'run.started', { tool_id: tool.id, department: tool.department, signoff_by: tool.signoff_by,
    steps: run.steps.map(({ id, kind, title }) => ({ id, kind, title })) });
  emit(run, 'agent.message', { actor: 'Coordinator', text: `Request received. Handing to ${tool.department_name} for ${tool.name}.` });
  emit(run, 'node.status', { node: 'coordinator', status: 'done' });
  emit(run, 'node.status', { node: `department:${tool.department}`, status: 'running' });
  for (const s of run.steps) {
    emit(run, 'step.started', { step_id: s.id, kind: s.kind, title: s.title });
    emit(run, 'node.status', { node: `step:${s.id}`, status: 'running' });
    await sleep(STEP_MS);
    if (run.failAt === s.id) { emit(run, 'step.failed', { step_id: s.id, error: 'Synthetic failure injected' }); emit(run, 'run.failed', { error: 'Synthetic failure injected' }); return; }
    if (s.say) emit(run, 'agent.message', { step_id: s.id, actor: tool.department_name, text: s.say });
    if (s.kind === 'code') emit(run, 'code.result', { step_id: s.id, text: s.detail, data: { rows: 12, source: 'calc.py (synthetic)' } });
    if (s.finding) {
      const [severity, title, detail] = s.finding;
      const fid = `f${run.findings.length + 1}`;
      run.findings.push({ id: fid, severity, title, detail, status: 'Open' });
      emit(run, 'finding.created', { step_id: s.id, finding: { id: fid, severity, title, detail, status: 'Open' } });
    }
    if (s.kind === 'human') {
      const so = { signoff_id: 'so1', step_id: s.id, ...s.signoff };
      run.pending = so;
      emit(run, 'signoff.requested', so);
      emit(run, 'run.waiting', { step_id: s.id });
      const choice = await new Promise((r) => (run.resolve = r));
      run.pending = null;
      emit(run, 'signoff.resolved', { signoff_id: so.signoff_id, by: so.by, choice: choice.choice, note: choice.note || '' });
      if (choice.choice === 'Send back') { emit(run, 'step.failed', { step_id: s.id, error: `Sent back by ${so.by}` }); emit(run, 'run.failed', { error: `Sent back by ${so.by}` }); return; }
    }
    emit(run, 'step.finished', { step_id: s.id });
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
  if (p === '/api/runs' && req.method === 'POST') {
    const b = await body(req);
    const tool = TOOLS.find((t) => t.id === b.tool_id);
    if (!tool) return send(res, 404, { error: 'unknown tool' });
    const id = `run-${++n}`;
    const run = { id, tool, steps: buildSteps(tool), events: [], clients: new Set(), findings: [], failAt: b.input?.fail_at };
    runs.set(id, run);
    drive(run);
    return send(res, 201, { run_id: id });
  }
  let m = p.match(/^\/api\/runs\/([^/]+)\/(events|signoff|chat)$/);
  const run = m && runs.get(m[1]);
  if (m && !run) return send(res, 404, { error: 'unknown run' });
  if (m && m[2] === 'events') {
    res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache', connection: 'keep-alive', 'access-control-allow-origin': '*' });
    const last = Number(req.headers['last-event-id'] || 0);
    for (const ev of run.events.slice(last)) res.write(`id: ${ev.seq}\nevent: ${ev.type}\ndata: ${JSON.stringify(ev)}\n\n`);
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
    emit(run, 'chat.message', { actor: 'You', text: String(b.text || '') });
    await sleep(500);
    emit(run, 'chat.message', { actor: 'Coordinator', text: 'Noted (synthetic reply). Figures only ever come from code; I can only point you at the step that produced them.' });
    return send(res, 200, { ok: true });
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
