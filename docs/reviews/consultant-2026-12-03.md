# Consultant review, 2026-12-03 (pass 3, 02:40 Berlin)

Against brief section 5, plus the live-run cost logged column. Cells are ✅ or ❌, no partial. This pass re-checks the items the CEO named as stale, then refreshes the 18-tool table against the tree on `seat/consultant/engine` after merging engine (contracts tools + `planner.monthly-update-review`). Live model was not run; no API key was read.

Requested re-checks:

- **planner.programme-quality-check** (tool.py and prompts landed at 074f575, now on this tree): `tool.py` and `prompts.md` present. `uv run pytest -q tools/planner/programme-quality-check` — 17 passed. No model call in `calc.py`.
- **planner.monthly-update-review** (built by Change and Claims Management; Platform merged it to engine as 5978232 from aebeda3): now on this tree. YAML `spec: specs/planner/monthly-update-review.md`, `calc.py`, tests, `tool.py`, `prompts.md`. `uv run pytest -q tools/planner/monthly-update-review` — 14 passed. No model call in `calc.py`. Uses `lib/cpm.py` and `lib/earned_schedule.py`.
- **Procurement spec cross-check tests:** 15 files on `seat/procurement/engine` (17bc0de), covering the other departments' tools (not the buyer tools themselves). `uv run pytest -q` on those files in an archive of that branch — 68 passed. A subset of 6 files is already on this tree; `uv run pytest -q` on that subset — 33 passed.
- **lib/earned_schedule.py** (ported by site-reporting, a7a81a0; now on engine): every figure comes from code (`earned_schedule`, `pv`, activity weights in `lib/earned_schedule.py`). `uv run pytest -q lib/test_earned_schedule.py` — 10 passed. No model or HTTP call in the module or its tests. Pass 3 also rewrote line 1 of the docstring (neutral wording; see 653aab6).

Live-run cost logged remains ❌ for every tool: no `var/cost-log.jsonl` on disk; `var/` is gitignored; total live spend in repo/logs USD 0.00, within the USD 5 cap.

| Tool | Catalog YAML (signoff_by, steps, spec key) | spec link is specs/<dept>/<tool>.md | calc.py + tests present | No model call in calc.py (rg) | tool.py + prompts.md | Live-run cost logged |
|---|---|---|---|---|---|---|
| planner.monthly-update-review | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| planner.programme-quality-check ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| planner.three-week-look-ahead | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.decision-trail | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.handover-pack | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.minutes-action-tracker ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| qs-office.monthly-valuation-check ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| qs-office.budget-against-forecast | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| qs-office.quantity-reconciliation | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| buyer.quote-levelling ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| buyer.procurement-schedule | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| buyer.po-invoice-matching | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.change-register | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.notice-deadline-tracking ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.delay-claim-build-up | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.daily-site-report ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.weekly-progress-report | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.labour-and-plant-records | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |

Presence on this tree after the engine merge that added contracts + monthly-update-review, plus this seat's catalog/meeting-room spec-link fix. Pytest evidence above is for the named re-checks, not a full 18-tool suite in this pass.

## pytest tails (pass 3)

### lib/test_earned_schedule.py
```
..........                                                               [100%]
```
10 passed.

### tools/planner/programme-quality-check
```
.................                                                        [100%]
```
17 passed.

### tools/planner/monthly-update-review
```
..............                                                           [100%]
```
14 passed.

### Procurement cross-checks on seat/procurement/engine (17bc0de), all 15 test_spec_crosscheck_*.py
```
....................................................................     [100%]
```
68 passed.

### Cross-check subset already on this tree (6 files)
```
.................................                                        [100%]
```
33 passed.

---

# Consultant review, 2026-12-03 (pass 2, 02:22 Berlin)

Against brief section 5, plus the 02:17 column **live-run cost logged**. Cells are ✅ or ❌, no partial. Source: `git archive` of each seat's current tip, then `uv run pytest -q tools/<dept>` (info-search also ran `tools/planner` because `three-week-look-ahead` currently lives on that branch). Live model was not run; no API key was read.

Tips at archive time: change-claims c5407aa, info-search 2c24088, procurement a8f743f, programme 271b681, quantities-cost 8d6f20d, site-reporting e9c63dc.

