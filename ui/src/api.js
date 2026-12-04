// All network access lives here. Base path is /api; vite proxies it (see vite.config.js).
const j = async (r) => { if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText); return r.json(); };
const post = (u, b, method = 'POST') => fetch(u, { method, headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then(j);

export const getTools = () => fetch('/api/tools').then(j).then((d) => d.tools);
export const startRun = (tool_id, input = {}) => post('/api/runs', { tool_id, input });
export const signOff = (run, signoff_id, choice, note) => post(`/api/runs/${run}/signoff`, { signoff_id, choice, note });
export const sendChat = (run, text) => post(`/api/runs/${run}/chat`, { text });
export const setFinding = (run, fid, status) => post(`/api/runs/${run}/findings/${fid}`, { status }, 'PATCH');

export const EVENT_TYPES = ['run.started', 'run.waiting', 'run.finished', 'run.failed', 'node.status', 'step.started', 'step.finished',
  'step.failed', 'agent.message', 'code.result', 'finding.created', 'finding.updated', 'signoff.requested', 'signoff.resolved', 'chat.message'];

export function openEvents(run, onEvent, onState) {
  const es = new EventSource(`/api/runs/${run}/events`);
  EVENT_TYPES.forEach((t) => es.addEventListener(t, (e) => onEvent(JSON.parse(e.data))));
  es.onopen = () => onState('connected');
  // The real API closes the stream after run.finished / run.failed; stop EventSource from reconnecting.
  const end = (ev) => { if (ev.type === 'run.finished' || ev.type === 'run.failed') { es.close(); onState('ended'); } };
  ['run.finished', 'run.failed'].forEach((t) => es.addEventListener(t, (e) => end(JSON.parse(e.data))));
  es.onerror = () => onState(es.readyState === 2 ? 'ended' : 'reconnecting');
  return () => es.close();
}
