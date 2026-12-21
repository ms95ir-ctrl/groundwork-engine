# Lib port notes: update.js and checks.js to lib/update.py and lib/checks.py

Source: `ms95ir-ctrl/groundwork` main, `update.js`, `checks.js` and `util.js` (read-only; copies checked against main's blob SHAs, kept outside the repo). xer and cpm are Programme's (`lib/xer.py`, `lib/cpm.py`); this seat does not own them.

## Files
- `lib/util.py`: util.js plus the JS-semantics helpers (`js_round`, `js_str`, `parse_float`, `js_trim`, `js_max/js_min`, comparisons, `to_iso`).
- `lib/update.py`: `parse_csv`, `apply_sheet`, `propose`, `look_ahead`, `compare`, `driver`, `key_rows`, `build`.
- `lib/checks.py`: `population`, `hard_list`, `propose`, `compute`, `critical_path_test`, `build`.
- Models are plain dicts shaped like the JS objects (`acts`, `byCode`, `defCal.cnt(day)`, `dataDate` as a day number). Results from `lib.cpm` are dicts with the JS field names (`es`, `ef`, `tf`, `order`, ...).
- Dependencies on Programme: `lib.cpm.run(model, opts)` and `lib.cpm.longest_path(res)` (camelCase `longestPath` also accepted). `lib.xer` supplies `pd` and `to_iso`; `util` has fallbacks if they are absent. Golden tests rebuild calendars with `lib.cpm.Calendar` from the week, exceptions, base and span exported with each fixture, and call the real `run` / `longest_path` (no stub).

## Parity method
`lib/fixtures/export_golden.js` runs the original JS on synthetic models and records inputs and outputs in `golden.json` (4 checks cases, 6 update cases, 6 CSV cases, 1 sheet case). `lib/test_checks.py` and `lib/test_update.py` feed the same inputs to the Python port (calendars rebuilt with Programme's `lib.cpm.Calendar`; `longest_path` and delay `run` are the real modules) and require exact deep equality: same keys, values and NaN. `lib/fixtures/js_semantics.json` records node's `Math.round`, `String`, `parseFloat`, `trim` results for `test_util.py`.

## Behaviour differences found (JS against Python)
1. `Math.round` rounds halves toward +infinity (2.5 gives 3, -2.5 gives -2); Python `round` goes to even. Ported as `js_round`; every percentage and one-decimal figure uses it.
2. Number to string has no trailing `.0` and uses JS exponent forms (`1e+21`). Ported as `js_str`.
3. `Math.max/min` propagate NaN; Python's builtins do not reliably. `js_max/js_min`.
4. Relational comparison coerces null to 0 and anything with NaN is false. `n`, `lt`, `le`, `gt`, `ge`.
5. `String.trim` strips U+FEFF and U+00A0 but not U+0085 or U+001C-001F; Python `strip()` differs. `js_trim`.
6. `parseFloat` takes the longest numeric prefix ("12abc" is 12, "" is NaN, "0x10" is 0). `parse_float`; matters for CSV progress cells.
7. String ordering is by UTF-16 code unit (WBS sort); Python orders by code point. `js_cmp_str`. Differs only outside the BMP.
8. `toISOString` for years above 9999 gives a signed six-digit year; the port emits the same, but out-of-range dates raise `ValueError` where JS throws `RangeError`.
9. Object key order: JS lists integer-like keys first in ascending order (affects `keyInfo.milestones` iteration); NOT reproduced: Python keeps insertion order. Differs only when milestone names are purely numeric (such as "1", "2"), which would change the order of key-date rows. Open item.
10. `undefined` is omitted from JSON, `null` is kept; the port drops the same keys (the parity tests compare key sets).
11. A JS empty array is truthy: `if (options) p.options = options` keeps `options: []`. Found by the golden test (Python `if options:` dropped it); fixed in `param()`.
12. Typed-array reads out of range give `undefined`, which becomes NaN in arithmetic; `at()` returns None for an out-of-range index; callers treat it as missing.
13. Hash/JSON float output: Python `json` writes `1.0` for floats that JS writes as `1`; compare after parsing (the tests do), do not diff the text.
14. User-visible strings that named the old product were neutralized so the repo has no leftover product name outside the changelog: `What the check found`, `The check adds this delay…`, `the tool will ask how to treat them.`, and `Dates are recalculated by the engine…`. Figures are unchanged; the golden fixture text was updated to the same wording. This is a documented text-only difference from the JS sources.

## What the parity run covers
Pipelines checked equal: update `propose`, `look_ahead`, `compare`, `driver`, `key_rows`, `build`; checks `propose`, `compute`, `critical_path_test`, `build`; `parse_csv`; `apply_sheet`. Not covered (JS has no coverage either): the Dubai files (absent from the snapshot), real xer-parsed models, and real calendars beyond the sampled date range.
