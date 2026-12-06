# Planted problems: Mainfeld Data Centre FRA-M1

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | Chilled-water pipework M032 typed as 900 working days instead of 90 | M032 duration is too long |
| planner.programme-quality-check | QC2 | Generators M024 lost their predecessor M005 | M024 has no predecessor (missing logic) |
| planner.programme-quality-check | QC3 | A finish-no-later-than constraint on the HV substation M020 | M020 carries a hard constraint |
| planner.monthly-update-review | MU1 | Internal walls M009 reported as started before roof and cladding M008 has finished | M009 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: the HV substation M020 cannot start, the transformers are not delivered | M020 should have started by the data date but has no actual start |
