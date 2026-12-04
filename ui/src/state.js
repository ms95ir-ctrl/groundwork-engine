const SEV = { high: 'High', medium: 'Medium', med: 'Medium', low: 'Low', info: 'Info' };
const normFinding = (f) => ({ status: 'Open', detail: '', ...f, severity: SEV[String(f.severity).toLowerCase()] || 'Info' });
export const initial = { run: null, tool: null, status: 'idle', steps: [], stepStatus: {}, nodes: {}, feed: [], findings: [], signoff: null, signoffDone: null, chat: [] };

const cat = (e) => ({ 'agent.message': 'Agent', 'chat.message': 'Agent', 'code.result': 'Code', 'signoff.requested': 'Sign-off',
  'signoff.resolved': 'Sign-off', 'run.waiting': 'Sign-off', 'step.failed': 'Errors', 'run.failed': 'Errors' }[e.type]
  || (e.type === 'step.started' && e.kind === 'code' ? 'Code' : e.type === 'step.started' && e.kind === 'agent' ? 'Agent' : e.type === 'step.started' && e.kind === 'human' ? 'Sign-off' : 'System'));

const line = (e) => ({
  'run.started': `Run started: ${e.tool_id}`, 'run.waiting': 'Run is waiting for a person', 'run.finished': e.summary || 'Run finished',
  'run.failed': `Run stopped: ${e.error}`, 'step.started': `Step started: ${e.title}`, 'step.finished': `Step finished: ${e.step_id}`,
  'step.failed': `Step failed: ${e.error}`, 'agent.message': e.text, 'code.result': e.text, 'chat.message': e.text,
  'finding.created': e.finding && `Finding (${e.finding.severity}): ${e.finding.title}`,
  'finding.updated': `Finding ${e.finding_id} is now ${e.status}`,
  'signoff.requested': e.question && `${e.by} is asked: ${e.question}`, 'signoff.resolved': `${e.by}: ${e.choice}${e.note ? ' (' + e.note + ')' : ''}`,
  'node.status': `${e.node}: ${e.status}` }[e.type]);

export function reduce(s, e) {
  if (e.type === 'reset') return initial;
  const next = { ...s };
  const L = line(e);
  if (L && e.type !== 'node.status') next.feed = [...s.feed, { seq: e.seq, ts: e.ts, type: e.type, cat: cat(e), actor: e.actor || (cat(e) === 'Code' ? 'Code' : ''), text: L }];
  switch (e.type) {
    case 'run.started': next.run = e.run_id; next.status = 'running'; next.steps = e.steps; next.signoffBy = e.signoff_by;
      next.nodes = { coordinator: 'running', [`department:${e.department}`]: 'idle' }; next.department = e.department; break;
    case 'node.status':
      if (e.node.startsWith('step:')) next.stepStatus = { ...s.stepStatus, [e.node.slice(5)]: e.status };
      else next.nodes = { ...s.nodes, [e.node]: e.status };
      break;
    case 'step.started': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'running' }; break;
    case 'step.finished': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'done' }; break;
    case 'step.failed': next.stepStatus = { ...s.stepStatus, [e.step_id]: 'failed' }; break;
    case 'run.waiting': next.status = 'waiting'; break;
    case 'run.finished': next.status = 'finished'; next.summary = e.summary; break;
    case 'run.failed': next.status = 'failed'; break;
    case 'finding.created': next.findings = [...s.findings, normFinding(e.finding)]; break;
    case 'finding.updated': next.findings = s.findings.map((f) => (f.id === e.finding_id ? { ...f, status: e.status } : f)); break;
    case 'signoff.requested': next.signoff = e; next.signoffDone = null; break;
    case 'signoff.resolved': next.signoff = null; next.signoffDone = e; next.status = 'running'; break;
    case 'chat.message': next.chat = [...s.chat, { seq: e.seq, actor: e.actor, text: e.text }]; break;
    default: break;
  }
  return next;
}
