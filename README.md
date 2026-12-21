# Groundwork

**An AI project team for construction project controls.** You give a project manager a request in plain words, such as *"Review this schedule and assess the delay to completion"*. The manager turns it into a plan, and specialist agents (planning, quantity surveying, site records, procurement, contracts, meetings) carry it out with 18 purpose-built tools. Each step is explained as it happens, and the run asks you the questions a real team would ask. Nothing is final until a person signs it off.

Groundwork is an independent prototype. It runs on your own machine, on **synthetic data only**: the three projects, their companies and their people are fictional, built from public cost benchmarks, contract rules and typical programmes.

![Groundwork: a run in progress on the stormwater project, with the organigram on the left and the display window on the right](ui/docs/shots/5-question-1440.png)

## The rule: code calculates, the agent drafts, a person signs off

- **Every figure and date comes from ordinary code**, never from a language model: valuations, critical paths, notice deadlines, quote comparisons.
- **The agents explain and draft.** They may only quote the numbers they are given, and code checks the drafts for figures that are not in their data.
- **People decide.** Each tool ends with a sign-off by the role that would sign it in practice (planner, quantity surveyor, commercial manager and so on). During a run, questions wait 30 seconds and then take the recommended answer, so a run never stalls.
- **No model is needed.** The demo runs without an API key; the explanations and questions come from code templates. A language model is optional and only polishes the wording.

## How a run works

1. **Pick a project.** Hover over it to see its facts, objectives and what its data contains.
2. **Write a request**, or pick one of 17 example requests an engineer is typically given.
3. **The project manager makes a plan**: which agents, which tools, in what order, and what each tool passes on to the next.
4. **Drag the agents onto the job.** The organigram shows who is working, who is waiting and who is asking you something.
5. **Follow the display window**: plain explanations for an engineer, findings, and the questions with their recommended answers.
6. **Sign off**, or send the result back with a note.

| The start screen | Sign-off at the end of a run |
|---|---|
| ![Start screen with three projects, three project managers and six agents](ui/docs/shots/1-start-1440.png) | ![Final sign-off listing the answers the team took](ui/docs/shots/7-final-signoff-1440.png) |

## Install and run

Tested on Linux. macOS should work the same way; on Windows use WSL.

**1. Install the two prerequisites (once).**

- **uv**, which fetches the right Python version and every package by itself:
  ```
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
  Then open a new terminal so `uv` is found.
- **Node.js 20.19 or newer** (with npm), to build the web screen once: from [nodejs.org](https://nodejs.org/) or your system's package manager.

**2. Get the code and start the demo.**

```
git clone https://github.com/ms95ir-ctrl/groundwork-engine.git
cd groundwork-engine
sh demo.sh
```

The first start takes a minute or two: it downloads Python and the packages and builds the screen. Later starts take seconds.

**3. Open http://127.0.0.1:8000 in your browser.** Pick a project and try an example request. Stop the demo with `Ctrl+C`.

Good to know:

- If port 8000 is taken: `PORT=8080 sh demo.sh`.
- The demo only listens on your own machine (127.0.0.1), needs no key and never calls an AI provider.
- Run the tests with `uv run pytest -q`.
- **Optional, with a real language model:** copy `.env.example` to `.env`, add an `OPENROUTER_API_KEY` and set `GW_LIVE=1`, then run `make run`. A spending cap in `models/llm.py` stops paid calls once it is reached, after which the demo carries on without the model.

## The three projects

| Sector | Project | Contract | Stage |
|---|---|---|---|
| Infrastructure | Nordtor Stormwater Upgrade: retention tank, storm sewers, flow-control chamber | Unit-price contract (VOB/B) | Construction |
| Building | Lindenhof Office Building | General contractor, unit prices | Fit-out |
| High-tech | Mainfeld Data Centre FRA-M1 | Unit prices and lump sums | Shell and core |

Each project has enough consistent data for all 18 tools to give sensible results, plus a few deliberately planted problems for the tools to find. Sources for every benchmark are listed in [`projects/SOURCES.md`](projects/SOURCES.md).

## The 18 tools

Each department's agent uses its own tools. `live` in the last column means the tool has also been run against a real language model at least once; per-tool inputs, steps and sign-offs are in [`docs/tools.md`](docs/tools.md).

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

## How it is built

| Folder | What is in it |
|---|---|
| `engine/` | The run loop: plans, steps, findings, sign-offs; storage in SQLite |
| `tools/`, `catalog/`, `specs/` | The 18 tools (calculation code, prompts, tests), their catalog entries and the specs they were built against |
| `lib/` | Shared calculation code: critical path, earned schedule, schedule import |
| `projects/` | The three synthetic projects and the public sources behind them |
| `config/` | The team (project managers and agents), example requests, model settings |
| `api/` | Web API (FastAPI) with a live event stream for the screen |
| `ui/` | The screen (React) |
| `models/` | The single gateway to language models, with the mock mode and the spending cap |

Python 3.12, FastAPI, SQLite, React. Every model call goes through one wrapper (LiteLLM), so the language model provider can be swapped. The detailed engine reference (tool contract, API, events) is in [`docs/engine-reference.md`](docs/engine-reference.md).

## Limits

- **Synthetic data only.** Inputs are files (JSON, CSV, a P6 schedule export), not live links to project systems.
- **Scheduling arithmetic is our own** critical-path code, not verified against Primavera P6, and handles finish-to-start links without lags only.
- **A prototype, not a product:** no logins, no user management, not deployed anywhere.
- Each tool's assumptions are listed in its catalog entry (`catalog/<department>/<tool>.yaml`).

## Credit

Engine architecture based on Peon by Salto7.
