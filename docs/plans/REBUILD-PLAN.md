# Rebuild plan: from tool runner to project organisation (owner's picture, 5 Dec 2026)

Builder: Claude, working directly in this repo. State lives in this file, so any Claude session (or a second Pro account) can continue. Tick a step only when its "done when" is true and pushed.

## The picture (owner's words, condensed)

- **Start screen:** project boxes. Hovering a box shows its key facts, what data it contains, and its maturity as a word plus a percentage bar. The tools are listed small, not taking half the page.
- **Project managers:** 3 of them, in a scrollable strip: infrastructure, superstructure, high-tech.
- **Agents:** 6 specialist agents (the departments). You drag them into the run box.
- **Example prompts:** a scrollable bar under the prompt box with real requests an engineer gets ("review this programme and assess…", "give me a dashboard of…", "analyse these contracts and show…"). They show single tools and tools working together.
- **The run starts from the prompt.** The project manager decides which tools the agents use. Agents and tools drop into an organigram: PM on top, agents below, and each agent's box shows the tool step running now.
- **Display window:** plain explanations of what is being done, written for an engineer, then the results.
- **Mid-run questions:** 3–4 per run, placed once the user is curious. Each has a 30 s countdown, then the default (an assumption or recommendation) is taken and the run carries on.
- **End:** "Are you happy with the result?", then the user signs off.
- **Projects:** one per sector, each built from public data, rules and benchmarks, with enough consistent data that all 18 tools give sensible results.

## Rules that still hold

- Code calculates, the agent drafts, a person signs off. No figure or date comes from a model.
- Fictional project and party names, even when the project is modelled on public data.
- Demo mode works without a key. The explanations and mid-run questions come from code templates, so they work in demo mode too. In live mode a model may polish the wording only.
- Standalone. Never weaken a test.

## Steps

| # | Step | Done when |
|---|---|---|
| R1 | **Research the public basis** for the 3 projects: cost benchmarks, typical programmes, contract and technical rules, with sources. | `projects/SOURCES.md` lists every source and what was taken from it. |
| R2 | **Build the 3 projects** (`projects/<id>/`): facts, objectives, data sets for all 18 tools, maturity. | Each of the 18 tools runs on each project (54 runs) with no demo fallback. A sense check is written per run. Tests pass. |
| R3 | **Project layer in the engine:** project list and hover-summary API; tools read the project's data. | API tests; the old tool-only path still works. |
| R4 | **PM and agents:** the prompt becomes a plan (agents, tools, order, hand-offs between tools); 3 PM profiles; 6 agent profiles. Works in demo mode. | Every example prompt produces a sensible plan; tests. |
| R5 ✅ | **Run flow:** engineer-readable narration per step; 3–4 mid-run questions with defaults and a 30 s timeout; "happy?" question, then sign-off. | Test: an unanswered question takes the default and the run continues. |
| R6 ✅ | **New screen:** project boxes with hover, PM strip, draggable agents, organigram, display window, example prompts, small tool list. Desktop first, then phone. | Screenshots; the owner looks at it. |
| R7 | **Showcase:** README, recording, evals rerun on the new projects. | The owner signs off. |

## Status

- 21 Dec: R7 started. New top-level README for readers (what it is, the rule, how a run works, install and run, the projects, the tools, limits); the old README moved to `docs/engine-reference.md` with a note. Fresh clone + `sh demo.sh` tested on the laptop: UI built and served, `/api/health` and `/api/projects` answer. `tests/test_readme_shots.py` now also checks `ui/docs/shots` paths. Not done: a new recording of the current screen (the GIF in `docs/media` shows the old screen and is no longer linked), evals rerun.

