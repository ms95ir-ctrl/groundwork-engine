# Planted problems: Nordtor Stormwater Upgrade

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | Landscaping N060 lost its link to handover N062 | N060 has no successor (open end) |
| planner.programme-quality-check | QC2 | A finish-no-later-than constraint on tank walls N016 | N016 carries a hard constraint |
| planner.programme-quality-check | QC3 | Reinforcement N014 typed as 1100 working days instead of 110 | N014 duration is too long |
| planner.three-week-look-ahead | LA1 | No material assigned to N040 in the side table | N040: crew or material missing |
| planner.three-week-look-ahead | LA2 | The exported schedule states N016 finishing 5 working days earlier than its logic gives | N016: recomputed early finish differs from the input schedule |
| planner.monthly-update-review | MU1 | Waterproofing N018 reported as started before roof slab N017 has finished | N018 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: groundwater in the tank excavation | completion N063 forecast after the key date |
