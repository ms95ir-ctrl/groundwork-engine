# Groundwork engine: war-room UI

React + Vite + Tailwind dark console. Self-hosted IBM Plex fonts (npm `@fontsource`, bundled; nothing fetched at runtime). All data shown is synthetic. Not deployed.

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

## Crew (4 Dec brief: A1, A2, A3, C1)
Shapes below are Platform's confirmed contract (A1, A3, C1); A2 chat refs are a stand-in until the QS seat's shape is known. The fake server implements all of them; the real API did not serve `/api/route` when this was written (405).
- **A1 request box:** `POST /api/route {text}` -> `{route_id, tool_id|null, department, reason}`. `tool_id` null means no Confirm: the reason is shown and the picker takes over. Confirm sends `POST /api/runs {tool_id, input, route_id}`. Picking by hand still works.
- **A3 handover:** SSE `agent.handover {from, to, text}`, pinned at the top of the graph panel (`crew-handover`, outside the feed's scroll) and as marked rows in the feed's Agent tab and its own Crew tab (`feed-tab-Crew`). Ids are shown as names (Coordinator, department, step title). Node ids are `coordinator`, `department:<id>`, `step:<id>`.
- **A2 chat:** re-run and explain send `POST /api/runs/:id/chat {text, action:'rerun'|'explain', step_id|finding_id}` (text is `Re-run from step <id>` / `Explain finding <id>`, so a text-only backend still works). Answers are `chat.message {actor, text, refs?: [{type:'step'|'finding', id, label}|string]}`; refs render as chips, finding refs jump to the finding. Because the API closes the stream at `run.finished`, the UI reopens it with `?after=<last seq>` when a chat message is sent after the run ended.
- **C1 unverified:** step events with `verified:false` and `unsupported_figures:[]` show an amber text badge `unverified` (no icon) on the graph step and on that step's agent message, listing the figures and linking the High finding of the same step.
- Status labels: catalog `live|engine|calc|spec` are shown as model run / ready / calc only / spec only. `starred` comes from the API alone.

Selectors: `request-box`, `request-input`, `request-submit`, `route-pick`, `route-reason`, `route-confirm`, `route-change`, `crew-handover`, `handover-item`, `feed-tab-Crew`, `chat-input`, `chat-send`, `feed-handover`, `unverified-badge` (+ `data-step`), `unverified-finding-link`, `rerun-<step_id>`, `explain-<finding_id>`, `finding-<id>` (+ `data-severity`), `chat-message`, `chat-refs`, `signoff-shows`.

| Shot | 1440 | 390 |
|---|---|---|
| Request box and the Coordinator's pick | ![](docs/shots/real-request-box-1440.png) | ![](docs/shots/real-request-box-390.png) |
| Crew handover | ![](docs/shots/real-crew-handover-1440.png) | ![](docs/shots/real-crew-handover-390.png) |
| Unverified badge, re-run, explain (fake server) | ![](docs/shots/mock-unverified-chat-1440.png) | ![](docs/shots/mock-unverified-chat-390.png) |
| Unverified on the real API (change-register replay, see below) | ![](docs/shots/real-unverified-1440.png) | ![](docs/shots/real-unverified-390.png) |
| Its linked High finding | | ![](docs/shots/real-unverified-390-finding.png) |

Regenerate against the fake: `npm run build; MOCK_STEP_MS=500 npm run mock & PORT=4173 API=http://127.0.0.1:8787 npm run serve &` then `LABEL=mock node scripts/shots-crew.mjs`.

## Copy rules (display only)
Text from the engine, catalog and specs is never edited at the source; `ui/src/copy.js` rewrites it for display. Signers show the role only (`Quantity surveyor`); fictional names from `(demo: X)` go into a tooltip labelled `synthetic: X`. Banned words in visitor copy are rewritten (demo/mock -> synthetic, verified -> checked, scripted -> canned, processing -> working, certified -> approved, live -> model-run; tick glyphs removed; `unverified` is the only allowed form). Values sent back to the API (choices, ids) never pass through it. `node scripts/copy-audit.mjs` renders runs and greps every text, title, aria-label and placeholder for banned words.

## A2 chat and C1 figure check on the real API
- Chat (docs/api/chat.md, QS 9f74b47): `chat.message` answers with `refs`, `intent`, `verified`, `unsupported_figures`, `retried`, `fallback`. `verified === false` shows the unverified badge on the answer. A re-run is the same run: `finding.updated {status:'Superseded'}` dims and strikes the old findings, `run.rerun {from_step, recomputed, withdrawn_signoffs, ...}` resets the recomputed steps to pending and clears withdrawn sign-offs. 404/400/409 `detail` texts appear inline under the chat box; re-run buttons are disabled while the run is running.
- C1 (Change-claims 2d3f438): `agent.message` and `step.finished` carry `verified`, `unsupported_figures`, `retried` on agent steps only; `GET /api/runs/:id` steps carry them flat and hydrate the badge (`?run_id=<id>` reopens a run). Nothing is shown when the fields are missing. `verified:false` -> amber `unverified` badge linked to the High `figure_check` finding of that step. `retried:true` and passed -> no badge, a quiet `passed on retry` note linked to the Info finding.
- Smoke: `node scripts/smoke-chat.mjs` (real API on :4173) explains a finding and re-runs from `get-data` on monthly-valuation-check at 1440 and 390, and checks the inline 404. Shots: `docs/shots/real-chat-explain-*.png`, `real-chat-rerun-*.png`.

## Request box and handover on the real API
`POST /api/route` and `agent.handover` are real (Platform, merged at 4f1ce1e). The request box shows the pick and reason; Confirm sends `POST /api/runs {tool_id, input, route_id}` (checked: `route_id` reaches the API). A request that matches nothing (`tool_id: null`) shows the reason and the picker, with no Confirm. After a re-run the run stops at the next sign-off with status `waiting` (no `run.finished`); exactly one `run.finished` follows the sign-off. Real-API shots: `docs/shots/real-request-box-*`, `real-crew-handover-*`, `real-chat-rerun-flow-*`. `node scripts/shots-crew.mjs` (LABEL=real) runs the whole flow and checks these points.

## Real unverified case (contracts.change-register)
The only recorded unverified result is B1 live run `90fc275869dd` (`docs/evidence/live/contracts.change-register.md`): the model wrote the number word six as `6` in the normalise draft, the one retry kept it, so the step stayed unverified. Its run data is not stored anywhere, so `fixtures/replay_unverified.py` replays the recorded drafts (gather, normalise, normalise retry, study, narrative; `recorded_drafts()` reads both the 4-backtick and the plain 3-backtick fence styles of the evidence file, pinned by `fixtures/test_replay_unverified.py`) through the real engine and API: only the model is swapped for the recording (no key, no network, no cost); the runner, `figure_guard`, findings, SSE and `GET /api/runs/:id` are the real ones. Result matches the record: normalise `verified:false`, `unsupported_figures:["6"]`, `retried:true`, two High `figure_check` findings; every other step clean.
Run: `uv run python ui/fixtures/replay_unverified.py --port 8010` (from the repo root), `PORT=4173 API=http://127.0.0.1:8010 node scripts/serve.mjs`, then `node scripts/shots-unverified.mjs`. It checks the badge on the graph step and the feed, that the link focuses the High finding, and that `?run_id=<id>` reopens the run with the badge.

## 390 px polish (5 Dec)
The request box is a growing textarea (`request-input`; Enter still submits, Shift+Enter adds a line). Feed tabs wrap with an 8 px gap and do not shrink, so Sign-off and Errors stay fully visible. `node scripts/audit-390.mjs` (SET=before|after, TOOL=<id>, W=390|1440) measures page and element overflow, tap targets under 44 px, text under 12 px, and clipping: overflow hidden/clip with scroll size larger than the client, text past a panel edge, and sibling tabs that overlap or have no gap. Shots go to `docs/shots/{W}-{set}-{tool}-{panel}.png` plus `390-<set>-request-box-long.png` and `390-<set>-feed-tabs.png` (graph, findings, chat, signoff, unverified, feed per tab, request box, feed tabs). Before this clipping pass the request field and the Errors count were clipped at 390. After: 0 page overflow, 0 controls under 44 px, 0 text under 12 px, 0 clips (<= 767 px; at 1440 the controls stay compact). Earlier changes: grid columns are `minmax(0,1fr)` below `lg`, controls are 44 px high at <= 767 px (`index.css`), all text is at least 12 px, feed rows stack time and source above the text on narrow screens, the unverified badge is a two-line block (verdict and figure, then retried and the linked finding). `scripts/check-replay.mjs` prints the replay verdicts.

## Live-to-mock fallback badge
When a model run falls back to the mock (`llm.mode` `{mode:'mock', reason, step_id}`), the UI shows a sky badge **Synthetic text, not a model** plus the reason in plain words (`model call cap reached`, `phase call cap reached`, `no model key set`). It appears on the run status (when `step_id` is null), on each affected agent step in the graph and the feed, and on a chat message that carries or cites that draft. Selectors: `mock-badge` (`data-step`, `data-reason`). Reopen via `/?run_id=` hydrates the same fields from `GET /api/runs/{id}` steps. The stand-in mock emits this when `POST /api/runs` includes `llm_fallback` (or `?fallback=no-key` in the UI). Check: `node scripts/check-mock-badge.mjs`.

## Recording for the root README (docs/media)
`docs/media/run-mock.gif` (embedded in the root README) and `run-mock.mp4` (linked) are one full run of this UI against the real API in mock mode: no key, no model calls. Flow: plain request, the Coordinator's pick and reason, Confirm, department handover, steps, a finding, sign-off, finished. Regenerate: `cd ui && npm run build && node scripts/record-run.mjs` (needs uv, node, ffmpeg, Chrome; once `npx playwright install ffmpeg` for Playwright's video recorder). It starts and stops its own API (port 8015) and static server (4175). `RECORDER=frames` builds the GIF from screenshots instead if video recording is unavailable. GIF size is tuned with ffmpeg palettegen (gifsicle is not installed); options `GIF_WIDTH` (1000) and `GIF_FPS` (8).