- 6 Dec: R6 done. The old single-tool screen is gone (its components, fake server, fixtures and 131 old screenshots; git history keeps them). New screen in `ui/src`: project boxes with maturity word + bar and a hover card (facts, objectives with status, what the synthetic data contains); the PM strip (the project's sector PM first); a scrollable bar of the 17 example requests; the request box ("Ask Ines for a plan"); the six agents, dragged (or tapped) into the run box, with the agents the plan needs marked; the organigram (PM on top, agents under it with their tools; during the run each box shows waiting / working / asking you / done / stopped and the step running now; hand-offs listed); the display window (plan, narration, findings per step on request, questions with a 30 s countdown bar, final sign-off listing the recommended answers it confirms, note required to send back); the 18 tools folded away. Desktop first; on a phone the setup folds away during a run and new questions scroll into view. The screen polls `GET /api/jobs/:id`. `ui/scripts/shots.mjs` is the browser check and the screenshots (`ui/docs/shots`, 1440 and 390): drag, one answer, one question left to run out its 30 s, sign-off, a new request after it; no console errors. Fixes found by looking at the screen: a default taken at once is narrated in the plain question (not the tool's "sign off, send back or annotate"); the monthly update review rated "Finish moved 0 days" medium (now: later = medium, unchanged or earlier = info) and its "Missing input" findings now say what is missing. Not done: the top-level README still describes the old screen (R7). Next: R7, the showcase.
- 6 Dec: R5 done. `engine/job.py` carries out a plan: each agent runs its tool on the project's data, one after another. The display window gets narration written in code for an engineer: before each step (who runs what, what data it reads, what it takes from earlier steps, why), the result (finding counts, the findings that matter with info lines left out, which objective it measures, who signs off), and the end summary. Questions: every tool sign-off point has an entry in `QUESTIONS` (weight, plain question, recommended answer and why; some defaults depend on the findings, e.g. hold invoices when lines do not match). At the start the 4 most interesting points, spread over the tools, are picked; the others take the recommended answer at once (narrated, held for the final sign-off). Each question waits 30 s, then the default is taken and the run carries on (a timer in the served app; `get` also takes an overdue default, so a restart never leaves a job stuck). Below 3 questions the job adds "confirm the high (else medium) findings" and, at the end, a follow-up ("Bea could take this further…"; yes adds the next tool from the hand-offs). Team prompts ask 3–4; single-tool prompts 2–3 (handover, budget and quotes have no follow-up tool, so 2). End: "Are you happy with the result?" with no countdown; sending back needs a note. The organigram box shows the tool step running now (`Engine.watch`). API: `POST /api/jobs {plan_id}`, `GET /api/jobs/{id}`, `POST /api/jobs/{id}/answer`, `POST /api/jobs/{id}/signoff`, `GET /api/jobs/{id}/events` (SSE). Tests: `engine/test_job.py` (an unanswered question takes the default and the run continues; all 17 example prompts × 3 projects run through on defaults; restart; real timer). Fixes from the sense check: the minutes tracker's chair steps follow the actions found (`chair_1`…`chair_4`, skipped beyond the number of candidates), so the projects now have their own meetings (Nordtor 14, Lindenhof 12, Mainfeld 21); the handover pack reads `contract_form` and does not report the NEC early-warning register on VOB/B. Not done: live-mode polishing of the narration by a model (code wording only for now); the change register's 28-day flag still reads like a FIDIC clock (SENSE-CHECK 1). Next: R6, the new screen.
- 6 Dec: R4 done. The team: `config/team.yaml` (3 PMs: Ines infrastructure, Sven superstructure, Hana high-tech; 6 agents: Pia planning, Quentin QS, Sam site records, Bea procurement, Conrad contracts, Mina meetings and records). Example prompts: `config/prompts.yaml` (17: 9 single-tool, 8 team). `engine/plan.py` turns a prompt into a plan in code (bundles, tool phrases, department words): steps ordered by hand-offs (what passes from tool to tool, in an engineer's words), why each tool, which objective it measures, who signs off (the project's own person where the role matches), organigram, agents missing from the box, at most 6 tools. A dashboard prompt picks the tools that measure the project's objectives plus the PM's own concern. Live mode: a model may choose the tools; code orders them and writes every word; failures fall back to code. API: `GET /api/team`, `GET /api/prompts`, `POST /api/plans`, `GET /api/plans/{id}`. Tests: `engine/test_plan.py` (every example prompt on every project). Hand-offs are declared in the plan; R5 makes them visible in the run (narration). Next: R5, the run flow.
- 6 Dec: R3 done. `engine/projects.py` + `GET /api/projects`, `GET /api/projects/{id}`, `POST /api/runs {project_id, tool_id}` (runs on the project's own data; a given input overrides single fields), `GET /api/runs?project_id=`. Each objective names the activity or tool that measures it; code states a status only where the facts give one (completion, energisation, facade). Planted problems are never served (test). Tests: `api/test_projects_api.py`. Next: R4, PM and agents (prompt → plan).
- 6 Dec: R2 done. 18 tools x 3 projects run on project data with every plant found; sense check in `projects/SENSE-CHECK.md`. Next: R3, the project layer in the engine.
- 5 Dec, R1 first pass: `projects/SOURCES.md` (sources) and `projects/PROJECTS.md` (sizing of the 3 projects). Waiting for the owner's OK. Three figures are still open: BKI office cost, sewer price per metre, productivity rates.

### R2 progress (tool by tool)

How it works: `projects/_build/<project>.py` → `facts.yaml` (code computes dates, values, maturity). `projects/_build/inputs.py` builds each tool's run input from the facts and declares the planted problems (PLANTS) first. `projects/_build/try_tool.py <project> <tool>` runs one tool in mock mode. `projects/test_projects.py` checks every tool runs on project data and finds its plants.

| Tool | Inputs | Plants found | Notes |
|---|---|---|---|
| planner.programme-quality-check | ✅ | ✅ 9/9 | CSV input now takes `plan_start` |
| planner.monthly-update-review | ✅ | ✅ 6/6 | mock replays the demo's canned answers only for the demo |
| planner.three-week-look-ahead | ✅ | ✅ 6/6 | opt-in: per-crew capacity, `material_on_site` |
| qs-office.monthly-valuation-check | ✅ | ✅ 6/6 | variations and materials on site from facts (changes, materials_on_site) |
| qs-office.quantity-reconciliation | ✅ | ✅ 6/6 | many "remaining work" info findings (noise for the UI, R5) |
| qs-office.budget-against-forecast | ✅ | ✅ 6/6 | packages = WBS groups; budget = value less 8 % (assumption) |
| site-gate.daily-site-report | ✅ | ✅ 6/6 | one weather reading per day (main contractor's note); report letters past b fixed |
| site-gate.labour-and-plant-records | ✅ | ✅ 6/6 | known trades/plants from input; project name in the report header; missing party-day = 0 |
| site-gate.weekly-progress-report | ✅ | ✅ 6/6 | quantities as a list (any activity), not only the demo's 3 columns |
| buyer.procurement-schedule | ✅ | ✅ 6/6 | only packages still to order; data-centre lead times from SOURCES.md |
| buyer.quote-levelling | ✅ | ✅ 6/6 | one package per project, three fictional quoters |
| buyer.po-invoice-matching | ✅ | ✅ 6/6 | weekly deliveries from the site diary; an over-billed line also shows "no delivery record" |
| contracts.change-register | ✅ | ✅ 6/6 | change letters/instructions/minutes written from the facts' changes; mock uses the project's own replay, never the demo's letters |
| contracts.notice-deadline-tracking | ✅ | ✅ 3/3 | VOB/B has no day count: the tool now counts calendar days since awareness when no notice is on file (high) |
| contracts.delay-claim-build-up | ✅ | ✅ 6/6 | milestones (0 days) fixed; new finding when site records cover fewer days than the event window |
| meeting-room.minutes-action-tracker | ✅ | ✅ 6/6 | project replay instead of the demo's canned proposal. Limit: the chair steps are fixed to actions 12.1/12.2, so every project's minutes are progress meeting 12 (fix in R5) |
| meeting-room.decision-trail | ✅ | ✅ 3/3 | trail about each project's disputed change; Lindenhof has the instruction but no minutes |
| meeting-room.handover-pack | ✅ | ✅ 9/9 | "Early warning" register reported missing: VOB/B has none (NEC term); leave or rename in R5 |

**All 18 tools run on all 3 projects (54 runs) with their plants found.** Sense check: `projects/SENSE-CHECK.md` (per-run lists in `projects/<id>/RUNS.md`). **R2 done (6 Dec).** The open items in the sense check belong to R5/R6 (wording per contract, grouping noise, chair steps).

## Open questions

- Owner OK on the three projects (names, size, stories).
