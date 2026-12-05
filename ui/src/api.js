// All network access lives here. Base path is /api; vite proxies it (see vite.config.js).
const j = async (r) => { if (!r.ok) { const b = await r.json().catch(() => ({})); throw new Error(b.detail || b.error || r.statusText); }; return r.json(); };
const post = (u, b, method = 'POST') => fetch(u, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then(j);

export const getHealth = () => fetch('/api/health').then(j);
export const getTools = () => fetch('/api/tools').then(j).then((d) => d.tools);
export const startRun = (tool_id, input = {}, route_id, extra = {}) => post('/api/runs', { tool_id, input, ...(route_id ? { route_id } : {}), ...extra });
// A1 (Platform-confirmed): POST /api/route {text} -> {route_id, tool_id|null, department, reason}
export const getRun = (id) => fetch(`/api/runs/${id}`).then(j);
export const routeRequest = (text) => post('/api/route', { text });
export const signOff = (run, signoff_id, choice, note) => post(`/api/runs/${run}/signoff`, { signoff_id, choice, note });
// A2: plain text plus optional structured hints (action: 'rerun'|'explain', step_id / finding_id); extra fields are ignored if unsupported.
export const sendChat = (run, text, extra = {}) => post(`/api/runs/${run}/chat`, { text, ...extra });
export const setFinding = (run, fid, status) => post(`/api/runs/${run}/findings/${fid}`, { status }, 'PATCH');

export const EVENT_TYPES = ['run.started', 'run.waiting', 'run.finished', 'run.failed', 'node.status', 'step.started', 'step.finished',
  'step.failed', 'agent.message', 'code.result', 'finding.created', 'finding.updated', 'signoff.requested', 'signoff.resolved', 'chat.message', 'agent.handover', 'run.rerun', 'llm.mode'];

export function openEvents(run, onEvent, onState, after = 0) {
  const es = new EventSource(`/api/runs/${run}/events${after ? `?after=${after}` : ''}`);
  EVENT_TYPES.forEach((t) => es.addEventListener(t, (e) => onEvent(JSON.parse(e.data))));
  es.onopen = () => onState('connected');
  // The real API closes the stream after run.finished / run.failed; stop EventSource from reconnecting.
  const end = (ev) => { if (ev.type === 'run.finished' || ev.type === 'run.failed') { es.close(); onState('ended'); } };
  ['run.finished', 'run.failed'].forEach((t) => es.addEventListener(t, (e) => end(JSON.parse(e.data))));
  es.onerror = () => onState(es.readyState === 2 ? 'ended' : 'reconnecting');
  return () => es.close();
}
