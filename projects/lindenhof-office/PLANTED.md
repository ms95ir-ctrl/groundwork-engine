# Planted problems: Lindenhof Office Building

Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.

| Tool | Plant | What was changed | The tool should report |
|---|---|---|---|
| planner.programme-quality-check | QC1 | External works L050 lost its predecessor L021 | L050 has no predecessor (missing logic) |
| planner.programme-quality-check | QC2 | A finish-no-later-than constraint on drywall L040 | L040 carries a hard constraint |
| planner.programme-quality-check | QC3 | Sanitary fit-out L047 lost its link to testing L060 | L047 has no successor (open end) |
| planner.three-week-look-ahead | LA1 | No material assigned to L042 in the side table | L042: crew or material missing |
| planner.three-week-look-ahead | LA2 | The exported schedule states L040 finishing 5 working days earlier than its logic gives | L040: recomputed early finish differs from the input schedule |
| qs-office.monthly-valuation-check | VC1 | External works L050 claimed at 60 % although 28 % is measured | L050 claimed above measured |
| qs-office.monthly-valuation-check | VC2 | 24 facade units claimed as materials on site, 18 found at inspection | MOS-1 claimed above inspected |
| qs-office.quantity-reconciliation | QR1 | HVAC first fix L030: services design gives 13,100 m2, the bill 12,000 m2 | L030 design and bill differ |
| qs-office.quantity-reconciliation | QR2 | Plumbing and sprinklers L032: design gives 12,950 m2, the bill 12,000 m2 | L032 design and bill differ |
| qs-office.budget-against-forecast | BF1 | Facade package committed 12 % above budget (late-delivery acceleration) | Envelope package forecast above budget |
| qs-office.budget-against-forecast | BF2 | Fit-out invoiced at 35 % of its commitment while it has barely started | Fit-out invoiced ahead of progress |
| site-gate.daily-site-report | DR1 | Headcount sheet gives 15 drywall fitters, the note 12 | Headcount sheet does not match the notes |
| site-gate.daily-site-report | DR2 | Note reports a 2 h wait on external works, the excavator shows no idle time | Delay hours differ from idle plant hours |
| site-gate.labour-and-plant-records | LP1 | Labour row for L050 on Wednesday has no hours | hours missing |
| site-gate.labour-and-plant-records | LP2 | Tuesday's signed daily states 6 more people than the labour rows | Register disagrees with weekly progress totals |
| site-gate.weekly-progress-report | WP1 | Thursday's daily report was never signed | no signed daily |
| site-gate.weekly-progress-report | WP2 | Monday's quantity for L050 entered in m3 instead of m2 | unit mismatch |
| buyer.procurement-schedule | PS1 | Lifts not yet ordered although the order-by date has passed | PKG-LF-01: order-by date passed |
| buyer.procurement-schedule | PS2 | Door set lead times not confirmed by the supplier | PKG-DR-01: lead times assumed |
| buyer.quote-levelling | QL1 | The cheapest quoter is silent on fire stopping | DW-03 |
| buyer.quote-levelling | QL2 | One quoter priced 9,100 m2 of partitions instead of 9,800 | DW-01 |
| buyer.po-invoice-matching | PO1 | Second invoice charges screed at 15.40 instead of 14.20 per m2 | price differs from PO on L1 |
| buyer.po-invoice-matching | PO2 | The first invoice was sent twice | duplicate invoice |
| contracts.change-register | CR1 | The disputed layout change has no agreed quantity | CR-001 has no coded estimate |
| contracts.change-register | CR2 | Sprinkler heads claimed in m2 while the rate is per head | Unit mismatch |
| contracts.notice-deadline-tracking | NT1 | Late layout drawings from the client: no notice of hindrance sent | EV-01: no notice on file |
| contracts.delay-claim-build-up | DC1 | Story: the event holds L040 back for 12 working days | Impacted completion 12 working days after planned |
| contracts.delay-claim-build-up | DC2 | Standing-plant records exist for only 4 of the 12 days claimed | site records for |
| meeting-room.decision-trail | DT1 | Layout change: the instruction is on file, but the minutes that discussed it are not in the set | No minutes in the set |
| meeting-room.minutes-action-tracker | MA1 | Action 12.3 (client decision on the disputed change) has no reply | Action 12.3 open and overdue 14 days |
| meeting-room.minutes-action-tracker | MA2 | Action 12.4: the NCR register still shows the item open | Action 12.4 open and overdue 24 days |
| meeting-room.handover-pack | HP1 | An RFI 21 days past its due date goes with the package | LI-RFI-0088 overdue 21 days |
| meeting-room.handover-pack | HP2 | An NCR is marked closed but has no close date | Closed item LI-NCR-0009 |
| meeting-room.handover-pack | HP3 | The as-built survey of the package is expected but not in the file | Expected document not found: As-built survey |
| planner.monthly-update-review | MU1 | Floor finishes L045 reported as started before raised floor L042 has finished | L045 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: facade supplier late, drywall slowed by layout change | completion L062 forecast after the key date |
