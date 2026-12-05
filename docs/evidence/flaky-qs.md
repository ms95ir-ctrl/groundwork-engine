# Flaky tests (T1, Quantities and Cost) — 5 Dec 2026

Cause, reproducing tests and fix for `engine/test_chat_c2.py::test_chat_c2_money_needs_money_not_a_count`. Written as `docs/evidence/flaky-qs.md` so it does not clash with Platform's `docs/evidence/flaky.md` on `platform/t1-flaky`. Times are Europe/Berlin (CET, UTC+1).

## Symptoms

The test asks chat, on a finished-until-sign-off `qs-office.monthly-valuation-check` run, to check the reply "The difference is EUR 4." The only 4s in the tool data are counts (`application_no`, `works_rows`, event `seq`, `findings_by_severity.medium`). A COUNT must never support money, so the reply should be caught and retried (`run_chat` then `run_chat_strict`). Intermittently the first draft was accepted (`verified=True`, no retry). It then passed when run alone, in its file, and in a second full run.

Observed:

- This seat, 5 Dec, during a default-order full suite after merging engine 80b7ba9: 1 failed, 1415 passed (`test_chat_c2_money_needs_money_not_a_count`; prompts were only `Task: run_chat.`). Immediate re-run of the test alone passed; a second full suite was 1416 passed.
- Platform (HANDOVER / changelog 06:58): fails rarely, passes on rerun; not reproduced in 20 solo + 5 file runs; cause then unknown.
- Platform, 07:25 Europe/Berlin, plain `pytest -q -x` full run (default collection order, no pytest-randomly) on merge `9ef7eaf`, 34th test collected: failed; passed immediately after alone, in its file, and in the full run. So it is not order-only.

## Cause

Not test order, and not `PYTHONHASHSEED` deciding money vs count (see below). It is the **clock**.

`engine/chat.py` `run_data()` (around lines 104–115) includes every non-chat event. Events carry `ts` values such as `2026-12-05T06:25:04.123Z`. `lib/common.typed_figures` recognised an ISO date with `_ISO = r"\b(\d{4})-(\d{2})-(\d{2})\b"` (`lib/common.py`, previously line 58). In a combined datetime the `T` is a word character, so there is no boundary after the day: the date was not consumed. The leftover `:25` and `:04` were then read as **NUMBER 21/25 and NUMBER 04**. `_supported` for MONEY (`lib/common.py`, `_supported` / `_index`) treats a source NUMBER of equal value as support (`Decimal("04") == Decimal("4")`). So "EUR 4" passed the figure check whenever any event timestamp had **minutes or seconds equal to 04** — about 1/60 of runs from seconds alone, more when minutes are also 04. A rerun a second later usually misses that window, which is why it looked flaky and was not order-only.

The 07:25 Europe/Berlin failure is 06:25 UTC, matching event `ts` values in Z. If any `ts` second (or the minute) was 04, the 34th collected test would fail in default order.

This is also a real figure-check hole: a reply with a money or plain number equal to the current minute or second could be accepted just because of the event clock.

### PYTHONHASHSEED / set iteration (ruled out as the kind decision)

`source_figures` returns a `set` of `(kind, value)` pairs. `_index` walks that set into `dict[kind, set of values]`. `_supported` for money is membership: `key in idx.get(MONEY) or key in idx.get(NUMBER)`, never "first kind wins". A COUNT 4 and a NUMBER 4 can both be present; if a NUMBER 4 exists, money is supported regardless of iteration order. Nothing in `typed_figures` / `_key_kinds` / `_text_figures` overwrites a kind from set order. Hash seed changing per process is consistent with "fails then passes on a new process", but it is not what flips this test. After the fix, `PYTHONHASHSEED=0..200` on the figure check all gave the same result (EUR 4 unsupported; kinds for 4 are only count).

### Other suspects ruled out

