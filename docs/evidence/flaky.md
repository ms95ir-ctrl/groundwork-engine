# Flaky tests, T1 (Platform) - 5 Dec 2026

Researched/measured on a local box, synthetic data only, no model calls (`OPENROUTER_API_KEY`, `GW_LIVE`, `GW_PHASE`, `GW_PHASE_CAP_USD`, `GW_MOCK` unset for every run). Times Europe/Berlin. QS's own notes: `docs/evidence/flaky-qs.md`.

## Commands

Dev dependency: `pytest-randomly>=3.15` added to the `dev` dependency group in `pyproject.toml` (next to `pytest>=8`); `uv lock` added it to `uv.lock` (locked 5.1.0) with no other change; `uv sync --frozen` installs it; the suite still collects 1608 tests.

Each run is one full suite (`testpaths` in pyproject), random order, explicit seed and hash seed, both generated per run and logged:

```
unset OPENROUTER_API_KEY GW_LIVE GW_PHASE GW_PHASE_CAP_USD GW_MOCK
PYTHONHASHSEED=<hs> .venv/bin/pytest -q -p no:cacheprovider -p randomly --randomly-seed=<seed>
```

Two worktrees of the same commit ran 16 runs each, one after the other within a worktree (no shared files or ports).

## Before the fix (tip 90b8697, plus the pytest-randomly dependency only)

4 full runs were made before the plan changed (default tests at that time: 1584). 3 of 4 failed; **no run failed in `engine/test_chat_c2.py`**, so no event timestamp is available for the seconds-04 question: all 3 failing runs failed in `lib/test_checks.py`, which does not use event timestamps. The C2 test did not fail in 40 extra random-order runs of its own file (seeds 1-40, random hash seeds), consistent with QS's clock cause (1 in about 60 per timestamp).

| Run | seed | PYTHONHASHSEED | Failures |
|---|---|---|---|
| 1 | 399931225 | 448288207 | `lib/test_checks.py::test_propose_compute_build_match_js[run.js critical path test: connected path, cpt_days 50]` |
| 2 | 169088537 | 96431566 | none (1584 passed) |
| 3 | 492539222 | 498858646 | `test_critical_path_test_passes_on_connected_path`; `test_propose_compute_build_match_js[run.js critical path test: ...]` |
| 4 | 527022235 | 497716682 | the same two |

Failure output (run 1):

```
lib/test_checks.py:21: assert same(encode(got), case["cpt"]["expected"]) is None
AssertionError: "$: keys differ: only-left [] only-right ['threshold', 'unit']"
  got {'id': 'critical_path_test', 'status': 'fail', 'value': None, ...}  expected {'status': 'pass', 'value': 50, ...}
```

Reproduced in the file alone: `pytest -p no:cacheprovider -p randomly --randomly-seed=399931225 lib/test_checks.py` -> 1 failed, 6 passed (also seeds 2-8: 5 of 7 failed).

## Second cause found (Platform): shared golden fixture mutated by a test

`lib/_golden.py::revive_model` returned the module-level `CASES` dict itself. `lib/test_checks.py::test_critical_path_test_reports_a_run_error` rewrites `m["rels"]` and each activity's `preds`/`succs` in place (it builds an A<->B loop). Any test of the same case that ran afterwards saw a looped model, `critical_path_test` returned `fail` ("loop_in_logic") and the assertion above failed. Only order-dependent, so default order was green.

Fix (code, no test expectation changed): `revive_model` works on `copy.deepcopy(m)`.
Reproducing tests, fixed order, failed before the fix (2 failed) and pass after: `lib/test_golden_isolation.py::test_revive_model_returns_a_copy_that_can_be_mutated_without_touching_the_fixture` and `::test_a_looped_model_in_one_test_does_not_break_the_next_revive_of_the_same_case`.

## Cause of the test_chat_c2 flake (QS, commit 3a64d5a)

