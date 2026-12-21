# E2 messy inputs: qs-office.monthly-valuation-check (star tool of the qs-office department)

Star tool: `qs-office.monthly-valuation-check` (`starred: true` in `catalog/qs-office/monthly-valuation-check.yaml`;
the README tools table marks it with a star). The other qs-office tools are not starred.

Written by programme (swap rule: the writer is not the tool builder). Synthetic data, fictional names.
Each file is a normal monthly-valuation-check pack (the `POST /api/runs` input: a `bundle` with `project`,
`works`, `variations` and `materials`). `cases.jsonl` holds {"case","file","broken_how","expected"}.
Expectations were written before any run and are not changed after a run (add a note in the results instead).

`expected` is `finding:<severity>:<text>`, `refusal:<text>` or `not_given:<field>`.

## TRAP check (did the run use THIS file?)

The run's step results must contain the markers below. If the demo pack (SYN-Willow Reach Outfall,
North Fen Drainage Board, Hedge & Kiln, 1.1.10, MOS-1...) shows up instead, the case fails
regardless of the answer.

| case | file | markers that must appear in the step results |
| --- | --- | --- |
| 1 | case-1-missing-rate.json | `SYN-Mistle Wharf Culvert`, `MW-7.4.12`, `Quince & Sett`, `416.5`, `VO-MW-09` |
| 2 | case-2-wrong-units-german-comma.json | `SYN-Gorse Bank Footbridge`, `GB-3.1.09`, `Kiefer & Holm`, `1.234,50` |
| 3 | case-3-application-vs-works.json | `SYN-Otter Lea Pumping Station`, `OL-8.2.14`, `Harl & Twine`, `APP-OL-07` |
| 4 | case-4-empty-line-lists.json | `SYN-Pebble Dyke Sluice`, `Wren Fen Conservancy`, `Nettle & Coombe` (and never `Willow Reach` or `Hedge & Kiln`) |

Case 4 is the sharpest trap: an empty line list with a project header must not be treated as "no input"
and must not fall back to the demo valuation.
