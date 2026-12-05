import { role, nodeLabel } from './copy.js';
const SEV = { high: 'High', medium: 'Medium', med: 'Medium', low: 'Low', info: 'Info' };
const normFinding = (f) => ({ status: 'Open', detail: '', ...f, severity: SEV[String(f.severity).toLowerCase()] || 'Info' });
export const initial = { run: null, tool: null, status: 'idle', steps: [], stepStatus: {}, nodes: {}, feed: [], findings: [], signoff: null, signoffDone: null, chat: [], handovers: [], stepFlags: {}, stepLlm: {}, runLlm: null };

const cat = (e) => ({ 'agent.handover': 'Agent', 'agent.message': 'Agent', 'chat.message': 'Agent', 'code.result': 'Code', 'signoff.requested': 'Sign-off',
  'signoff.resolved': 'Sign-off', 'run.waiting': 'Sign-off', 'step.failed': 'Errors', 'run.failed': 'Errors' }[e.type]
  || (e.type === 'step.started' && e.kind === 'code' ? 'Code' : e.type === 'step.started' && e.kind === 'agent' ? 'Agent' : e.type === 'step.started' && e.kind === 'human' ? 'Sign-off' : 'System'));

const line = (e) => ({
  'agent.handover': `${e.from} → ${e.to}: ${e.text}`,
  'run.started': `Run started: ${e.tool_id}`, 'run.waiting': 'Run is waiting for a person', 'run.finished': e.summary || 'Run finished',
  'run.failed': `Run stopped: ${e.error}`, 'step.started': `Step started: ${e.title}`, 'step.finished': `Step finished: ${e.step_id}`,
  'step.failed': `Step failed: ${e.error}`, 'agent.message': e.text, 'code.result': e.text, 'chat.message': e.text,
  'finding.created': e.finding && `Finding (${e.finding.severity}): ${e.finding.title}`,
  'finding.updated': `Finding ${e.finding_id} is now ${e.status}`,
  'signoff.requested': e.question && `${role(e.by)} is asked: ${e.question}`, 'signoff.resolved': `${role(e.by)}: ${e.choice}${e.note ? ' (' + e.note + ')' : ''}`,
  'llm.mode': e.mode === 'mock' && e.reason ? `Synthetic text, not a model (${({'cap reached':'model call cap reached','phase cap reached':'phase call cap reached','no key':'no model key set'}[e.reason] || e.reason)})` : null,
  'run.rerun': `Re-run from step ${e.from_step}: ${(e.kept || []).length} kept, ${(e.recomputed || []).length} recomputed`,
  'node.status': `${e.node}: ${e.status}` }[e.type]);

export function llmReason(s, stepId) {
  if (!s) return null;
  if (stepId && s.stepLlm && s.stepLlm[stepId]) return s.stepLlm[stepId];
  return null;
}

const isAgentStep = (s, id) => !id ? false : ((s.steps || []).find((x) => x.id === id) || {}).kind === 'agent';

function stampLlm(next, e) {
  // Flat fields on agent.message / step.finished (and hydrate.steps).
  if (e.llm_mode === 'mock' && e.llm_mode_reason && e.step_id) {
    next.stepLlm = { ...next.stepLlm, [e.step_id]: e.llm_mode_reason };
  }
  // step_id null: every agent step after this event inherits the run-level reason.
  if (next.runLlm && e.step_id && (e.seq == null || e.seq >= next.runLlm.seq) && isAgentStep(next, e.step_id) && !next.stepLlm[e.step_id]) {
    next.stepLlm = { ...next.stepLlm, [e.step_id]: next.runLlm.reason };
  }
}

