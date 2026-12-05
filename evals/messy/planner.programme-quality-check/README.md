# Messy-input cases for `planner.programme-quality-check`

Star tool of the Planner department (`catalog/planner/programme-quality-check.yaml`, `star: true`).
Normal input is a programme CSV (`id,name,dur_wd,predecessors,constraint,constraint_date`) or a P6 XER, given to the tool as run input `csv_text` or `xer_text` plus optional `name`, `key_date` and `thresholds` (`tools/planner/programme-quality-check/tool.py`, `calc.normalise_input`).

These four files are **expectations only**. They have not been run. `expected` is what a correct tool should do, not a record of today's behaviour. Do not fall back to the Northgate demo CSV when a file is supplied.

## Distinctive markers (trap check: was MY file used?)

All four cases belong to the fictional project **Brackenmere Culvert**, package **SIP-14**, marker **BYC-E2-7741**. None of these strings appear in the tool's demo fixtures.

| Marker | Where |
|---|---|
| Brackenmere Culvert | activity names in cases 1–3; WBS names in the XER |
| SIP-14 | package / sectional-completion name in cases 1–3 |
| BYC-410 … BYC-419, BYC-MS14 | activity ids (in names only in case 1, because the id column is missing) |
| BYC-E2-7741 | XER ERMHDR field; case 4 filename (pass this as `name`) |
| 87 | duration of Wing-wall stitch pour (BYC-419) in case 1 |
| 1.234,50 | `dur_wd` on BYC-418 in case 2 |
| BYC-ISS / BYC-REV | the two project short names in case 3 |
| 2027-09-16 vs 2027-11-04 | contradicting FNLT dates on BYC-MS14 in case 3 |
| 12 wd (96 h) vs 18 wd (144 h) | contradicting duration of BYC-412 in case 3 |

If a run result instead shows Northgate Pumping Station, A001, Site establishment, or MS12 / 2026-05-29, the supplied file was not used and the case fails.

## Cases

See `cases.jsonl`. Expected values use the brief forms `finding:<sev>:<text>`, `refusal:<text>` or `not_given:<field>`.

1. Required field missing: no `id` column.
2. German decimal comma in `dur_wd`.
3. Two documents in one XER that disagree.
4. Header-only CSV (near-empty).

Fictional names only. No live run in this commit.
