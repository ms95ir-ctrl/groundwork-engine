# Groundwork engine: war-room UI

React + Vite + Tailwind dark console. Self-hosted IBM Plex fonts (npm `@fontsource`, bundled; nothing fetched at runtime). All data shown is synthetic. The engine is not live.

## Run (no key, no Platform needed)
```
cd ui && npm install
npm run dev        # fake engine API on :8787 plus Vite on :5173
npm run build      # production bundle in ui/dist (not committed)
```
Then: pick a tool, press Run, watch the graph and feed, answer the sign-off, mark findings Confirmed/Dismissed, use the chat.

## Fake -> real API (one line)
`ui/.env` (copy of `.env.example`) holds `VITE_API_TARGET`. `http://localhost:8000` is Platform's FastAPI (`uv run uvicorn api.app:app --port 8000` from the repo root; runs in mock-LLM mode, no key); `http://localhost:8787` is the fake `mock/server.mjs` (`npm run mock`). Restart `vite`/`vite preview` after changing it. The UI only calls `/api/...`, all in `src/api.js`.

## Event contract (v0 by Studio; Platform confirmed the format at 02:16 on 3 Dec 2026)
Platform adopted this as-is: SSE `event:` = type, `id:` = seq, severities lowercase on the wire, sign-off options are the spec's own or `Sign off`/`Send back`/`Annotate`, and `choice` is the option string. `node.status` uses `node` = `coordinator`, `department:<id>` (e.g. `department:planner`), and once per step.
- `GET /api/tools` -> `{tools:[{id:"qs-office.monthly-valuation-check", name, department, department_name, signoff_by, starred, status}]}`
- `POST /api/runs {tool_id, input}` -> `{run_id}`
- `GET /api/runs/:id/events` SSE, `event:` = type, `data:` = JSON with `type, run_id, seq, ts`; replays from `Last-Event-ID`.
- Types: `run.started{tool_id,department,signoff_by,steps:[{id,kind,title}]}`, `run.waiting`, `run.finished{summary}`, `run.failed{error}`, `node.status{node,status}`, `step.started{step_id,kind,title}`, `step.finished`, `step.failed{error}`, `agent.message{actor,text}`, `code.result{step_id,text,data}`, `finding.created{finding:{id,severity,title,detail,status}}`, `finding.updated{finding_id,status}`, `signoff.requested{signoff_id,step_id,by,question,shows[],options[]}`, `signoff.resolved{signoff_id,by,choice,note}`, `chat.message{actor,text}`.
- `POST /api/runs/:id/signoff {signoff_id, choice, note}`; `POST /api/runs/:id/chat {text}`; `PATCH /api/runs/:id/findings/:fid {status}`.
- Severity: High|Medium|Low|Info. Status: Open|Confirmed|Dismissed. Step kind: code|agent|human.

## Differences between the real API and v0 (and how the UI copes)
- The SSE stream closes after `run.finished`/`run.failed`; the UI closes its EventSource on those events so it does not reconnect-loop.
- Per-step `node.status` (`step:<id>`, including `waiting`) is used for step colour, besides `step.*` events. `department:<id>` goes running -> running (after sign-off) -> done/failed.
- `run.finished` carries `summary` and `results`; the UI shows nothing extra from `results` yet.
- `GET /api/tools` includes `steps`; the graph previews them before a run.
- `signoff.requested.shows` is a dict on the real API (list in the mock); both render.
- Only `demo.totals` is served so far; the picker always lists all 18 names and disables those the engine does not serve.

## Screenshots (real API, mock-LLM mode, synthetic data)
Picker, sign-off waiting, finished with findings, and the Errors tab after Send back. 1440 and 390 each:

| | 1440 | 390 |
|---|---|---|
| Picker | ![](docs/shots/real-1-picker-1440.png) | ![](docs/shots/real-1-picker-390.png) |
| Sign-off waiting | ![](docs/shots/real-2-signoff-waiting-1440.png) | ![](docs/shots/real-2-signoff-waiting-390.png) |
| Finished, findings | ![](docs/shots/real-3-finished-findings-1440.png) | ![](docs/shots/real-3-finished-findings-390.png) |
| Errors tab | ![](docs/shots/real-4-errors-tab-1440.png) | ![](docs/shots/real-4-errors-tab-390.png) |

Regenerate: `npm run build && npm run preview &` with the API up, then `LABEL=real TOOL=Totals npm run shots`. Against the fake: `LABEL=mock npm run shots` with `MOCK_STEP_MS=500 npm run mock`.

## Notes against `engine/contract.py` (checked at 02:15)
- Contract severities are lowercase (`info|low|medium|high`); the UI shows them as High/Medium/Low/Info.
- `SignOff.shows` may be a dict, list or string; the UI renders all three.
- `SignOff.options` default there is `approve`/`reject`; the UI renders whatever options the event carries. The mock uses Sign off / Send back / Annotate (brief 3.3).

## One origin (demos, other seats)
`npm run build`, then `PORT=4173 API=http://127.0.0.1:8010 npm run serve` serves `ui/dist` at `/` and proxies `/api/*` (incl. SSE) to the engine API. The built bundle only calls relative `/api/...` paths; no host is baked in.

## Test hooks
`data-testid`: `tool-picker`, `tool-<tool_id>` (+ `data-starred`, `data-available`), `run-start`, `run-status` (+ `data-status`), `signoff-panel` (+ `data-state=idle|waiting`), `signoff-option` (+ `data-option`), `signoff-note`, `graph`, `feed`, `feed-tab-<All|Agent|Code|Sign-off|Errors>`, `findings`, `chat`. URL: `/?tool=<tool_id>&run=1` preselects and starts a tool. Sign-off option labels come from the engine (spec's own); do not assume "Sign off".

## Sign-off panel against the real API
`shows` dicts render as a key/value list (nested dicts as indented sub-lists, lists one item per line, multi-line text kept as lines), scrolling inside the panel so the buttons stay visible.

| Tool | 1440 | 390 |
|---|---|---|
| daily-site-report | ![](docs/shots/real-signoff-daily-site-report-1440-panel.png) | ![](docs/shots/real-signoff-daily-site-report-390-panel.png) |
| monthly-valuation-check | ![](docs/shots/real-signoff-monthly-valuation-check-1440-panel.png) | ![](docs/shots/real-signoff-monthly-valuation-check-390-panel.png) |

Regenerate: `node scripts/shots-signoff.mjs` (real API served on :4173).