export function reduce(s, e) {
  if (e.type === 'reset') return initial;
  if (e.type === 'agent.handover') e = { ...e, from: nodeLabel(e.from, s.steps), to: nodeLabel(e.to, s.steps) };
  const next = { ...s };
  const L = line(e);
  if (L && e.type !== 'node.status') next.feed = [...s.feed, { seq: e.seq, ts: e.ts, type: e.type, cat: cat(e), actor: e.actor || (cat(e) === 'Code' ? 'Code' : ''), text: L, step_id: e.step_id, handover: e.type === 'agent.handover' }];
  // C1: any step event may carry verified:false and unsupported_figures:[]
  // (agent.message and step.finished both carry them; the latest event for a step wins; `retried` is optional)
  if (e.step_id && typeof e.verified === 'boolean') {
    next.stepFlags = { ...s.stepFlags, [e.step_id]: { verified: e.verified, unsupported: e.unsupported_figures || [], retried: !!e.retried } };
  }
  stampLlm(next, e);
  switch (e.type) {
    case 'run.rerun': {
      // Same run continues: reset recomputed steps to pending, drop withdrawn sign-offs, back to running.
      const st = { ...s.stepStatus }; const fl = { ...s.stepFlags }; const llm = { ...s.stepLlm };
      (e.recomputed || []).forEach((id) => { delete st[id]; delete fl[id]; delete llm[id]; });
      next.stepStatus = st; next.stepFlags = fl; next.stepLlm = llm;
      const gone = new Set(e.withdrawn_signoffs || []);
      if (s.signoff && (gone.has(s.signoff.signoff_id) || gone.has(s.signoff.step_id) || (e.recomputed || []).includes(s.signoff.step_id))) next.signoff = null;
      next.signoffDone = null; next.status = 'running'; break;
    }
    case 'hydrate.steps': {
      // GET /api/runs/:id steps carry verified/unsupported_figures/retried flat (agent steps only); events win over this.
      const fl = { ...s.stepFlags }; const llm = { ...s.stepLlm };
      (e.steps || []).forEach((st) => {
        if (typeof st.verified === 'boolean' && !fl[st.step_id]) fl[st.step_id] = { verified: st.verified, unsupported: st.unsupported_figures || [], retried: !!st.retried };
        if (st.llm_mode === 'mock' && st.llm_mode_reason && !llm[st.step_id]) llm[st.step_id] = st.llm_mode_reason;
      });
      next.stepFlags = fl; next.stepLlm = llm; break;
    }
    case 'llm.mode':
      if (e.mode === 'mock' && e.reason) {
        if (e.step_id) next.stepLlm = { ...next.stepLlm, [e.step_id]: e.reason };
        else next.runLlm = { reason: e.reason, seq: e.seq };
      }
      break;
    case 'agent.handover': next.handovers = [...s.handovers, { seq: e.seq, from: e.from, to: e.to, text: e.text }]; break;
    case 'run.started': next.run = e.run_id; next.toolId = e.tool_id; next.project = e.project_name || e.project || null; next.status = 'running'; next.steps = e.steps; next.signoffBy = e.signoff_by;
      next.nodes = { coordinator: 'running', [`department:${e.department}`]: 'idle' }; next.department = e.department; break;
    case 'node.status':
      if (e.node.startsWith('step:')) next.stepStatus = { ...s.stepStatus, [e.node.slice(5)]: e.status };
      else next.nodes = { ...s.nodes, [e.node]: e.status };
      break;
    case 'step.started': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'running' }; if (s.status === 'finished' || s.status === 'failed') next.status = 'running'; break;
    case 'step.finished': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'done' }; break;
    case 'step.failed': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'failed' }; break;
    case 'run.waiting': next.status = 'waiting'; break;
    case 'run.finished': next.status = 'finished'; next.summary = e.summary; break;
    case 'run.failed': next.status = 'failed'; break;
    case 'finding.created': next.findings = [...s.findings, normFinding({ ...e.finding, step_id: e.finding.step_id ?? e.step_id })]; break;
    case 'finding.updated': next.findings = s.findings.map((f) => (f.id === e.finding_id ? { ...f, status: e.status } : f)); break;
    case 'signoff.requested': next.signoff = e; next.signoffDone = null; break;
    case 'signoff.resolved': next.signoff = null; next.signoffDone = e; next.status = 'running'; break;
    case 'chat.message': next.chat = [...s.chat, { seq: e.seq, actor: e.actor, text: e.text, refs: e.refs || e.cites || [], verified: e.verified, unsupported: e.unsupported_figures || [], retried: !!e.retried, fallback: !!e.fallback, llm_mode: e.llm_mode, llm_mode_reason: e.llm_mode_reason }]; break;
    default: break;
  }
  return next;
}
