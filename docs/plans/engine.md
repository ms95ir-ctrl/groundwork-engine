# Plan: the Groundwork engine (overnight 3 Dec 2026)

Source: owner brief of 3 Dec 2026 (approved, no go needed). Written by the CEO seat at 02:15 Europe/Berlin.

## Where the work lives
- Repo on the shared box: `/workspace/groundwork-engine`, branch `engine`, created with `git init -b engine` (an orphan, with no history from `main` or any seat branch, so rule 1 holds by construction).
- GitHub: the box has no GitHub write access (`gh` not logged in, no git credentials, the GitHub connector has no file-push tool). The `engine` branch therefore stays local tonight. Pushing it to `ms95ir-ctrl/groundwork` (or a new clean repo) is morning decision 1 for the owner. Nobody adds a remote.
- Each seat works in its own git worktree off `engine`:
  `git -C /workspace/groundwork-engine worktree add /workspace/engine-wt/<seat> -b seat/<seat>/engine engine`
  Commit there at least every 45 minutes. **Platform is the integrator**: it merges seat branches into `engine` when that seat's tests pass (`pytest -q`). No one else commits directly on `engine` except the CEO's changelog checkpoints and `docs/plans/`.
- Specs and JS sources come from GitHub read-only: specs from PRs #55 to #72 (each seat's own branch `seat/<seat>/workflow-0N-...`), JS from `main` (`lib/xer`, `lib/cpm`, `lib/update`, `lib/checks`, `02-tools/core.js`). Read them with your GitHub connector. Local copies of 6 specs: `/workspace/workflows/`.

## Seats and departments
| Department (id) | Seat | Tools (★ = demo-first, phase 2) |
|---|---|---|
| Planner (`planner`) | Programme Review and Update | monthly-update-review (#67), programme-quality-check ★ (#68), three-week-look-ahead (#69) |
| Meeting room / Project information (`meeting-room`) | Project Information Search | decision-trail (#56), handover-pack (#57), minutes-action-tracker ★ (#55) |
| QS office (`qs-office`) | Quantities and Cost Tracking | monthly-valuation-check ★ (#72), budget-against-forecast (#71), quantity-reconciliation (#70) |
| Buyer (`buyer`) | Procurement and Quote Comparison | quote-levelling ★ (#58), procurement-schedule (#59), po-invoice-matching (#60) |
| Contracts (`contracts`) | Change and Claims Management | change-register (#61), notice-deadline-tracking ★ (#62), delay-claim-build-up (#63) |
| Site gate (`site-gate`) | Daily Site Reporting | daily-site-report ★ (#65), weekly-progress-report (#66), labour-and-plant-records (#64) |

Tool ids: `<dept>.<tool>` e.g. `planner.programme-quality-check`. Paths: `tools/<dept>/<tool>/`, `catalog/<dept>/<tool>.yaml`, `specs/<dept>/<tool>.md`.

| Seat | First (no dependency) | Then |
|---|---|---|
| Platform | `engine/contract.py` (exact names from brief 8.1) committed to `engine` within hour 1; skeleton, pyproject, LiteLLM wrapper with mock mode, run loop, SQLite, sign-off wait/resume, SSE, `make demo` | port `lib/` + `core.js` with tests; FastAPI routes; integrate seat branches |
| Studio | `ui/` React+Vite+Tailwind war room against a fake SSE event stream it writes from the contract | wire to Platform API |
| 6 field seats | for all 3 tools: catalog YAML, then `calc.py`, then pytest reproducing the spec's demo numbers exactly | `tool.py`, `prompts.md`, sign-off contents; ★ tool end to end in demo mode |
| AI Consultant | name scan of all 18 specs and every file entering `engine` (patterns: `/workspace/groundwork/private/redact-patterns.txt`, never copy that file into the repo) | README draft with Peon credit, demo script, review PRs against brief section 5 |
| CEO | hourly checkpoint in `docs/changelog/2026-12-03.md`, reassign idle seats | `docs/changelog/2026-12-03-MORNING.md` |

## Rules (from brief section 1 and 8.2)
- No real names: a name-scan hit is replaced by a fictional name and its location (not the name) logged in the changelog.
- Synthetic data only. Code calculates, the agent drafts, a person signs off. A model never produces a figure or date.
- No push to GitHub, no deploy, nothing public, don't touch the 73 old PRs.
- Blocked: one line in `docs/changelog/2026-12-03.md`, take the next task. Unclear spec: `ASSUMPTION:` in the tool YAML.
- Changelog lines: `HH:MM <seat>: <what>` appended, never edited.
- Model budget: USD 5 total for the night for live runs, logged by LiteLLM. No model API key exists on the box at 02:15; until one appears in `.env`, everything runs in demo (mock) mode and the "live run" column stays ❌.
- Finished your list: ask the CEO. Spare queue: help the Platform port, tests for another seat's tool, more findings rules, Studio polish.

## Notes / disagreements
- Brief says Python 3.12; the box has 3.13. Platform pins 3.12 via `uv` if available, otherwise records 3.13 as an ASSUMPTION.
