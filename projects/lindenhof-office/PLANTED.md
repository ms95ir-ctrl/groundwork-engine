# Planted problems: Lindenhof Office Building

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | External works L050 lost its predecessor L021 | L050 has no predecessor (missing logic) |
| planner.programme-quality-check | QC2 | A finish-no-later-than constraint on drywall L040 | L040 carries a hard constraint |
| planner.programme-quality-check | QC3 | Sanitary fit-out L047 lost its link to testing L060 | L047 has no successor (open end) |
| planner.three-week-look-ahead | LA1 | No material assigned to L042 in the side table | L042: crew or material missing |
| planner.three-week-look-ahead | LA2 | The exported schedule states L040 finishing 5 working days earlier than its logic gives | L040: recomputed early finish differs from the input schedule |
| planner.monthly-update-review | MU1 | Floor finishes L045 reported as started before raised floor L042 has finished | L045 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: facade supplier late, drywall slowed by layout change | completion L062 forecast after the key date |
