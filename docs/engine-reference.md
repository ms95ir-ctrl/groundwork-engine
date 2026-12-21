> **Note:** this is the engine reference from before the December 2026 rebuild. The tool contract, API and events below still apply; the screen it describes has been replaced (see the main README). Paths are relative to the repository root.

# Groundwork engine

Groundwork is an AI crew for construction project controls. Each of its 18 tools does one job a project team now does by hand, such as checking a monthly valuation, tracking contract notice deadlines or levelling supplier quotes. The agent drafts the wording, ordinary code calculates every figure and date, and a named person signs off before anything is final. It is meant for project managers, quantity surveyors, planners, buyers and contract managers in civil engineering, and for anyone judging whether this kind of tool can be trusted. It runs on your own machine on synthetic data only: no real project, firm or person is in it.

**What to look at first**

1. Run `sh demo.sh`, open http://127.0.0.1:8000, then type a plain request or pick a ★ tool (needs `uv`; mock mode, no key).
2. See where code stops the agent from inventing figures: `tools/qs-office/monthly-valuation-check/calc.py` and `tool.py`.
3. See the screens without running anything: `docs/shots/overview.png`, and every tool's inputs, steps and sign-offs in `docs/tools.md`.

<!-- studio:recording -->
<img src="docs/media/run-mock.gif" alt="A full run in the war-room UI: a plain request, the Coordinator's pick and reason, the department handover, the steps, a finding, and the sign-off" width="100%">

*One full run in mock mode, synthetic data, 22 s. [MP4 version](docs/media/run-mock.mp4)*
<!-- /studio:recording -->

A showcase of agentic workflows for civil-engineering teams. It is **not a SaaS product**: there is no login, no pricing and no landing page. You run it locally, pick a department and a tool, give it input, watch the run, and sign off the result. All projects, firms and people in it are fictional; the data is synthetic.

## 1. What the engine is

The engine runs catalogued construction workflows as step graphs. Each workflow ("tool") is one YAML entry in `catalog/<department>/<tool>.yaml` plus code in `tools/<department>/<tool>/`; a run walks the tool's steps in order, streams what happens, and stops at the points where a named person must decide. There are six departments (`planner`, `meeting-room`, `qs-office`, `buyer`, `contracts`, `site-gate`); the tools that exist are listed in section 5. A dummy tool, `demo.totals`, is also registered so the engine can be exercised end to end; `GET /api/tools` omits it unless `GW_DEMO_TOOLS=1`, so the picker header shows 18 served.

## 2. The rule: code calculates, the agent drafts, a person signs off

The rule is built into the tool contract (`engine/contract.py`), not just stated:

- **Calculates: step kind `code`.** The step calls the tool's `calc.py` and returns plain data. No model call. Every figure and date in an output comes from here.
- **Drafts: step kind `agent`.** The step calls `ctx.llm(prompt_name, data)` and may only quote the data it is given. The wrapper's system prompt tells the model to use only the figures and dates supplied and never to calculate or invent one (`models/llm.py`). The prompt text lives in each tool's `prompts.md` (one `## <prompt_name>` section per prompt).
- **Signs off: step kind `human`.** The step returns a `SignOff`; the run pauses (run status `waiting`, event `run.waiting`) until a person answers. The person's choice comes back to the step as `ctx.answers[step_id]`, with `ctx.notes[step_id]` and `ctx.payloads[step_id]` (see `docs/resume.md`).

What a choice does is set by an explicit outcome on the `SignOff` (`SignOff.outcomes`), never by the option's name:

| Outcome | Effect |
|---|---|
| `continue` | carry on with the next step |
| `annotate` | carry on; the note is kept |
| `send_back` | the run stops with status `rejected` |
| `rerun` | start the tool again from step 1 |
| `end` | stop cleanly (run ends as `ended`) |

If a spec gives no options the defaults are `Sign off` (continue), `Send back` (send_back) and `Annotate` (annotate). Tools may define their own options and map them to outcomes. Any step can also raise a finding with a severity of `info`, `low`, `medium` or `high`; a person can mark findings Confirmed or Dismissed in the UI.

