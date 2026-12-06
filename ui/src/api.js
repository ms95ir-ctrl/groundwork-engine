// All network access lives here. Base path is /api (vite proxies it in dev; the engine serves ui/dist itself).
const j = async (r) => {
  if (!r.ok) { const b = await r.json().catch(() => ({})); throw new Error(b.detail || r.statusText); }
  return r.json();
};
const get = (u) => fetch(u).then(j);
const post = (u, b) => fetch(u, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(b) }).then(j);

export const getHealth = () => get('/api/health');
export const getProjects = () => get('/api/projects').then((d) => d.projects);
export const getTeam = () => get('/api/team');
export const getPrompts = () => get('/api/prompts').then((d) => d.prompts);
// agents: the agents in the run box (ids). The PM names the ones the plan needs that are not in the box.
export const makePlan = (project_id, prompt, pm_id, agents) => post('/api/plans', { project_id, prompt, pm_id, agents });
export const getPlan = (id) => get(`/api/plans/${id}`);
export const startJob = (plan_id) => post('/api/jobs', { plan_id });
export const getJob = (id) => get(`/api/jobs/${id}`);
export const answer = (id, question_id, choice, note = '') => post(`/api/jobs/${id}/answer`, { question_id, choice, note });
export const signOff = (id, choice, note = '') => post(`/api/jobs/${id}/signoff`, { choice, note });
export const getRun = (id) => get(`/api/runs/${id}`);