| Tool | Catalog YAML (signoff_by, steps, spec key) | spec link is specs/<dept>/<tool>.md | calc.py + tests pass (pytest) | No model call in calc.py (rg) | tool.py + prompts.md | Live-run cost logged |
|---|---|---|---|---|---|---|
| planner.monthly-update-review | ❌ | ❌ | ❌ | ❌ | ❌ | ❌ |
| planner.programme-quality-check ★ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ |
| planner.three-week-look-ahead | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.decision-trail | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.handover-pack | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| meeting-room.minutes-action-tracker ★ | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| qs-office.monthly-valuation-check ★ | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| qs-office.budget-against-forecast | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| qs-office.quantity-reconciliation | ✅ | ❌ | ✅ | ✅ | ✅ | ❌ |
| buyer.quote-levelling ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| buyer.procurement-schedule | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| buyer.po-invoice-matching | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.change-register | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.notice-deadline-tracking ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| contracts.delay-claim-build-up | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.daily-site-report ★ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.weekly-progress-report | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| site-gate.labour-and-plant-records | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |

Notes:

- `planner.three-week-look-ahead` and the three meeting-room tools: YAML is on seat info-search; the spec *link* is still the old private-repo PR URL until the patches in `/workspace/groundwork/consultant/engine/patches/` are applied. Same for the three qs-office tools on seat quantities-cost (spec value is still a private-repo PR/branch pointer).
- `planner.programme-quality-check` has YAML + calc + passing tests on seat programme; no `tool.py` or `prompts.md` yet. `planner.monthly-update-review` is still missing.
- **Live-run cost logged** is ❌ for every tool. Evidence: `ls var/cost-log.jsonl` — path does not exist; `var/` is gitignored (Platform 49c806f); that commit says `live-demo` was not run; seat changelog notes of USD 0.00 are mock/demo runs. No `cost-log*` file is in any worktree. Total live spend recorded in the repo and logs: **USD 0.00**, which is within the USD 5 night cap. Consultant did not run a live model and did not read any API key.

## Evidence (pass 2)

- planner.monthly-update-review: missing on every seat branch
- planner.programme-quality-check: home=programme yaml=yes spec-link=specs/planner/programme-quality-check.md calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=no prompts.md=no
- planner.three-week-look-ahead: home=info-search yaml=yes spec-link=old private-repo PR URL (patch written) calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes
- meeting-room.decision-trail / handover-pack / minutes-action-tracker: home=info-search yaml=yes spec-link=old private-repo PR URL (patches written) calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes
- qs-office.*: home=quantities-cost yaml=yes spec-link=old private-repo PR/branch pointer (patches written) calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes
- buyer.*: home=procurement yaml=yes spec-link=specs/buyer/<tool>.md calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes
- contracts.*: home=change-claims (includes 5a801a2 calc/tests, later tool.py/prompts) yaml=yes spec-link=specs/contracts/<tool>.md calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes
- site-gate.*: home=site-reporting yaml=yes spec-link=specs/site-gate/<tool>.md calc=yes tests=yes pytest=pass calc-no-llm=yes tool.py=yes prompts.md=yes

## pytest tails (pass 2)

### seat/change-claims/engine (`uv run pytest -q tools/contracts`)
```
............................                                             [100%]
```
28 passed.

### seat/info-search/engine (`uv run pytest -q tools/meeting-room tools/planner`)
```
.....................................................                    [100%]
```
53 passed.

### seat/procurement/engine (`uv run pytest -q tools/buyer`)
```
......................................                                   [100%]
```
38 passed.

### seat/programme/engine (`uv run pytest -q tools/planner`)
```
.........                                                                [100%]
```
9 passed.

### seat/quantities-cost/engine (`uv run pytest -q tools/qs-office`)
```
......................................................                   [100%]
```
54 passed.

### seat/site-reporting/engine (`uv run pytest -q tools/site-gate`)
```
........................                                                 [100%]
```
24 passed.

---

# Previous: pass 1

# Consultant review, 2026-12-03 (pass 1, 2026-12-03 02:15 Berlin)

Against brief section 5. Cells are ✅ or ❌, no partial. Evidence below the tables. Source: each seat branch exported with `git archive seat/<seat>/engine` and tested in isolation (`uv run pytest -q tools/<dept>`). Live model run column is ❌ for all (no key on the box per engine.md).

