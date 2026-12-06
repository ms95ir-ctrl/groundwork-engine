# Planted problems: Nordtor Stormwater Upgrade

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | Landscaping N060 lost its link to handover N062 | N060 has no successor (open end) |
| planner.programme-quality-check | QC2 | A finish-no-later-than constraint on tank walls N016 | N016 carries a hard constraint |
| planner.programme-quality-check | QC3 | Reinforcement N014 typed as 1100 working days instead of 110 | N014 duration is too long |
| planner.three-week-look-ahead | LA1 | No material assigned to N040 in the side table | N040: crew or material missing |
| planner.three-week-look-ahead | LA2 | The exported schedule states N016 finishing 5 working days earlier than its logic gives | N016: recomputed early finish differs from the input schedule |
| qs-office.monthly-valuation-check | VC1 | Tank walls N016 claimed at 85 % although 71 % is measured | N016 claimed above measured |
| qs-office.monthly-valuation-check | VC2 | 3 penstocks claimed as materials on site, only 2 found at inspection | MOS-2 claimed above inspected |
| qs-office.quantity-reconciliation | QR1 | Tank excavation N012 measured at 12,950 m3 against a bill of 11,500 m3 (soft spots dug out) | N012 installed above bill, outside the band |
| qs-office.quantity-reconciliation | QR2 | Waterproofing N018: design drawings give 3,420 m2, the bill 3,100 m2 | N018 design and bill differ |
| qs-office.budget-against-forecast | BF1 | Tank package committed 14 % above its budget (dewatering and extra concrete orders) | Tank package forecast above budget |
| qs-office.budget-against-forecast | BF2 | Sewer A invoiced at 85 % of its commitment while the work is about 60 % done | Sewer A invoiced ahead of progress |
| site-gate.daily-site-report | DR1 | Headcount sheet gives 7 pipe layers on route A, the foreman's note 5 | Headcount sheet does not match the notes |
| site-gate.daily-site-report | DR2 | Note reports a 3 h wait for concrete on the tank walls, the pump shows no idle time | Delay hours differ from idle plant hours |
| site-gate.labour-and-plant-records | LP1 | Labour row for N016 on Wednesday has no hours | hours missing |
| site-gate.labour-and-plant-records | LP2 | Tuesday's signed daily states 6 more people than the labour rows | Register disagrees with weekly progress totals |
| site-gate.weekly-progress-report | WP1 | Thursday's daily report was never signed | no signed daily |
| site-gate.weekly-progress-report | WP2 | Monday's quantity for N040 entered in m2 instead of m | unit mismatch |
| buyer.procurement-schedule | PS1 | Penstocks not yet ordered although the order-by date has passed | PKG-ME-01: order-by date passed |
| buyer.procurement-schedule | PS2 | Vortex valve lead times not confirmed by the supplier | PKG-VX-01: lead times assumed |
| buyer.quote-levelling | QL1 | The cheapest quoter excludes the chamber design | PM-05 |
| buyer.quote-levelling | QL2 | One quoter priced 22 DN 1000 manholes instead of 26 | PM-01 |
| buyer.po-invoice-matching | PO1 | Second invoice charges ready-mix at 212.00 instead of the ordered 198.00 | price differs from PO on L1 |
| buyer.po-invoice-matching | PO2 | Last invoice bills 18 m3 more concrete than was delivered | invoiced quantity above remaining on L1 |
| contracts.change-register | CR1 | The telecom duct letter gives no quantity that can be priced | CR-003 has no coded estimate |
| contracts.change-register | CR2 | Contaminated soil claimed in m3 while the rate is per tonne | Unit mismatch |
| contracts.notice-deadline-tracking | NT1 | Contaminated soil found in July: no notice of hindrance sent | EV-03: no notice on file |
| contracts.delay-claim-build-up | DC1 | Story: the event holds N012 back for 18 working days | Impacted completion 18 working days after planned |
| contracts.delay-claim-build-up | DC2 | Standing-plant records exist for only 5 of the 18 days claimed | site records for |
| meeting-room.decision-trail | DT1 | Access road widening: agreed in principle and the contractor says it will start, but no written instruction exists | Missing class the director would expect: Written instruction |
| meeting-room.minutes-action-tracker | MA1 | Action 14.3 (client decision on the disputed change) has no reply | Action 14.3 open and overdue 14 days |
| meeting-room.minutes-action-tracker | MA2 | Action 14.4: the NCR register still shows the item open | Action 14.4 open and overdue 24 days |
| meeting-room.handover-pack | HP1 | An RFI 21 days past its due date goes with the package | NO-RFI-0088 overdue 21 days |
| meeting-room.handover-pack | HP2 | An NCR is marked closed but has no close date | Closed item NO-NCR-0009 |
| meeting-room.handover-pack | HP3 | The as-built survey of the package is expected but not in the file | Expected document not found: As-built survey |
| planner.monthly-update-review | MU1 | Waterproofing N018 reported as started before roof slab N017 has finished | N018 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: groundwater in the tank excavation | completion N063 forecast after the key date |