- Module-level caches / `lru_cache` / compiled-regex state: none on this path; regexes are module-level compiled patterns with no mutable last-match dependency that would change the kind.
- Faker / random fixture names with `item`/`no`/`rev` + digits: the C2 run uses the fixed monthly-valuation-check demo fixtures, not generated names.
- Store/DB reuse or env: the test uses `tmp_path` and a fresh `Engine`/`Store`; passing immediately in the same order on a new process does not need different test order.
- `run_id = uuid.uuid4().hex[:12]`: 12 hex characters; digits are glued to letters or form a 12-digit token, not the value 4.
- `next_step` is 7 at sign-off (key `next_step` would be a NUMBER if it were 4, but this test always waits at sign-off).
- Structured 4s (`application_no`, `works_rows`, `idx`, `seq`, `findings_by_severity.medium` via a `by` grouping) are already COUNT.

## Reproducing test (failed before the fix)

`lib/test_figure_kinds.py::test_iso_datetime_clock_parts_are_not_numbers`

Before the fix (same tree, only the test added):

```
assert typed_figures("2026-12-05T06:21:04.489Z") == [(D, "2026-12-05")]
AssertionError: assert [('number', '21'), ('number', '04')] == [('date', '2026-12-05')]
```

`unsupported_figures("The difference is EUR 4.", {"ts": ts})` was empty (wrongly supported).

`lib/test_figure_kinds.py::test_count_four_never_supports_money_across_hash_seeds` runs the same source (application_no 4 + event `ts` ...T06:25:04.123Z) in a subprocess under `PYTHONHASHSEED` 0, 1, 4, 21, 42, 99, 128, 200 and requires EUR 4 to stay unsupported and the timestamp to stay a date.

## Fix

In `lib/common.py`, `_ISO` now consumes an optional time and zone (`2026-12-05T06:21:04.489Z`, `2026-12-05 06:21:04`, `2026-12-05T06:21:04+01:00`). `iso()` stores only the date (`2026-12-05`), not the clock. Existing test assertions were not edited. `engine/figure_guard.py` was not touched.

## Commands and seeds

Unless noted, all after the fix, from `/workspace/engine-wt/quantities-cost`, mock only (`uv run --no-project --with pytest --with pyyaml --with litellm --with fastapi --with httpx`).

| Command | Result |
| --- | --- |
| New datetime test only, **before** the `_ISO` change | 1 failed (numbers 21 and 04, no date) |
| `pytest lib/test_figure_kinds.py engine/test_chat_c2.py` after the fix | 50 passed |
| Figure check in a subprocess, `PYTHONHASHSEED=0..200` (201 processes), source = application_no 4 + ts `...T06:25:04.123Z` | all 201: unsupported `['4']`, kinds_for_4 `[('count','4')]`, typed date only |
| `pytest engine/test_chat_c2.py::test_chat_c2_money_needs_money_not_a_count` with `PYTHONHASHSEED` 0, 1, 4, 21, 42, 200 | 1 passed each |
| Default-order file run (`lib/test_figure_kinds.py` then `engine/test_chat_c2.py`) | 50 passed |

A 200-iteration loop of the full C2 test (each ~3 s, starts the tool) was not repeated here: the leak is in `lib/common`, covered by the 201 hash-seed figure-check processes and the deterministic datetime test. Platform is running 30+ full-suite random-order runs.

## "Name lost" failure (before `3c424ff`)

Looked up with `git log`/`git show`, changelog and evidence.

- `3c424ff` (06:02 Europe/Berlin, site-reporting): README 390 px section and `tests/test_readme_shots.py`, after `488b5ff` added 19 shots under `docs/shots/390/`. Every screenshot path listed in root README.md and SKILL.md is asserted to exist.
- HANDOVER: "Platform once saw 'name lost' before merging 3c424ff". The exact phrase appears in the 5 Dec brief and HANDOVER copies, not in a test assertion, a pytest log in this tree, or a changelog line from the failure itself.
- Not the same cause as the C2 flake (event clock numbers). No live test was found that still fails with that message. The most plausible account is missing 390 px shot names in the README after `488b5ff` and before `3c424ff`, already fixed by `3c424ff`. Not reproduced; treated as not live.

## Before / after

- Before: `typed_figures("2026-12-05T06:21:04.489Z")` → `[('number', '21'), ('number', '04')]`; `unsupported_figures("The difference is EUR 4.", {"ts": that})` → `set()`.
- After: `typed_figures(...)` → `[('date', '2026-12-05')]`; the same unsupported_figures call → `{'4'}`; hash seeds 0–200 agree.