| Tool | Catalog YAML matches spec shape (signoff_by, steps, spec link) | calc.py + tests pass (pytest) | No model call in calc.py (rg) | tool.py + prompts.md (steps, sign-off) | Live run |
|---|---|---|---|---|---|
| planner.monthly-update-review | ❌ | ❌ | ❌ | ❌ | ❌ |
| planner.programme-quality-check ★ | ❌ | ❌ | ❌ | ❌ | ❌ |
| planner.three-week-look-ahead | ❌ | ❌ | ❌ | ❌ | ❌ |
| meeting-room.decision-trail | ✅ | ✅ | ✅ | ❌ | ❌ |
| meeting-room.handover-pack | ✅ | ✅ | ✅ | ❌ | ❌ |
| meeting-room.minutes-action-tracker ★ | ✅ | ✅ | ✅ | ❌ | ❌ |
| qs-office.monthly-valuation-check ★ | ✅ | ✅ | ✅ | ❌ | ❌ |
| qs-office.budget-against-forecast | ✅ | ✅ | ✅ | ❌ | ❌ |
| qs-office.quantity-reconciliation | ✅ | ✅ | ✅ | ❌ | ❌ |
| buyer.quote-levelling ★ | ✅ | ✅ | ✅ | ❌ | ❌ |
| buyer.procurement-schedule | ✅ | ✅ | ✅ | ❌ | ❌ |
| buyer.po-invoice-matching | ✅ | ✅ | ✅ | ❌ | ❌ |
| contracts.change-register | ✅ | ❌ | ❌ | ❌ | ❌ |
| contracts.notice-deadline-tracking ★ | ✅ | ❌ | ❌ | ❌ | ❌ |
| contracts.delay-claim-build-up | ✅ | ❌ | ❌ | ❌ | ❌ |
| site-gate.daily-site-report ★ | ✅ | ✅ | ✅ | ❌ | ❌ |
| site-gate.weekly-progress-report | ✅ | ✅ | ✅ | ❌ | ❌ |
| site-gate.labour-and-plant-records | ✅ | ✅ | ✅ | ❌ | ❌ |

Note: first column of ✅ means YAML exists with signoff_by, steps and spec keys; matching every step against the spec table is a manual check not yet done (planned for pass 2).

## Evidence
- planner.monthly-update-review: yaml=False calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=False step-kinds=n/a
- planner.programme-quality-check: yaml=False calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=False step-kinds=n/a
- planner.three-week-look-ahead: yaml=False calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=False step-kinds=n/a
- meeting-room.decision-trail: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- meeting-room.handover-pack: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- meeting-room.minutes-action-tracker: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- qs-office.monthly-valuation-check: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- qs-office.budget-against-forecast: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- qs-office.quantity-reconciliation: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- buyer.quote-levelling: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- buyer.procurement-schedule: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- buyer.po-invoice-matching: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- contracts.change-register: yaml=True calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodecsvdatefilesfindingshumanjsontabletext
- contracts.notice-deadline-tracking: yaml=True calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodecsvdatefilesfindingshumanjsontabletext
- contracts.delay-claim-build-up: yaml=True calc.py=False test_files=False dept-pytest-pass=False calc-no-llm-call=False tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodecsvdatefindingshumanjsonpacktabletext
- site-gate.daily-site-report: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- site-gate.weekly-progress-report: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman
- site-gate.labour-and-plant-records: yaml=True calc.py=True test_files=True dept-pytest-pass=True calc-no-llm-call=True tool.py=False prompts.md=False yaml-has-signoff/steps/spec=True step-kinds=agentcodehuman

## pytest tails (per seat branch)

### seat/programme/engine
```
error: Failed to spawn: pytest
  cause: No such file or directory (os error 2)
```

### seat/info-search/engine
```
Using CPython 3.12.16
Creating virtual environment at: .venv
Installed 69 packages in 521ms
.............................                                            [100%]
```

### seat/quantities-cost/engine
```
Using CPython 3.12.16
Creating virtual environment at: .venv
Installed 69 packages in 490ms
................................                                         [100%]
```

### seat/procurement/engine
```
Using CPython 3.12.16
Creating virtual environment at: .venv
Installed 69 packages in 546ms
.......................                                                  [100%]
```

### seat/change-claims/engine
```
Using CPython 3.12.16
Creating virtual environment at: .venv
Installed 69 packages in 509ms

```

### seat/site-reporting/engine
```
Using CPython 3.12.16
Creating virtual environment at: .venv
Installed 69 packages in 683ms
................                                                         [100%]
```