## 3. Quick start

**Clone** the `engine` branch (replace `<owner>` with the repository owner):

```
git clone -b engine https://github.com/<owner>/groundwork-engine.git
cd groundwork-engine
```

**Before you start (once).** You need `uv`. You do not need a system Python 3.12: `uv` installs Python 3.12 (pinned in `.python-version`) and the packages itself, so the first run needs the network. For the web UI, Node.js 20.19+ or 22.12+ with npm. No API key, no model calls, nothing is served beyond your own machine. If `uv` is missing, `sh demo.sh` prints "'uv' is not installed" with the install command and exits 127; if node/npm is missing and `ui/dist` is not built, it prints "UI: node/npm not found" and serves the API only (no page at `/`).

```
curl -LsSf https://astral.sh/uv/install.sh | sh     # installs uv to ~/.local/bin, no sudo
. "$HOME/.local/bin/env"                             # puts ~/.local/bin on PATH (or open a new shell)
# Node + npm, Linux x86-64, no sudo (elsewhere: your distro's nodejs and npm, nvm, or the installer from nodejs.org):
f=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep linux-x64.tar.gz | sed 's/.*  //')
mkdir -p ~/.local/bin && curl -fsSL -o /tmp/node.tar.gz "https://nodejs.org/dist/latest-v22.x/$f"
tar -xzf /tmp/node.tar.gz -C ~/.local && ln -sf ~/.local/"${f%.tar.gz}"/bin/node ~/.local/bin/node && ln -sf ~/.local/"${f%.tar.gz}"/bin/npm ~/.local/bin/npm
```

Then, from the cloned folder:

```
sh demo.sh             # the demo at http://127.0.0.1:8000 (if 8000 is in use: PORT=8080 sh demo.sh)
make demo              # the same thing (the Makefile target just runs ./demo.sh)
```

`make` is not installed on every machine (it is not on the box this was built on); `sh demo.sh` does not need it.

What `demo.sh` does, in order:

0. Checks that `uv` is on PATH (see above).
1. Removes `OPENROUTER_API_KEY` and `GW_LIVE` from the environment, sets `GW_MOCK=1` and `GW_MOCK_STEP_MS=0` (override the delay with `GW_MOCK_STEP_MS`), and never reads `.env`. Mock mode is forced: no provider is called.
2. Runs `scripts/demo.py` once: the dummy tool end to end, printing a summary.
3. Runs `scripts/build_ui.sh`: if `ui/dist` is missing and node/npm are installed, it runs `npm ci && npm run build` in `ui/` (log: `var/ui-build.log`); if node/npm is missing or the build fails it prints why and the demo serves the API only.
4. Serves the app with uvicorn on `http://127.0.0.1:${PORT:-8000}` (default port 8000, bound to 127.0.0.1 only). If `ui/dist` exists, the API app serves it at `/`; the API is under `/api/`.

**Live mode (a real model).** Put `OPENROUTER_API_KEY=...` in `.env` (git-ignored; `.env.example` shows the names) and set `GW_LIVE=1` in `.env` or the environment, then `make run`. `make run` sources `.env` and runs `uvicorn api.app:app --port 8000`. Without `GW_LIVE=1` the wrapper stays in mock mode even if a key is present; `GW_MOCK=1` forces mock even with both. The key is read from the environment at call time only. The checked-in tests and the demo run in mock mode only.

**Tests and smoke test.**

```
uv run pytest -q                   # whole suite, mock mode, no key (prints "N passed" last)
sh scripts/demo_smoke.sh           # starts demo.sh on a free port, checks /api/health, /api/tools, starts a run and
                                   # reads the SSE stream to the first sign-off, then stops the server and checks no process is left
```

