# Groundwork engine: the screen

React + Vite + Tailwind, light "drawing sheet" theme, self-hosted IBM Plex fonts (nothing fetched at runtime). All data shown is synthetic. Not deployed.

## What is on it

- **Projects**: three boxes (infrastructure, building, high-tech) with the data's maturity as a word and a bar. Hover (or keyboard focus) shows the key facts, the objectives with their status, and what the synthetic data contains. On a phone the chosen project's card folds out below the row.
- **Project manager**: Ines, Sven and Hana in a scrollable strip. The project's own sector PM is chosen first; another can be picked.
- **Example requests**: a scrollable bar of real requests (one-tool and team jobs). A click puts the text in the request box; "Ask … for a plan" sends it to the PM.
- **Agents and the run box**: the six agents are dragged into the run box (or tapped, on a phone). The PM's plan names any agent it needs who is not in the box ("needed for this plan"); one button puts them in.
- **Organigram**: PM on top, the plan's agents under it with their tools. During the run each box shows its state (waiting, working, asking you, done, stopped) and the tool step running now; the hand-offs between tools are listed under it.
- **Display window**: before the run, the PM's plan (who runs what, why, what passes between tools, which objective it measures, who signs off). During the run, the narration written for an engineer, each step's findings (all of them on request), the questions with a 30 s countdown (no answer = the recommended answer, narrated), and at the end "Are you happy with the result?" with the recommended answers the sign-off also confirms. Sending back needs a note.
- **Tools**: the 18 tools, folded away at the bottom.

## API used (all in `src/api.js`)

`GET /api/health`, `GET /api/projects`, `GET /api/team`, `GET /api/prompts`, `POST /api/plans {project_id, prompt, pm_id, agents}`, `GET /api/plans/:id`, `POST /api/jobs {plan_id}`, `GET /api/jobs/:id` (polled: every 0.6 s while the job works or asks, every 2 s at the sign-off), `POST /api/jobs/:id/answer {question_id, choice}`, `POST /api/jobs/:id/signoff {choice, note}`, `GET /api/runs/:id` (a step's full findings). `?job=<id>` reopens a job; `?project=<id>` preselects a project.

## Run

```
cd ui && npm install && npm run build      # ui/dist; the engine serves it at /
cd .. && uv run uvicorn api.app:app --port 8000
```
For development: `npm run dev` (Vite on :5173, `/api` proxied to `VITE_API_TARGET`, default `http://localhost:8000`).

## Screenshots and the browser check

`npm run shots` drives the whole flow in headless Chrome against the real engine in mock mode and saves `docs/shots/<n>-<width>.png` at 1440 and 390 px. On the desktop it drags Pia into the run box, answers one question with the non-recommended option, lets the next run out its 30 s (and checks the narration says so), answers the rest, and signs off. On the phone it taps. It exits 1 on a failed step or any console error.

```
GW_MOCK_STEP_MS=300 uv run uvicorn api.app:app --port 8031     # from the repo root, after npm run build
CHROME=/path/to/chrome npm run shots                           # WIDTHS=1440 for the desktop only
```

| | 1440 | 390 |
|---|---|---|
| Start | ![](docs/shots/1-start-1440.png) | ![](docs/shots/1-start-390.png) |
| Project hover card | ![](docs/shots/2-project-hover-1440.png) | |
| Plan, agents missing | ![](docs/shots/3-plan-agents-missing-1440.png) | ![](docs/shots/3-plan-agents-missing-390.png) |
| Plan ready | ![](docs/shots/4-plan-ready-1440.png) | ![](docs/shots/4-plan-ready-390.png) |
| A question with its countdown | ![](docs/shots/5-question-1440.png) | ![](docs/shots/5-question-390.png) |
| After a question ran out | ![](docs/shots/6-after-timeout-1440.png) | |
| Final sign-off | ![](docs/shots/7-final-signoff-1440.png) | ![](docs/shots/7-final-signoff-390.png) |
| Signed off | ![](docs/shots/8-signed-off-1440.png) | ![](docs/shots/8-signed-off-390.png) |

`npm run contrast` checks the colour tokens against WCAG AA.
