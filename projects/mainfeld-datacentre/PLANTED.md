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
| buyer.procurement-schedule | PS1 | Power transformers (about 128 weeks to make) not yet ordered: far too late for energisation | PKG-TX-01: order-by date passed |
| buyer.procurement-schedule | PS2 | Generators not yet ordered, lead times only assumed | PKG-GN-01: order-by date passed |
| buyer.quote-levelling | QL1 | The cheapest quoter excludes the five-year warranty | GN-05 |
| buyer.quote-levelling | QL2 | The same quoter also excludes the exhaust stacks | GN-04 |
| buyer.po-invoice-matching | PO1 | Last invoice bills 12 t more steel than was delivered | invoiced quantity above remaining on L1 |
| buyer.po-invoice-matching | PO2 | The first invoice was sent twice | duplicate invoice |
| contracts.change-register | CR1 | The disputed UPS topology change has no quantity that can be priced | CR-003 has no coded estimate |
| contracts.change-register | CR2 | Temporary power claimed in days while the rate is per week | Unit mismatch |
| contracts.notice-deadline-tracking | NT1 | Grid connection date moved by the operator: no notice of hindrance sent | EV-01: no notice on file |
| contracts.delay-claim-build-up | DC1 | Story: the event holds M004 back for 6 working days | Impacted completion 6 working days after planned |
| contracts.delay-claim-build-up | DC2 | Standing-plant records exist for only 2 of the 6 days claimed | site records for |
| meeting-room.decision-trail | DT1 | UPS topology change: agreed in principle and the contractor says it will start, but no written instruction exists | Missing class the director would expect: Written instruction |
| meeting-room.minutes-action-tracker | MA1 | Action 12.3 (client decision on the disputed change) has no reply | Action 12.3 open and overdue 14 days |
| meeting-room.minutes-action-tracker | MA2 | Action 12.4: the NCR register still shows the item open | Action 12.4 open and overdue 24 days |
| meeting-room.handover-pack | HP1 | An RFI 21 days past its due date goes with the package | MA-RFI-0088 overdue 21 days |
| meeting-room.handover-pack | HP2 | An NCR is marked closed but has no close date | Closed item MA-NCR-0009 |
| meeting-room.handover-pack | HP3 | The as-built survey of the package is expected but not in the file | Expected document not found: As-built survey |
| planner.monthly-update-review | MU1 | Internal walls M009 reported as started before roof and cladding M008 has finished | M009 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: the HV substation M020 cannot start, the transformers are not delivered | M020 should have started by the data date but has no actual start |