`scripts/morning_raw.py` prints one raw status report (recent engine commits, the pytest tail, the demo's first lines, open pull requests via `gh`, the status table if `scripts/status_table.py` exists, and the cost-log total). It reports a failing command as a failure; for instance `gh` not being logged in is shown as an error, not as zero pull requests.

`scripts/status_report.py` prints the data for the STATUS report (brief 4 Dec, section 4) from files only: a per-tool table (live run, figure check for run 1 and the latest run, cost; from `docs/evidence/live-runs.jsonl`, `docs/evidence/live/<tool-id>[.<tag>].md` and `figure-verdicts.md`), the USD total, cost by phase from the tracked map `docs/evidence/live/phase-ledger.jsonl` (the 6-field ledger has no `phase` field), and which evidence paths exist. `--status` writes the morning STATUS (`docs/changelog/<date>-STATUS.md`) with sections Decisions needed, Done and verified, and Not done; `--raw` appends the brief's git/pytest/demo_smoke output. It makes no model calls and exits 0 even when evidence is missing; `--out FILE` and `--date` are optional.

## 4. Architecture

- **`engine/contract.py`**: the tool contract: `Tool`, `Step`, `SignOff`, `Finding`, `RunContext`, `Answer`. Step kinds `code | agent | human`; severities `info | low | medium | high`; sign-off outcomes as in section 2. A `Step` can carry `when(ctx)`; when it returns False the step is skipped.
- **`engine/runner.py`**: `Engine(Store, Llm, tools)` with `start`, `execute`, `resume`, `chat`, `set_finding` and `detail`. It runs steps in order, pauses at a human step, and resumes by re-calling that step with the answer. Terminal statuses: `done`, `ended`, `rejected`, and `failed` if a step raises. `engine/registry.py` discovers tools: every `tools/<dept>/<tool>/tool.py` that defines a `Tool` subclass with an `id`.
- **Model calls (`models/llm.py`, `config/models.yaml`).** LiteLLM wrapper. Mock mode (the default) still goes through `litellm.completion(mock_response=...)` and returns a deterministic text built only from the data given, at USD 0 (`docs/llm-mock.md`). Models per department are in `config/models.yaml` (OpenRouter ids, used in live mode only). **Cost cap: USD 10.00 total for the whole run** (all tools, all days; owner brief 4 Dec). Spend is the live `usd` in tracked `docs/evidence/live-runs.jsonl` plus the local cost log, a line in both counted once, re-read before every live call (a fresh process or clone cannot reset it); once it is reached calls fall back to mock. Optional per-phase stop on top: `GW_PHASE=<name>` tags cost-log lines and `GW_PHASE_CAP_USD=<usd>` stops live calls for that phase (e.g. `GW_PHASE=B1 GW_PHASE_CAP_USD=2`). **Cost log:** one JSON line per call, with the fields `tool_id`, `mode`, `department`, `model`, `prompt`, `prompt_tokens`, `completion_tokens`, `tokens`, `usd`, `night`, `ts` and, when `GW_PHASE` is set, `phase` (older lines used `cost_usd` instead of `usd`). `Llm` writes to `var/cost-log.jsonl` by default; the served app (`api/app.py`) passes `${GROUNDWORK_DATA:-data}/cost-log.jsonl`. `var/` and `data/` are git-ignored.
- **Storage.** SQLite via `engine/store.py` (tables: runs, steps, findings, signoffs, events). The served app uses `${GROUNDWORK_DATA:-data}/engine.db`.
- **API (`api/app.py`, FastAPI).** `GET /api/health`, `GET /api/tools`, `GET /api/cost`, `GET /api/runs`, `GET /api/runs/:id`, `POST /api/route {text}` (A1: the Coordinator picks a tool and says why in one sentence; returns `{route_id, tool_id, department, reason}`, `tool_id` null when nothing fits, canned pick in mock), `POST /api/runs {tool_id?, input|inputs?, route_id?}` (a `route_id` confirms that pick: 404 unknown, 409 no match, other tool or already used; `tool_id` alone is picking by hand), `POST /api/runs/:id/signoff`, `POST /api/runs/:id/chat`, `PATCH /api/runs/:id/findings/:fid`.
- **Live events (SSE).** `GET /api/runs/:id/events`. The SSE `event:` is the type and `id:` the sequence number; events are stored in SQLite and replay from `Last-Event-ID`. The stream ends after `run.finished` or `run.failed`, or when the client disconnects. Event names: `run.started`, `run.waiting`, `run.finished`, `run.failed`, `node.status`, `step.started`, `step.finished`, `step.failed`, `agent.message`, `agent.handover` (A3, `{from, to, text}`, nodes `coordinator` -> `department:<id>` -> `step:<first step>`, once at run start; a model message each in live mode, canned in mock; a text with a figure not in its data is replaced by the canned one), `code.result`, `finding.created`, `finding.updated`, `signoff.requested`, `signoff.resolved`, `chat.message`.
- **UI (`ui/`).** Studio's war-room front end: React + Vite + Tailwind, dark console. It lists the tools, starts a run, shows the step graph and a feed (tabs All, Agent, Code, Sign-off, Errors), the sign-off panel, findings, and a chat. It only calls relative `/api/...` paths. `ui/README.md` has its own run notes (`npm run dev` uses a fake engine API; the one-origin option and the event contract are described there).
- **`lib/`**: shared calculation code the tools call (`cpm.py`, `earned_schedule.py`, `xer.py`, `common.py`).

```
catalog/<dept>/<tool>.yaml        one entry per tool: id, name, department, signoff_by, inputs, outputs, steps, status, assumptions
tools/<dept>/<tool>/              tool.py, calc.py, prompts.md, fixtures/, tests (some tools add cross-check tests)
specs/<dept>/<tool>.md            the specs the tools are built against
engine/  models/  config/  api/   run loop, LiteLLM wrapper, models.yaml, FastAPI + SSE
lib/                              shared calculation code
ui/                               war-room UI
scripts/                          demo, smoke test, morning report, tools-table generator, coverage report
tests/                            cross-tool tests (every catalog entry runs to a terminal state in mock mode)
docs/                             changelog/, plans/, reviews/, resume.md, llm-mock.md, demo-script.md
docs/tools.md                     generated from catalog/ (purpose, inputs, steps, sign-offs, assumptions)
```

## 5. Departments and tools

The table is generated from `catalog/*/*.yaml` by `scripts/gen_tools_table.py`; a test (`tests/test_readme_tools_table.py`) fails if it drifts from the README. Status is derived from evidence by `scripts/derive_status.py` (a test fails if a YAML disagrees): `live` = a mode=`live` line whose tool_id is a catalogued tool exists in tracked `docs/evidence/live-runs.jsonl` and/or a local cost log (`var/cost-log.jsonl` or `${GROUNDWORK_DATA:-data}/cost-log.jsonl`); `engine` = the tool's code is discovered by the engine and a demo-mode run (mock model, no key, first sign-off option at each gate) reaches a terminal state or a human gate; `calc` = only `calc.py` exists or the run fails; `spec` = no tool code. `engine` does not mean a real model ever ran. The field is display-only. `GET /api/tools` returns it for every catalogued tool (read from the YAML by `engine/catalog_status.py`, which also holds the vocabulary). The dummy `demo.totals` is omitted from that list unless `GW_DEMO_TOOLS=1`; when it is included, it has no catalog entry and falls back to its own `status` attribute (default `ready`). The UI picker prints the value from `/api/tools` and shows `{n} served` from that list's length.

<!-- tools-table:start -->
| Department | Tool id | Name | Signed off by | Status |
|---|---|---|---|---|
| buyer | `buyer.po-invoice-matching` | Purchase order and invoice matching (three-way match) | Accounts payable (with the project buyer if a flag is raised) | live |
| buyer | `buyer.procurement-schedule` | Procurement schedule | Procurement lead | live |
| buyer | `buyer.quote-levelling` | Quote levelling ★ | Buyer | live |
| contracts | `contracts.change-register` | Change register | Commercial manager | live |
| contracts | `contracts.delay-claim-build-up` | Delay claim build-up | Claims lead | live |
| contracts | `contracts.notice-deadline-tracking` | Notice deadline tracking ★ | Director (or the notice signatory the owner names) | live |
| meeting-room | `meeting-room.decision-trail` | Decision trail | Director | live |
| meeting-room | `meeting-room.handover-pack` | Handover pack | Outgoing manager; incoming acknowledgement optional | live |
| meeting-room | `meeting-room.minutes-action-tracker` | Meeting-minutes action tracker ★ | Chair | live |
| planner | `planner.monthly-update-review` | Monthly programme update review | Planner | live |
| planner | `planner.programme-quality-check` | Programme quality check ★ | Planner | live |
| planner | `planner.three-week-look-ahead` | Three-week look-ahead | Site manager (planner confirms crews and materials first) | live |
| qs-office | `qs-office.budget-against-forecast` | Budget against forecast | Commercial manager (the QS prepares; the commercial manager accepts or substitutes the forecast) | live |
| qs-office | `qs-office.monthly-valuation-check` | Monthly valuation check ★ | Quantity surveyor (the QS recommends; the Engineer certifies) | live |
| qs-office | `qs-office.quantity-reconciliation` | Quantity reconciliation | Quantity surveyor | live |
| site-gate | `site-gate.daily-site-report` | Daily site report (Tagesbericht) ★ | Site manager | live |
| site-gate | `site-gate.labour-and-plant-records` | Labour and plant records (weekly register) | Site manager | live |
| site-gate | `site-gate.weekly-progress-report` | Weekly progress report (Wochenbericht) | Project manager | live |

18 tools in 6 departments (★ = the department's flagship in its catalog entry).
Specs without a catalog YAML: none.
<!-- tools-table:end -->

`docs/tools.md` is generated from the catalog YAMLs (purpose, inputs, steps, sign-offs, assumptions) by `scripts/tool_docs.py`; see it for the per-tool detail.

## 6. Screenshots

`docs/shots/` holds `overview.png` (all 18 catalogued tools served; each labelled model run from the committed live evidence) and, for three starred tools (`monthly-valuation-check`, `daily-site-report`, `minutes-action-tracker`), a Coordinator route-confirm, a waiting sign-off with the crew handover in the graph and a Coordinator chat answer, and a finished run with findings: `monthly-valuation-check-route.png`, `monthly-valuation-check.png`, `monthly-valuation-check-finished.png`, `daily-site-report-route.png`, `daily-site-report.png`, `daily-site-report-finished.png`, `minutes-action-tracker-route.png`, `minutes-action-tracker.png` and `minutes-action-tracker-finished.png`. `change-register-unverified.png` is the recorded B1 unverified case of `contracts.change-register` (figure 6, High `figure_check` finding), replayed through the real engine from the recorded drafts with no model call (`ui/fixtures/replay_unverified.py` on port 8010; open `/?run_id=`).

### 390 px

`docs/shots/390/` holds the same screens at a 390 px mobile viewport, plus every feed tab, chat, and findings with explain for `daily-site-report`, and one mock-badge shot: `overview.png`, `monthly-valuation-check-route.png`, `monthly-valuation-check.png`, `monthly-valuation-check-finished.png`, `daily-site-report-route.png`, `daily-site-report.png`, `daily-site-report-finished.png`, `minutes-action-tracker-route.png`, `minutes-action-tracker.png`, `minutes-action-tracker-finished.png`, `daily-site-report-feed-all.png`, `daily-site-report-feed-agent.png`, `daily-site-report-feed-crew.png`, `daily-site-report-feed-code.png`, `daily-site-report-feed-sign-off.png`, `daily-site-report-feed-errors.png`, `daily-site-report-chat.png`, `daily-site-report-findings.png`, `change-register-unverified.png` and `mock-badge.png`. Regenerate with `python scripts/screenshots.py --width 390` (mock mode, same stack as `sh demo.sh`, no key; the mock-badge shot opens `?fallback=no-key` on a live-to-mock 'no key' fallback, still with no key and no model call). Every image shows the footer 'Synthetic data only. Not deployed.'

## 7. Known limits

Summarised from the `ASSUMPTION` lines in the catalog YAMLs and `docs/changelog/`; each catalog entry carries its own list (roughly 5 to 18 lines each), which is the authority. No `SPEC-AMBIGUITY` lines exist in `docs/changelog/*.md`; spec ambiguities are recorded as ASSUMPTIONs in the YAMLs.

**Mock mode and wording**
- Nothing here has been run against a live model. In mock mode the agent steps return the wrapper's deterministic text, not real prose. In the minutes tracker, the demo-mode agent text is not JSON, so the step falls back to canned proposals and raises an info finding saying so (`meeting-room.minutes-action-tracker`).
- Agent steps in the QS tools return narrative text only (`qs-office.monthly-valuation-check`, `qs-office.budget-against-forecast`, `qs-office.quantity-reconciliation`); `qs-office.monthly-valuation-check` also checks that a draft contains no figure absent from its data.

**Scheduling arithmetic**
- Programme dates come from our own CPM code (`lib/cpm.py`). It is **not verified against P6** (`planner.three-week-look-ahead`, `planner.monthly-update-review`, `planner.programme-quality-check`). The look-ahead says so on every output; it needs the `dd_next` option (remaining work starts the next workday) to match the spec, maps the FNLT constraint on MS12 to the CPM kind `FB`, and keeps the lower index on equal-length paths.
- Only finish-to-start logic with zero lag is implemented (`planner.monthly-update-review`; the delay-claim programme replay also assumes finish-to-start, no lags, `contracts.delay-claim-build-up`).
- `planner.programme-quality-check`: the spec demo is taken as truth (9 of 10 checks fail). Extra checks (invalid dates, CPLI) are reported separately from the headline; resources, missed tasks and BEI are not built.
- `buyer.procurement-schedule`: calendar days, no holiday calendar; "long lead" means a chain of 84 or more calendar days, a working rule rather than a standard.

**Demo data and capacity assumptions**
- `planner.three-week-look-ahead`: crew capacity per trade is a demo assumption (the demo shows Concrete over capacity in weeks 1 and 2 against a cap of 4), and the demo schedule is derived from the Northgate Pumping Station CSVs.
- `site-gate.labour-and-plant-records`: delay hours are taken from the weekly tool's fixture, and the register's week number is the demo's. Known trades and plant are the demo's list.
- `site-gate.weekly-progress-report`: the spec's "7 items" for photos disagrees with its own list of 8; the tool counts 8. The "stale total" arithmetic flag cannot fire because totals are always recomputed.
- Demo sign-off names in the catalog are fictional placeholders and are left out of the table above.

**Inputs and scope**
- Inputs are structured or file-based fixtures (JSON/CSV; XER for the programme quality check), not live links to other systems; photo and GAEB imports are out (`buyer.po-invoice-matching`, `buyer.quote-levelling`).
- Spec "Display" steps belong to the UI and are not tool steps (`contracts.change-register`, `qs-office.*`).
- Only the notice and particulars clocks of the demo are built (`contracts.notice-deadline-tracking`), and a first awareness-confirmation gate was added to that tool because the owner's rule is fail-closed. Concurrency is always "not assessed" and disruption/overhead "not calculated" without data (`contracts.delay-claim-build-up`).
- `contracts.change-register`: figures are rounded half-up to two decimals because the spec authors no rounding rule; EUR is taken from the rates column name and never converted.

**Run behaviour**
- When `planner.monthly-update-review` was written the runner could not skip a human step, so it always stops for its planner sign-off (the contract now has conditional steps, `when`).
- The `meeting-room` tools: the handover pack treats a "closed" item with no register date as unsupported (high finding); the decision trail flags missing minutes, mail or written instruction as missing sources (`meeting-room.handover-pack`, `meeting-room.decision-trail`). The spec of `buyer.procurement-schedule` orders its look-ahead differently in text and in its demo output; the tool follows the demo output.
- A spec-internal order inconsistency was found in the minutes tracker's spec (changelog 02:26, `meeting-room.minutes-action-tracker`).

**Repo and tooling**
- `scripts/findings_coverage.py` matches findings to specs by keyword, so its report has false hits and misses; treat `docs/reviews/findings-coverage.md` as a guide.
- Two cost-log defaults exist (`var/cost-log.jsonl` in `Llm`, `${GROUNDWORK_DATA:-data}/cost-log.jsonl` in the served app).

## Credit

Engine architecture based on Peon by Salto7.