`engine/test_chat_c2.py::test_chat_c2_money_needs_money_not_a_count` failed intermittently because of the clock, not test order: `lib/common._ISO` stopped at the date, so an event `ts` like `2026-12-05T06:21:04.489Z` left `:21` and `:04` as NUMBER 21 and 4; a source NUMBER equal in value supports MONEY, so "EUR 4" passed whenever a timestamp minute or second was 04. Fix: `_ISO` consumes an optional time and zone and stores the date only. Cause, fix and the hash-seed ruling-out are in `docs/evidence/flaky-qs.md` (QS 3a64d5a, on engine 3c979f9). Reproducing test: `lib/test_figure_kinds.py::test_iso_datetime_clock_parts_are_not_numbers` (failed before, passes after). Platform ran the tests below on a tree that contains this fix.

## After the fix (commit 36a1b10 = engine 3c979f9 + pytest-randomly + revive_model fix)

32 full random-order runs, 32 passed, 0 failed, each 1608 passed, 55 warnings (the warnings are the existing catalog `summary`/`line` used-as-purpose deprecation notices). Before running these, 12 runs on the same changes at c4236da (engine 90b8697) were also all green (1586 passed) and then stopped at plan change; they are not counted.

| Run | -p randomly seed | PYTHONHASHSEED | Result |
|---|---|---|---|
| 1 | 577335332 | 858125912 | rc=0, 1608 passed |
| 2 | 39100463 | 539133979 | rc=0, 1608 passed |
| 3 | 173730614 | 36204923 | rc=0, 1608 passed |
| 4 | 659433135 | 850235778 | rc=0, 1608 passed |
| 5 | 273292797 | 1022280484 | rc=0, 1608 passed |
| 6 | 565081147 | 21354302 | rc=0, 1608 passed |
| 7 | 739570311 | 277892962 | rc=0, 1608 passed |
| 8 | 184545233 | 585209609 | rc=0, 1608 passed |
| 9 | 1015157669 | 476504135 | rc=0, 1608 passed |
| 10 | 553419844 | 413641634 | rc=0, 1608 passed |
| 11 | 263072585 | 135216776 | rc=0, 1608 passed |
| 12 | 75459581 | 675459175 | rc=0, 1608 passed |
| 13 | 840976017 | 514769399 | rc=0, 1608 passed |
| 14 | 1002895710 | 410805484 | rc=0, 1608 passed |
| 15 | 473793236 | 251936106 | rc=0, 1608 passed |
| 16 | 170961001 | 147333152 | rc=0, 1608 passed |
| 17 | 511927633 | 990454693 | rc=0, 1608 passed |
| 18 | 908387149 | 820500621 | rc=0, 1608 passed |
| 19 | 98733532 | 482362120 | rc=0, 1608 passed |
| 20 | 314679489 | 828421978 | rc=0, 1608 passed |
| 21 | 19682162 | 481275344 | rc=0, 1608 passed |
| 22 | 3616270 | 443839420 | rc=0, 1608 passed |
| 23 | 322972761 | 385316957 | rc=0, 1608 passed |
| 24 | 431611621 | 1044674270 | rc=0, 1608 passed |
| 25 | 897090737 | 2346618 | rc=0, 1608 passed |
| 26 | 792719185 | 733621045 | rc=0, 1608 passed |
| 27 | 588943285 | 400731786 | rc=0, 1608 passed |
| 28 | 251173732 | 1003029901 | rc=0, 1608 passed |
| 29 | 270962848 | 204181782 | rc=0, 1608 passed |
| 30 | 281030472 | 506470641 | rc=0, 1608 passed |
| 31 | 568684461 | 196360992 | rc=0, 1608 passed |
| 32 | 601817258 | 496225213 | rc=0, 1608 passed |

Logs of the runs are kept on the box under `/workspace/engine-wt/flaky-logs2/` (not in the repo, they hold no failures).

## "Name lost" note (from flaky-qs.md)

Platform once saw a "name lost" failure before merging `3c424ff`. QS looked it up: the phrase is in the brief and HANDOVER copies, not in a test assertion, pytest log or changelog line from the failure; the most plausible account is the missing 390 px shot names in the README after `488b5ff`, fixed by `3c424ff`. **Not reproduced; treated as not live.** None of the 32 runs above produced it.

## Gaps

Not repeated: a long loop of the C2 test alone after QS's fix (QS covered it with 201 hash-seed processes and the datetime test). Clock-dependent cases need a timestamp with seconds/minutes 04 to show up; the 32 runs cannot prove their absence, the deterministic test does. Other tests that mutate module-level state may exist but did not fail in 36 randomised runs.
