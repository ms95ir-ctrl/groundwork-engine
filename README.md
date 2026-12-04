# Groundwork engine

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

Needs `uv` (Python 3.12, pinned in `.python-version`). No API key, no network, nothing is served beyond your own machine.

```
sh demo.sh             # the demo
make demo              # the same thing (the Makefile target just runs ./demo.sh)
```

`make` is not installed on every machine (it is not on the box this was built on); `sh demo.sh` does not need it.

What `demo.sh` does, in order:

1. Removes `OPENROUTER_API_KEY` and `GW_LIVE` from the environment, sets `GW_MOCK=1` and `GW_MOCK_STEP_MS=0` (override the delay with `GW_MOCK_STEP_MS`), and never reads `.env`. Mock mode is forced: no provider is called.
2. Runs `scripts/demo.py` once: the dummy tool end to end, printing a summary.
3. Runs `scripts/build_ui.sh`: if `ui/dist` is missing and `npm` is installed, it runs `npm ci && npm run build` in `ui/`; if that is not possible it prints one line and the demo serves the API only.
4. Serves the app with uvicorn on `http://127.0.0.1:${PORT:-8000}` (default port 8000, bound to 127.0.0.1 only). If `ui/dist` exists, the API app serves it at `/`; the API is under `/api/`.

**Live mode (a real model).** Put `OPENROUTER_API_KEY=...` in `.env` (git-ignored; `.env.example` shows the names) and set `GW_LIVE=1` in `.env` or the environment, then `make run`. `make run` sources `.env` and runs `uvicorn api.app:app --port 8000`. Without `GW_LIVE=1` the wrapper stays in mock mode even if a key is present; `GW_MOCK=1` forces mock even with both. The key is read from the environment at call time only. The checked-in tests and the demo run in mock mode only.

**Tests and smoke test.**

```
.venv/bin/pytest -o addopts=""     # whole suite, mock mode, no key
sh scripts/demo_smoke.sh           # starts demo.sh on a free port, checks /api/health, /api/tools, starts a run and
                                   # reads the SSE stream to the first sign-off, then stops the server and checks no process is left
```

