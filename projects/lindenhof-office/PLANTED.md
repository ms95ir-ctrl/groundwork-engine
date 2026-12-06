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
| planner.monthly-update-review | MU1 | Floor finishes L045 reported as started before raised floor L042 has finished | L045 progress is out of sequence |
| planner.monthly-update-review | MU2 | Story: facade supplier late, drywall slowed by layout change | completion L062 forecast after the key date |
