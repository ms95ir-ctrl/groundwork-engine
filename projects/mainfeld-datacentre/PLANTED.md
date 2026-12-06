# Planted problems: Mainfeld Data Centre FRA-M1

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | Chilled-water pipework M032 typed as 900 working days instead of 90 | M032 duration is too long |
| planner.programme-quality-check | QC2 | Generators M024 lost their predecessor M005 | M024 has no predecessor (missing logic) |
| planner.programme-quality-check | QC3 | A finish-no-later-than constraint on the HV substation M020 | M020 carries a hard constraint |
| planner.three-week-look-ahead | LA1 | No material assigned to M011 in the side table | M011: crew or material missing |
| planner.three-week-look-ahead | LA2 | The exported schedule states M006 finishing 5 working days earlier than its logic gives | M006: recomputed early finish differs from the input schedule |
| qs-office.monthly-valuation-check | VC1 | Precast frame M006 claimed as complete although 90 % is measured | M006 claimed above measured |
| qs-office.monthly-valuation-check | VC2 | 6 LV switchboard sections claimed as materials on site, 4 found at inspection | MOS-1 claimed above inspected |
| qs-office.quantity-reconciliation | QR1 | Bored piles M004: 438 installed against 420 billed (extra piles in unsuitable ground) | M004 installed above bill |
| qs-office.quantity-reconciliation | QR2 | Cable containment M028: design gives 7,100 m, the bill 6,200 m | M028 design and bill differ |
| qs-office.budget-against-forecast | BF1 | Electrical package committed 9 % above budget (expedited switchgear) | Electrical package forecast above budget |
| qs-office.budget-against-forecast | BF2 | Shell and core invoiced at 90 % of its commitment at about half progress | Shell and core invoiced ahead of progress |
| site-gate.daily-site-report | DR1 | Headcount sheet gives 11 erectors, the note 8 | Headcount sheet does not match the notes |
| site-gate.daily-site-report | DR2 | Note reports 4 h lost to wind on the precast frame, the crane shows no idle time | Delay hours differ from idle plant hours |
| site-gate.labour-and-plant-records | LP1 | Labour row for M006 on Wednesday has no hours | hours missing |
| site-gate.labour-and-plant-records | LP2 | Tuesday's signed daily states 6 more people than the labour rows | Register disagrees with weekly progress totals |
| site-gate.weekly-progress-report | WP1 | Thursday's daily report was never signed | no signed daily |
| site-gate.weekly-progress-report | WP2 | Monday's quantity for M007 entered in kg instead of t | unit mismatch |
| planner.monthly-update-review | MU1 | Internal walls M009 reported as started before roof and cladding M008 has finished | M009 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: the HV substation M020 cannot start, the transformers are not delivered | M020 should have started by the data date but has no actual start |