`scripts/morning_raw.py` prints one raw status report (recent engine commits, the pytest tail, the demo's first lines, open pull requests via `gh`, the status table if `scripts/status_table.py` exists, and the cost-log total). It reports a failing command as a failure; for instance `gh` not being logged in is shown as an error, not as zero pull requests.

## 4. Architecture

- **`engine/contract.py`**: the tool contract: `Tool`, `Step`, `SignOff`, `Finding`, `RunContext`, `Answer`. Step kinds `code | agent | human`; severities `info | low | medium | high`; sign-off outcomes as in section 2. A `Step` can carry `when(ctx)`; when it returns False the step is skipped.
- **`engine/runner.py`**: `Engine(Store, Llm, tools)` with `start`, `execute`, `resume`, `chat`, `set_finding` and `detail`. It runs steps in order, pauses at a human step, and resumes by re-calling that step with the answer. Terminal statuses: `done`, `ended`, `rejected`, and `failed` if a step raises. `engine/registry.py` discovers tools: every `tools/<dept>/<tool>/tool.py` that defines a `Tool` subclass with an `id`.
- **Model calls (`models/llm.py`, `config/models.yaml`).** LiteLLM wrapper. Mock mode (the default) still goes through `litellm.completion(mock_response=...)` and returns a deterministic text built only from the data given, at USD 0 (`docs/llm-mock.md`). Models per department are in `config/models.yaml` (OpenRouter ids, used in live mode only). **Cost cap: USD 10.00 total for the whole run** (all tools, all days; owner brief 4 Dec). Spend is the live `usd` in tracked `docs/evidence/live-runs.jsonl` plus the local cost log, a line in both counted once, re-read before every live call (a fresh process or clone cannot reset it); once it is reached calls fall back to mock. Optional per-phase stop on top: `GW_PHASE=<name>` tags cost-log lines and `GW_PHASE_CAP_USD=<usd>` stops live calls for that phase (e.g. `GW_PHASE=B1 GW_PHASE_CAP_USD=2`). **Cost log:** one JSON line per call, with the fields `tool_id`, `mode`, `department`, `model`, `prompt`, `prompt_tokens`, `completion_tokens`, `tokens`, `usd`, `night`, `ts` and, when `GW_PHASE` is set, `phase` (older lines used `cost_usd` instead of `usd`). `Llm` writes to `var/cost-log.jsonl` by default; the served app (`api/app.py`) passes `${GROUNDWORK_DATA:-data}/cost-log.jsonl`. `var/` and `data/` are git-ignored.
- **Storage.** SQLite via `engine/store.py` (tables: runs, steps, findings, signoffs, events). The served app uses `${GROUNDWORK_DATA:-data}/engine.db`.
- **API (`api/app.py`, FastAPI).** `GET /api/health`, `GET /api/tools`, `GET /api/cost`, `GET /api/runs`, `GET /api/runs/:id`, `POST /api/runs`, `POST /api/runs/:id/signoff`, `POST /api/runs/:id/chat`, `PATCH /api/runs/:id/findings/:fid`.
- **Live events (SSE).** `GET /api/runs/:id/events`. The SSE `event:` is the type and `id:` the sequence number; events are stored in SQLite and replay from `Last-Event-ID`. The stream ends after `run.finished` or `run.failed`, or when the client disconnects. Event names: `run.started`, `run.waiting`, `run.finished`, `run.failed`, `node.status`, `step.started`, `step.finished`, `step.failed`, `agent.message`, `code.result`, `finding.created`, `finding.updated`, `signoff.requested`, `signoff.resolved`, `chat.message`.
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
| buyer | `buyer.po-invoice-matching` | Purchase order and invoice matching (three-way match) | Accounts payable (with the project buyer if a flag is raised) | engine |
| buyer | `buyer.procurement-schedule` | Procurement schedule | Procurement lead | engine |
| buyer | `buyer.quote-levelling` | Quote levelling ★ | Buyer | engine |
| contracts | `contracts.change-register` | Change register | Commercial manager | engine |
| contracts | `contracts.delay-claim-build-up` | Delay claim build-up | Claims lead | engine |
| contracts | `contracts.notice-deadline-tracking` | Notice deadline tracking ★ | Director (or the notice signatory the owner names) | engine |
| meeting-room | `meeting-room.decision-trail` | Decision trail | Director | engine |
| meeting-room | `meeting-room.handover-pack` | Handover pack | Outgoing manager; incoming acknowledgement optional | engine |
| meeting-room | `meeting-room.minutes-action-tracker` | Meeting-minutes action tracker ★ | Chair | engine |
| planner | `planner.monthly-update-review` | Monthly programme update review | Planner | engine |
| planner | `planner.programme-quality-check` | Programme quality check ★ | Planner | live |
| planner | `planner.three-week-look-ahead` | Three-week look-ahead | Site manager (planner confirms crews and materials first) | engine |
| qs-office | `qs-office.budget-against-forecast` | Budget against forecast | Commercial manager (the QS prepares; the commercial manager accepts or substitutes the forecast) | engine |
| qs-office | `qs-office.monthly-valuation-check` | Monthly valuation check ★ | Quantity surveyor (the QS recommends; the Engineer certifies) | engine |
| qs-office | `qs-office.quantity-reconciliation` | Quantity reconciliation | Quantity surveyor | engine |
| site-gate | `site-gate.daily-site-report` | Daily site report (Tagesbericht) ★ | Site manager | engine |
| site-gate | `site-gate.labour-and-plant-records` | Labour and plant records (weekly register) | Site manager | engine |
| site-gate | `site-gate.weekly-progress-report` | Weekly progress report (Wochenbericht) | Project manager | engine |

18 tools in 6 departments (★ = the department's flagship in its catalog entry).
Specs without a catalog YAML: none.
<!-- tools-table:end -->

`docs/tools.md` is generated from the catalog YAMLs (purpose, inputs, steps, sign-offs, assumptions) by `scripts/tool_docs.py`; see it for the per-tool detail.

## 6. Screenshots

`docs/shots/` holds `overview.png` (all 18 catalogued tools served) and, for three starred tools, a waiting sign-off and a finished run with findings: `minutes-action-tracker.png`, `minutes-action-tracker-finished.png`, `monthly-valuation-check.png`, `monthly-valuation-check-finished.png`, `daily-site-report.png` and `daily-site-report-finished.png`. Studio's screenshots (real API, mock mode, synthetic data) are in `ui/docs/shots/`: `real-1-picker-1440.png`, `real-1-picker-390.png`, `real-2-signoff-waiting-1440.png`, `real-2-signoff-waiting-390.png`, `real-3-finished-findings-1440.png`, `real-3-finished-findings-390.png`, `real-4-errors-tab-1440.png`, `real-4-errors-tab-390.png` (picker, sign-off waiting, finished with findings, Errors tab; 1440 and 390 px wide). They were taken when only `demo.totals` was served.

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
