"""Build every tool's run input for the three projects from their facts.yaml (R2).

    uv run python projects/_build/inputs.py          # writes projects/<id>/inputs/<tool-id>.json and PLANTED.md

The planted problems are declared here, in PLANTS, before any tool runs on them; PLANTED.md is written from the
same data, so the expectation and the input can never drift apart. Code builds every figure from the facts.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = ["nordtor-stormwater", "lindenhof-office", "mainfeld-datacentre"]
BUILDERS = {}


def tool(tid):
    def deco(fn):
        BUILDERS[tid] = fn
        return fn
    return deco


def facts(pid: str) -> dict:
    return yaml.safe_load((ROOT / pid / "facts.yaml").read_text())


# ---- planted problems (expectations first) -----------------------------------------------------
# kind -> what the tool must report. Each entry: (tool id, plant id, what was changed, what the tool should find).
PLANTS: dict[str, list[dict]] = {
    "nordtor-stormwater": [
        {"tool": "planner.programme-quality-check", "id": "QC1", "kind": "open_end", "act": "N060",
         "what": "Landscaping N060 lost its link to handover N062", "expect": "N060 has no successor (open end)"},
        {"tool": "planner.programme-quality-check", "id": "QC2", "kind": "hard_constraint", "act": "N016", "date": "2026-10-30",
         "what": "A finish-no-later-than constraint on tank walls N016", "expect": "N016 carries a hard constraint"},
        {"tool": "planner.programme-quality-check", "id": "QC3", "kind": "duration", "act": "N014", "dur": 1100,
         "what": "Reinforcement N014 typed as 1100 working days instead of 110", "expect": "N014 duration is too long"},
        {"tool": "planner.three-week-look-ahead", "id": "LA1", "kind": "missing_material", "act": "N040",
         "what": "No material assigned to N040 in the side table", "expect": "N040: crew or material missing"},
        {"tool": "planner.three-week-look-ahead", "id": "LA2", "kind": "stale_date", "act": "N016", "shift": 5,
         "what": "The exported schedule states N016 finishing 5 working days earlier than its logic gives",
         "expect": "N016: recomputed early finish differs from the input schedule"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC1", "kind": "overclaim", "act": "N016", "claimed_pct": 85,
         "what": "Tank walls N016 claimed at 85 % although 71 % is measured", "expect": "N016 claimed above measured"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC2", "kind": "mos_short", "id_": "MOS-2", "inspected": 2,
         "what": "3 penstocks claimed as materials on site, only 2 found at inspection", "expect": "MOS-2 claimed above inspected"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR1", "kind": "installed_over", "act": "N012", "installed_qty": 12950,
         "what": "Tank excavation N012 measured at 12,950 m3 against a bill of 11,500 m3 (soft spots dug out)", "expect": "N012 installed above bill, outside the band"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR2", "kind": "design_differs", "act": "N018", "design_qty": 3420,
         "what": "Waterproofing N018: design drawings give 3,420 m2, the bill 3,100 m2", "expect": "N018 design and bill differ"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF1", "kind": "overcommitted", "package": "Tank", "factor": 1.14,
         "what": "Tank package committed 14 % above its budget (dewatering and extra concrete orders)", "expect": "Tank package forecast above budget"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF2", "kind": "invoiced_ahead", "package": "Sewer A", "invoiced_share": 0.85,
         "what": "Sewer A invoiced at 85 % of its commitment while the work is about 60 % done", "expect": "Sewer A invoiced ahead of progress"},
        {"tool": "site-gate.daily-site-report", "id": "DR1", "kind": "headcount_differs", "act": "N040", "sheet_people": 7,
         "what": "Headcount sheet gives 7 pipe layers on route A, the foreman's note 5", "expect": "Headcount sheet does not match the notes"},
        {"tool": "site-gate.daily-site-report", "id": "DR2", "kind": "delay_mismatch", "act": "N016", "hours": 3, "reason": "late concrete mixer",
         "what": "Note reports a 3 h wait for concrete on the tank walls, the pump shows no idle time", "expect": "Delay hours differ from idle plant hours"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP1", "kind": "missing_hours", "act": "N016", "day": 2,
         "what": "Labour row for N016 on Wednesday has no hours", "expect": "hours missing"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP2", "kind": "daily_total_differs", "day": 1, "extra_people": 6,
         "what": "Tuesday's signed daily states 6 more people than the labour rows", "expect": "Register disagrees with weekly progress totals"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP1", "kind": "unsigned_day", "day": 3,
         "what": "Thursday's daily report was never signed", "expect": "no signed daily"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP2", "kind": "unit_mismatch", "act": "N040", "day": 0, "unit": "m2",
         "what": "Monday's quantity for N040 entered in m2 instead of m", "expect": "unit mismatch"},
        {"tool": "buyer.procurement-schedule", "id": "PS1", "kind": "order_overdue", "package": "PKG-ME-01",
         "what": "Penstocks not yet ordered although the order-by date has passed", "expect": "PKG-ME-01: order-by date passed"},
        {"tool": "buyer.procurement-schedule", "id": "PS2", "kind": "leads_assumed", "package": "PKG-VX-01",
         "what": "Vortex valve lead times not confirmed by the supplier", "expect": "PKG-VX-01: lead times assumed"},
        {"tool": "buyer.quote-levelling", "id": "QL1", "kind": "excluded", "quoter": "Fertigteile Brandau", "item": "PM-05",
         "what": "The cheapest quoter excludes the chamber design", "expect": "PM-05"},
        {"tool": "buyer.quote-levelling", "id": "QL2", "kind": "qty_short", "quoter": "Schachtbau Lindner", "item": "PM-01", "qty": 22,
         "what": "One quoter priced 22 DN 1000 manholes instead of 26", "expect": "PM-01"},
        {"tool": "buyer.po-invoice-matching", "id": "PO1", "kind": "price_up", "delivery": 2, "line": "L1", "rate": 212.0,
         "what": "Second invoice charges ready-mix at 212.00 instead of the ordered 198.00", "expect": "price differs from PO on L1"},
        {"tool": "buyer.po-invoice-matching", "id": "PO2", "kind": "qty_over", "delivery": 4, "line": "L1", "extra": 18.0,
         "what": "Last invoice bills 18 m3 more concrete than was delivered", "expect": "invoiced quantity above remaining on L1"},
        {"tool": "contracts.change-register", "id": "CR1", "kind": "no_quantity", "change": "V03",
         "what": "The telecom duct letter gives no quantity that can be priced", "expect": "CR-003 has no coded estimate"},
        {"tool": "contracts.change-register", "id": "CR2", "kind": "unit_mismatch", "change": "V06", "unit": "m3",
         "what": "Contaminated soil claimed in m3 while the rate is per tonne", "expect": "Unit mismatch"},
        {"tool": "contracts.notice-deadline-tracking", "id": "NT1", "kind": "no_notice", "event": "EV-03",
         "what": "Contaminated soil found in July: no notice of hindrance sent", "expect": "EV-03: no notice on file"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC1", "kind": "story", "act": "N012",
         "what": "Story: the event holds N012 back for 18 working days", "expect": "Impacted completion 18 working days after planned"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC2", "kind": "records_short", "days": 5,
         "what": "Standing-plant records exist for only 5 of the 18 days claimed", "expect": "site records for"},
        {"tool": "meeting-room.decision-trail", "id": "DT1", "kind": "no_instruction",
         "what": "Access road widening: agreed in principle and the contractor says it will start, but no written instruction exists", "expect": "Missing class the director would expect: Written instruction"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA1", "kind": "no_reply",
         "what": "Action 14.3 (client decision on the disputed change) has no reply", "expect": "Action 14.3 open and overdue 14 days"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA2", "kind": "reply_not_complete",
         "what": "Action 14.4: the NCR register still shows the item open", "expect": "Action 14.4 open and overdue 24 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP1", "kind": "overdue",
         "what": "An RFI 21 days past its due date goes with the package", "expect": "NO-RFI-0088 overdue 21 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP2", "kind": "closed_no_date",
         "what": "An NCR is marked closed but has no close date", "expect": "Closed item NO-NCR-0009"},
        {"tool": "meeting-room.handover-pack", "id": "HP3", "kind": "deliverable_missing",
         "what": "The as-built survey of the package is expected but not in the file", "expect": "Expected document not found: As-built survey"},
        {"tool": "planner.monthly-update-review", "id": "MU1", "kind": "out_of_sequence", "act": "N018",
         "what": "Waterproofing N018 reported as started before roof slab N017 has finished", "expect": "N018 progress is out of sequence"},
        {"tool": "planner.monthly-update-review", "id": "MU2", "kind": "key_date_slip", "act": "N063",
         "what": "Story: groundwater in the tank excavation", "expect": "completion N063 forecast after the key date"},
    ],
    "lindenhof-office": [
        {"tool": "planner.programme-quality-check", "id": "QC1", "kind": "no_pred", "act": "L050",
         "what": "External works L050 lost its predecessor L021", "expect": "L050 has no predecessor (missing logic)"},
        {"tool": "planner.programme-quality-check", "id": "QC2", "kind": "hard_constraint", "act": "L040", "date": "2027-01-29",
         "what": "A finish-no-later-than constraint on drywall L040", "expect": "L040 carries a hard constraint"},
        {"tool": "planner.programme-quality-check", "id": "QC3", "kind": "open_end", "act": "L047",
         "what": "Sanitary fit-out L047 lost its link to testing L060", "expect": "L047 has no successor (open end)"},
        {"tool": "planner.three-week-look-ahead", "id": "LA1", "kind": "missing_material", "act": "L042",
         "what": "No material assigned to L042 in the side table", "expect": "L042: crew or material missing"},
        {"tool": "planner.three-week-look-ahead", "id": "LA2", "kind": "stale_date", "act": "L040", "shift": 5,
         "what": "The exported schedule states L040 finishing 5 working days earlier than its logic gives",
         "expect": "L040: recomputed early finish differs from the input schedule"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC1", "kind": "overclaim", "act": "L050", "claimed_pct": 60,
         "what": "External works L050 claimed at 60 % although 28 % is measured", "expect": "L050 claimed above measured"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC2", "kind": "mos_short", "id_": "MOS-1", "inspected": 18,
         "what": "24 facade units claimed as materials on site, 18 found at inspection", "expect": "MOS-1 claimed above inspected"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR1", "kind": "design_differs", "act": "L030", "design_qty": 13100,
         "what": "HVAC first fix L030: services design gives 13,100 m2, the bill 12,000 m2", "expect": "L030 design and bill differ"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR2", "kind": "design_differs", "act": "L032", "design_qty": 12950,
         "what": "Plumbing and sprinklers L032: design gives 12,950 m2, the bill 12,000 m2", "expect": "L032 design and bill differ"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF1", "kind": "overcommitted", "package": "Envelope", "factor": 1.12,
         "what": "Facade package committed 12 % above budget (late-delivery acceleration)", "expect": "Envelope package forecast above budget"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF2", "kind": "invoiced_ahead", "package": "Fit-out", "invoiced_share": 0.35,
         "what": "Fit-out invoiced at 35 % of its commitment while it has barely started", "expect": "Fit-out invoiced ahead of progress"},
        {"tool": "site-gate.daily-site-report", "id": "DR1", "kind": "headcount_differs", "act": "L040", "sheet_people": 15,
         "what": "Headcount sheet gives 15 drywall fitters, the note 12", "expect": "Headcount sheet does not match the notes"},
        {"tool": "site-gate.daily-site-report", "id": "DR2", "kind": "delay_mismatch", "act": "L050", "hours": 2, "reason": "waiting for paving delivery",
         "what": "Note reports a 2 h wait on external works, the excavator shows no idle time", "expect": "Delay hours differ from idle plant hours"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP1", "kind": "missing_hours", "act": "L050", "day": 2,
         "what": "Labour row for L050 on Wednesday has no hours", "expect": "hours missing"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP2", "kind": "daily_total_differs", "day": 1, "extra_people": 6,
         "what": "Tuesday's signed daily states 6 more people than the labour rows", "expect": "Register disagrees with weekly progress totals"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP1", "kind": "unsigned_day", "day": 3,
         "what": "Thursday's daily report was never signed", "expect": "no signed daily"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP2", "kind": "unit_mismatch", "act": "L050", "day": 0, "unit": "m3",
         "what": "Monday's quantity for L050 entered in m3 instead of m2", "expect": "unit mismatch"},
        {"tool": "buyer.procurement-schedule", "id": "PS1", "kind": "order_overdue", "package": "PKG-LF-01",
         "what": "Lifts not yet ordered although the order-by date has passed", "expect": "PKG-LF-01: order-by date passed"},
        {"tool": "buyer.procurement-schedule", "id": "PS2", "kind": "leads_assumed", "package": "PKG-DR-01",
         "what": "Door set lead times not confirmed by the supplier", "expect": "PKG-DR-01: lead times assumed"},
        {"tool": "buyer.quote-levelling", "id": "QL1", "kind": "silent", "quoter": "Innenwand Kühn", "item": "DW-03",
         "what": "The cheapest quoter is silent on fire stopping", "expect": "DW-03"},
        {"tool": "buyer.quote-levelling", "id": "QL2", "kind": "qty_short", "quoter": "Ausbau Sörensen", "item": "DW-01", "qty": 9100,
         "what": "One quoter priced 9,100 m2 of partitions instead of 9,800", "expect": "DW-01"},
        {"tool": "buyer.po-invoice-matching", "id": "PO1", "kind": "price_up", "delivery": 2, "line": "L1", "rate": 15.4,
         "what": "Second invoice charges screed at 15.40 instead of 14.20 per m2", "expect": "price differs from PO on L1"},
        {"tool": "buyer.po-invoice-matching", "id": "PO2", "kind": "duplicate",
         "what": "The first invoice was sent twice", "expect": "duplicate invoice"},
        {"tool": "contracts.change-register", "id": "CR1", "kind": "no_quantity", "change": "V01",
         "what": "The disputed layout change has no agreed quantity", "expect": "CR-001 has no coded estimate"},
        {"tool": "contracts.change-register", "id": "CR2", "kind": "unit_mismatch", "change": "V05", "unit": "m2",
         "what": "Sprinkler heads claimed in m2 while the rate is per head", "expect": "Unit mismatch"},
        {"tool": "contracts.notice-deadline-tracking", "id": "NT1", "kind": "no_notice", "event": "EV-01",
         "what": "Late layout drawings from the client: no notice of hindrance sent", "expect": "EV-01: no notice on file"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC1", "kind": "story", "act": "L040",
         "what": "Story: the event holds L040 back for 12 working days", "expect": "Impacted completion 12 working days after planned"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC2", "kind": "records_short", "days": 4,
         "what": "Standing-plant records exist for only 4 of the 12 days claimed", "expect": "site records for"},
        {"tool": "meeting-room.decision-trail", "id": "DT1", "kind": "no_minutes",
         "what": "Layout change: the instruction is on file, but the minutes that discussed it are not in the set", "expect": "No minutes in the set"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA1", "kind": "no_reply",
         "what": "Action 12.3 (client decision on the disputed change) has no reply", "expect": "Action 12.3 open and overdue 14 days"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA2", "kind": "reply_not_complete",
         "what": "Action 12.4: the NCR register still shows the item open", "expect": "Action 12.4 open and overdue 24 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP1", "kind": "overdue",
         "what": "An RFI 21 days past its due date goes with the package", "expect": "LI-RFI-0088 overdue 21 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP2", "kind": "closed_no_date",
         "what": "An NCR is marked closed but has no close date", "expect": "Closed item LI-NCR-0009"},
        {"tool": "meeting-room.handover-pack", "id": "HP3", "kind": "deliverable_missing",
         "what": "The as-built survey of the package is expected but not in the file", "expect": "Expected document not found: As-built survey"},
        {"tool": "planner.monthly-update-review", "id": "MU1", "kind": "out_of_sequence", "act": "L045",
         "what": "Floor finishes L045 reported as started before raised floor L042 has finished", "expect": "L045 progress is out of sequence"},
        {"tool": "planner.monthly-update-review", "id": "MU2", "kind": "key_date_slip", "act": "L062",
         "what": "Story: facade supplier late, drywall slowed by layout change", "expect": "completion L062 forecast after the key date"},
    ],
    "mainfeld-datacentre": [
        {"tool": "planner.programme-quality-check", "id": "QC1", "kind": "duration", "act": "M032", "dur": 900,
         "what": "Chilled-water pipework M032 typed as 900 working days instead of 90", "expect": "M032 duration is too long"},
        {"tool": "planner.programme-quality-check", "id": "QC2", "kind": "no_pred", "act": "M024",
         "what": "Generators M024 lost their predecessor M005", "expect": "M024 has no predecessor (missing logic)"},
        {"tool": "planner.programme-quality-check", "id": "QC3", "kind": "hard_constraint", "act": "M020", "date": "2027-09-30",
         "what": "A finish-no-later-than constraint on the HV substation M020", "expect": "M020 carries a hard constraint"},
        {"tool": "planner.three-week-look-ahead", "id": "LA1", "kind": "missing_material", "act": "M011",
         "what": "No material assigned to M011 in the side table", "expect": "M011: crew or material missing"},
        {"tool": "planner.three-week-look-ahead", "id": "LA2", "kind": "stale_date", "act": "M006", "shift": 5,
         "what": "The exported schedule states M006 finishing 5 working days earlier than its logic gives",
         "expect": "M006: recomputed early finish differs from the input schedule"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC1", "kind": "overclaim", "act": "M006", "claimed_pct": 100,
         "what": "Precast frame M006 claimed as complete although 90 % is measured", "expect": "M006 claimed above measured"},
        {"tool": "qs-office.monthly-valuation-check", "id": "VC2", "kind": "mos_short", "id_": "MOS-1", "inspected": 4,
         "what": "6 LV switchboard sections claimed as materials on site, 4 found at inspection", "expect": "MOS-1 claimed above inspected"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR1", "kind": "installed_over", "act": "M004", "installed_qty": 438,
         "what": "Bored piles M004: 438 installed against 420 billed (extra piles in unsuitable ground)", "expect": "M004 installed above bill"},
        {"tool": "qs-office.quantity-reconciliation", "id": "QR2", "kind": "design_differs", "act": "M028", "design_qty": 7100,
         "what": "Cable containment M028: design gives 7,100 m, the bill 6,200 m", "expect": "M028 design and bill differ"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF1", "kind": "overcommitted", "package": "Electrical", "factor": 1.09,
         "what": "Electrical package committed 9 % above budget (expedited switchgear)", "expect": "Electrical package forecast above budget"},
        {"tool": "qs-office.budget-against-forecast", "id": "BF2", "kind": "invoiced_ahead", "package": "Shell and core", "invoiced_share": 0.9,
         "what": "Shell and core invoiced at 90 % of its commitment at about half progress", "expect": "Shell and core invoiced ahead of progress"},
        {"tool": "site-gate.daily-site-report", "id": "DR1", "kind": "headcount_differs", "act": "M006", "sheet_people": 11,
         "what": "Headcount sheet gives 11 erectors, the note 8", "expect": "Headcount sheet does not match the notes"},
        {"tool": "site-gate.daily-site-report", "id": "DR2", "kind": "delay_mismatch", "act": "M006", "hours": 4, "reason": "wind above crane limit",
         "what": "Note reports 4 h lost to wind on the precast frame, the crane shows no idle time", "expect": "Delay hours differ from idle plant hours"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP1", "kind": "missing_hours", "act": "M006", "day": 2,
         "what": "Labour row for M006 on Wednesday has no hours", "expect": "hours missing"},
        {"tool": "site-gate.labour-and-plant-records", "id": "LP2", "kind": "daily_total_differs", "day": 1, "extra_people": 6,
         "what": "Tuesday's signed daily states 6 more people than the labour rows", "expect": "Register disagrees with weekly progress totals"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP1", "kind": "unsigned_day", "day": 3,
         "what": "Thursday's daily report was never signed", "expect": "no signed daily"},
        {"tool": "site-gate.weekly-progress-report", "id": "WP2", "kind": "unit_mismatch", "act": "M007", "day": 0, "unit": "kg",
         "what": "Monday's quantity for M007 entered in kg instead of t", "expect": "unit mismatch"},
        {"tool": "buyer.procurement-schedule", "id": "PS1", "kind": "leads_assumed", "package": "PKG-GN-01",
         "what": "Generator lead times are only assumed, not confirmed by a supplier", "expect": "PKG-GN-01: lead times assumed"},
        {"tool": "buyer.procurement-schedule", "id": "PS2", "kind": "order_overdue", "package": "PKG-GN-01",
         "what": "Generators not yet ordered, lead times only assumed", "expect": "PKG-GN-01: order-by date passed"},
        {"tool": "buyer.quote-levelling", "id": "QL1", "kind": "excluded", "quoter": "PowerGen Werke Süd", "item": "GN-05",
         "what": "The cheapest quoter excludes the five-year warranty", "expect": "GN-05"},
        {"tool": "buyer.quote-levelling", "id": "QL2", "kind": "excluded", "quoter": "PowerGen Werke Süd", "item": "GN-04",
         "what": "The same quoter also excludes the exhaust stacks", "expect": "GN-04"},
        {"tool": "buyer.po-invoice-matching", "id": "PO1", "kind": "qty_over", "delivery": 4, "line": "L1", "extra": 12.0,
         "what": "Last invoice bills 12 t more steel than was delivered", "expect": "invoiced quantity above remaining on L1"},
        {"tool": "buyer.po-invoice-matching", "id": "PO2", "kind": "duplicate",
         "what": "The first invoice was sent twice", "expect": "duplicate invoice"},
        {"tool": "contracts.change-register", "id": "CR1", "kind": "no_quantity", "change": "V03",
         "what": "The disputed UPS topology change has no quantity that can be priced", "expect": "CR-003 has no coded estimate"},
        {"tool": "contracts.change-register", "id": "CR2", "kind": "unit_mismatch", "change": "V01", "unit": "day",
         "what": "Temporary power claimed in days while the rate is per week", "expect": "Unit mismatch"},
        {"tool": "contracts.notice-deadline-tracking", "id": "NT1", "kind": "no_notice", "event": "EV-01",
         "what": "Grid connection date moved by the operator: no notice of hindrance sent", "expect": "EV-01: no notice on file"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC1", "kind": "story", "act": "M004",
         "what": "Story: the event holds M004 back for 6 working days", "expect": "Impacted completion 6 working days after planned"},
        {"tool": "contracts.delay-claim-build-up", "id": "DC2", "kind": "records_short", "days": 2,
         "what": "Standing-plant records exist for only 2 of the 6 days claimed", "expect": "site records for"},
        {"tool": "meeting-room.decision-trail", "id": "DT1", "kind": "no_instruction",
         "what": "UPS topology change: agreed in principle and the contractor says it will start, but no written instruction exists", "expect": "Missing class the director would expect: Written instruction"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA1", "kind": "no_reply",
         "what": "Action 21.3 (client decision on the disputed change) has no reply", "expect": "Action 21.3 open and overdue 14 days"},
        {"tool": "meeting-room.minutes-action-tracker", "id": "MA2", "kind": "reply_not_complete",
         "what": "Action 21.4: the NCR register still shows the item open", "expect": "Action 21.4 open and overdue 24 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP1", "kind": "overdue",
         "what": "An RFI 21 days past its due date goes with the package", "expect": "MA-RFI-0088 overdue 21 days"},
        {"tool": "meeting-room.handover-pack", "id": "HP2", "kind": "closed_no_date",
         "what": "An NCR is marked closed but has no close date", "expect": "Closed item MA-NCR-0009"},
        {"tool": "meeting-room.handover-pack", "id": "HP3", "kind": "deliverable_missing",
         "what": "The as-built survey of the package is expected but not in the file", "expect": "Expected document not found: As-built survey"},
        {"tool": "planner.monthly-update-review", "id": "MU1", "kind": "out_of_sequence", "act": "M009",
         "what": "Internal walls M009 reported as started before roof and cladding M008 has finished", "expect": "M009 progress is out of sequence"},
        {"tool": "planner.monthly-update-review", "id": "MU2", "kind": "key_date_slip", "act": "M019",
         "what": "Story: the supplier moved the transformer delivery to December 2027; completion moves past the key date",
         "expect": "after the key date"},
    ],
}


def plants(pid, tid):
    return [p for p in PLANTS[pid] if p["tool"] == tid]


# ---- shared helpers -----------------------------------------------------------------------------
import datetime as _dt  # noqa: E402

from common import add_wd, wd_between  # noqa: E402


def D(s: str) -> _dt.date:
    return _dt.date.fromisoformat(s)


def progress_at(a: dict, day: _dt.date) -> dict:
    """An activity's status at a past or present date, from its real (actual or forecast) dates in facts.yaml."""
    s, f = D(a["forecast_start"]), D(a["forecast_finish"])
    real = wd_between(s, f)
    if f <= day:
        return {"status": "cp", "pct": 100, "as": s.isoformat(), "af": f.isoformat(), "rem": 0}
    if s <= day:
        done = wd_between(s, day)
        if a.get("overrun_known_from") and day < D(a["overrun_known_from"]):
            real = a["duration_wd"]  # before the slip was known, the report still showed the planned duration
        return {"status": "ip", "pct": min(95, round(100 * done / max(1, real))), "as": s.isoformat(), "af": "",
                "rem": max(1, real - done)}
    return {"status": "ns", "pct": 0, "as": "", "af": "", "rem": a["duration_wd"]}


def month_before(day: str) -> str:
    """The data date of the previous monthly cut: 20 working days earlier."""
    d = D(day)
    for _ in range(20):
        d -= _dt.timedelta(days=1)
        while d.weekday() >= 5:
            d -= _dt.timedelta(days=1)
    return d.isoformat()


# ---- planner ------------------------------------------------------------------------------------
def _submitted_programme(f: dict, pl: list[dict]) -> list[dict]:
    """The contractor's submitted programme = the facts programme with the planted mistakes applied."""
    acts = copy.deepcopy(f["activities"])
    by = {a["id"]: a for a in acts}
    for p in pl:
        a = by[p["act"]]
        if p["kind"] == "open_end":
            for b in acts:
                b["predecessors"] = [x for x in b["predecessors"] if x != a["id"]]
        elif p["kind"] == "no_pred":
            a["predecessors"] = []
        elif p["kind"] == "hard_constraint":
            a["constraint"], a["constraint_date"] = "FNLT", p["date"]
        elif p["kind"] == "duration":
            a["duration_wd"] = p["dur"]
    return acts


def _csv(acts: list[dict], finish_date: str) -> str:
    rows = ["id,name,dur_wd,predecessors,constraint,constraint_date"]
    last = acts[-1]["id"]
    for a in acts:
        c, d = a.get("constraint", ""), a.get("constraint_date", "")
        if a["id"] == last and not c:
            c, d = "FNLT", finish_date  # the contract completion date on the finish milestone (key-date logic, not a plant)
        name = a["name"].replace(",", " ")
        rows.append(f'{a["id"]},{name},{a["duration_wd"]},{";".join(p + "FS" for p in a["predecessors"])},{c},{d}')
    return "\n".join(rows) + "\n"


@tool("planner.programme-quality-check")
def programme_qc(pid, f):
    acts = _submitted_programme(f, plants(pid, "planner.programme-quality-check"))
    end = f["contract"]["baseline_completion_date"]
    return {"name": f'{f["project"]["id"]}-submitted-programme.csv ({f["project"]["name"]})',
            "csv_text": _csv(acts, end), "plan_start": f["contract"]["start_date"], "key_date": end,
            "project": f["project"]["name"]}


def _activities_csv(f: dict) -> str:
    rows = ["id,name,wbs,dur_wd,predecessors,constraint,constraint_date,crew,material"]
    last = f["activities"][-1]["id"]
    for a in f["activities"]:
        c, d = ("FNLT", f["contract"]["baseline_completion_date"]) if a["id"] == last else ("", "")
        rows.append(",".join([a["id"], a["name"].replace(",", " "), a["wbs"], str(a["duration_wd"]),
                              ";".join(p + "FS" for p in a["predecessors"]), c, d, a["crew"], "—"]))
    return "\n".join(rows) + "\n"


def _progress_csv(f: dict, day: str, oos: dict | None = None) -> str:
    rows = ["id,status,pct,actual_start,actual_finish,remaining_wd"]
    for a in f["activities"]:
        p = progress_at(a, D(day))
        if oos and a["id"] == oos["act"]:  # planted: reported as started although its predecessor is not finished
            p = {"status": "ip", "pct": 10, "as": month_before(day), "af": "",
                 "rem": max(1, a["duration_wd"] - 2)}
        if p["status"] == "ns":
            continue
        rows.append(f'{a["id"]},{p["status"]},{p["pct"]},{p["as"]},{p["af"]},{p["rem"]}')
    return "\n".join(rows) + "\n"


@tool("planner.monthly-update-review")
def monthly_update(pid, f):
    now = f["status_at_data_date"]["data_date"]
    prev = month_before(now)
    oos = next((p for p in plants(pid, "planner.monthly-update-review") if p["kind"] == "out_of_sequence"), None)
    pr = f["project"]["id"]
    return {"project": f'{f["project"]["name"]} (fictional)', "key_milestone": f["activities"][-1]["id"],
            "activities_csv": _activities_csv(f), "rev03_progress_csv": _progress_csv(f, prev),
            "rev04_progress_csv": _progress_csv(f, now, oos),
            "dates": {"plan_start": f["contract"]["start_date"], "key_date": f["contract"]["baseline_completion_date"],
                      "rev03_data_date": prev, "rev04_data_date": now},
            "file_names": [f"{pr}-programme-logic.csv", f"{pr}-progress-{prev}.csv", f"{pr}-progress-{now}.csv"],
            "logic_mode": "ask", "float_threshold": 0, "example_dates": True, "timezone": "Europe/Berlin"}


import importlib.util as _ilu  # noqa: E402


def tool_module(rel: str, name: str):
    spec = _ilu.spec_from_file_location(name, ROOT.parent / "tools" / rel)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MATERIAL = [("concrete", "Ready-mix C30/37, formwork"), ("reinforcement", "B500B bars, cut and bent"),
            ("pipe", "Concrete pipes, bedding gravel"), ("manhole", "Precast manhole rings"), ("facade", "Unitised facade units"),
            ("drywall", "Metal studs, plasterboard"), ("screed", "Screed mix"), ("floor", "Floor panels / finishes"),
            ("ceiling", "Ceiling grid and tiles"), ("cabl", "Cable drums, trays"), ("hvac", "Ducts, units"),
            ("switch", "Switchgear panels"), ("transformer", "Power transformers"), ("generator", "Generator sets"),
            ("ups", "UPS modules, batteries"), ("chiller", "Chillers"), ("reinstatement", "Asphalt, sub-base"),
            ("backfill", "Selected fill"), ("waterproof", "Membrane, protection board"), ("excavation", "—"),
            ("pil", "Pile cages, concrete")]


def material_for(name: str) -> str:
    n = name.lower()
    return next((m for k, m in MATERIAL if k in n), "As per method statement")


@tool("planner.three-week-look-ahead")
def look_ahead(pid, f):
    la = tool_module("planner/three-week-look-ahead/calc.py", "la_calc_inputs")
    dd = f["status_at_data_date"]["data_date"]
    key = f["contract"]["baseline_completion_date"]
    pl = {p["kind"]: p for p in plants(pid, "planner.three-week-look-ahead")}
    nacts, rels = [], []
    for a in f["activities"]:
        p = progress_at(a, D(dd))
        x = {"id": a["id"], "name": a["name"], "dur": a["duration_wd"], "status": p["status"], "rem": p["rem"],
             "crew": None if a["milestone"] else a["crew"], "material": None if a["milestone"] else material_for(a["name"])}
        if p["as"]:
            x["as"] = p["as"]
        if p["af"]:
            x["af"] = p["af"]
        if p["status"] == "ip" and x["material"]:
            x["material_on_site"] = True  # work under way has its material delivered
        if a["milestone"]:
            x.update(kind="ms", finMs=True)
        if a["id"] == f["activities"][-1]["id"]:
            x["cstr"] = {"k": "FB", "d": key, "hard": True, "code": "FNLT"}
        if "missing_material" in pl and a["id"] == pl["missing_material"]["act"]:
            x["material"] = None
        nacts.append(x)
        rels += [{"from": q, "to": a["id"], "type": "FS", "lag": 0} for q in a["predecessors"]]
    net = {"plan_start": f["contract"]["start_date"], "data_date": dd, "dd_next": True, "activities": nacts, "relationships": rels}
    rows = la.recompute(net)
    stated = [r for r in rows if r["status"] != "complete"]
    if "stale_date" in pl:  # planted: the exported schedule states an early finish that the network does not give
        for r in stated:
            if r["id"] == pl["stale_date"]["act"]:
                r["early_finish"] = add_wd(D(r["early_finish"]), -pl["stale_date"]["shift"]).isoformat()
    keep = ("id", "name", "status", "milestone", "remaining_wd", "early_start", "early_finish", "total_float_wd", "crew", "material")
    # capacity per crew = the most gangs of that crew the baseline ever runs at once, x 5 days (the planned resource level)
    cap = {}
    for a in f["activities"]:
        s0, f0 = D(a["baseline_start"]), D(a["baseline_finish"])
        same = [b for b in f["activities"] if b["crew"] == a["crew"] and D(b["baseline_start"]) <= f0 and D(b["baseline_finish"]) >= s0]
        cap[a["crew"]] = max(cap.get(a["crew"], 0), 5 * len(same))
    return {"project": f'{f["project"]["name"]} (fictional)', "data_date": dd, "lookahead_weeks": 3, "key_date": key,
            "capacity_crew_days_per_week": cap, "activities": [{k: r[k] for k in keep} for r in stated], "network": net}


# ---- qs office ----------------------------------------------------------------------------------
def q(x) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def months_between(a: str, b: str) -> int:
    x, y = D(a), D(b)
    return (y.year - x.year) * 12 + y.month - x.month


@tool("qs-office.monthly-valuation-check")
def valuation(pid, f):
    now = f["status_at_data_date"]["data_date"]
    prev = month_before(now)
    pl = {p["kind"]: p for p in plants(pid, "qs-office.monthly-valuation-check")}
    works = ["item,description,unit,rate_eur,bill_qty,prev_certified_qty,claimed_qty,measured_qty"]
    for a in f["activities"]:
        if not a["valuation_line"] or not a["quantity"]:
            continue
        p0, p1 = progress_at(a, D(prev))["pct"], progress_at(a, D(now))["pct"]
        if p1 == 0:
            continue
        qty = a["quantity"]
        measured = round(qty * p1 / 100, 2)
        claimed = measured
        if "overclaim" in pl and a["id"] == pl["overclaim"]["act"]:
            claimed = round(qty * pl["overclaim"]["claimed_pct"] / 100, 2)
        works.append(",".join([a["id"], a["name"].replace(",", " "), a["unit"], f'{a["rate_eur"]:.2f}', q(qty),
                               q(round(qty * p0 / 100, 2)), q(claimed), q(measured)]))
    var = ["vo_id,description,unit,agreed_rate_or_lump_eur,prev_certified_qty,claimed_qty,measured_or_agreed_qty"]
    for c in f.get("changes", []):
        if D(c["instructed"]) > D(now):
            continue
        agreed = c["status"] == "agreed"
        prev_c = c["qty"] if agreed and D(c["instructed"]) <= D(prev) else 0
        var.append(",".join([c["id"], c["title"].replace(",", " "), c["unit"], f'{c["rate_eur"]:.2f}', q(prev_c), q(c["qty"]),
                             q(c["qty"] if agreed else 0)]))
    mos = ["mos_id,description,unit,rate_eur,prev_certified_qty,claimed_qty,inspected_qty"]
    for m in f.get("materials_on_site", []):
        insp = pl["mos_short"]["inspected"] if "mos_short" in pl and m["id"] == pl["mos_short"]["id_"] else m["qty"]
        mos.append(",".join([m["id"], m["description"].replace(",", " "), m["unit"], f'{m["rate_eur"]:.2f}', "0", q(m["qty"]), q(insp)]))
    app = months_between(f["contract"]["start_date"], now) + 1
    parties = f["parties"]
    return {"project": f["project"]["name"], "bundle": {
        "works": [dict(zip(works[0].split(","), r.split(","))) for r in works[1:]],
        "variations": [dict(zip(var[0].split(","), r.split(","))) for r in var[1:]],
        "materials": [dict(zip(mos[0].split(","), r.split(","))) for r in mos[1:]],
        "project": {"project": f'{f["project"]["name"]} (fictional)', "employer": parties["client"] + " (fictional)",
                    "contractor": parties["contractor"] + " (fictional)", "application_no": app, "valuation_date": now,
                    "previous_certificate_no": app - 1, "currency": "EUR, exclusive of VAT/USt",
                    "retention_rate": f'{f["contract"]["retention_percent"] / 100:.2f}'}}}


@tool("qs-office.quantity-reconciliation")
def quantity_recon(pid, f):
    now = D(f["status_at_data_date"]["data_date"])
    pl = {p["act"]: p for p in plants(pid, "qs-office.quantity-reconciliation")}
    items = []
    st = {"cp": "complete", "ip": "in_progress", "ns": "not_started"}
    for a in f["activities"]:
        if not a["valuation_line"] or not a["quantity"] or a["unit"] in ("ls", "month"):
            continue
        pr = progress_at(a, now)
        qty = a["quantity"]
        design, installed = qty, round(qty * pr["pct"] / 100, 2)
        p = pl.get(a["id"])
        if p and p["kind"] == "design_differs":
            design = p["design_qty"]
        if p and p["kind"] == "installed_over":
            installed = p["installed_qty"]
        items.append({"item": a["id"], "description": a["name"], "unit": a["unit"], "design_qty": q(float(design)),
                      "bill_qty": q(float(qty)), "installed_qty": q(float(installed)), "status": st[pr["status"]], "method": "none"})
    return {"project": f["project"]["name"], "bundle": {"items": items, "project": {
        "project": f'{f["project"]["name"]} (fictional)',
        "bands": {"m": "0.005", "m2": "0.005", "m3": "0.005", "t": "0.015", "nr": "exact", "wk": "exact"},
        "price_band": "0.10", "price_band_label": "VOB/B § 2 (3) style price conversation, not a measurement verdict"}}}


@tool("qs-office.budget-against-forecast")
def budget(pid, f):
    pl = {p["package"]: p for p in plants(pid, "qs-office.budget-against-forecast")}
    groups: dict[str, list[dict]] = {}
    for a in f["activities"]:
        if a["value_eur"]:
            groups.setdefault(a["wbs"], []).append(a)
    pk = []
    for i, (wbs, acts) in enumerate(groups.items(), 1):
        value = sum(a["value_eur"] for a in acts)
        earned = sum(a["value_eur"] * a["percent_complete"] / 100 for a in acts)
        prog = earned / value
        bud = round(value * 0.92, 2)  # cost budget = contract value less an 8 % margin (assumption)
        com = round(bud * 0.97, 2)  # packages are let (ordered) early, before their work starts
        inv = round(com * prog * 0.96, 2)
        p = pl.get(wbs)
        if p and p["kind"] == "overcommitted":
            com = round(bud * p["factor"], 2)
        if p and p["kind"] == "invoiced_ahead":
            inv = round(com * p["invoiced_share"], 2)
        pk.append({"package": f"P{i:02d}-{wbs.upper().replace(' ', '')[:6]}", "description": wbs, "budget_eur": f"{bud:.2f}",
                   "committed_eur": f"{com:.2f}", "invoiced_eur": f"{inv:.2f}", "qty_budget": "", "qty_installed": "", "unit": "",
                   "progress_basis": f"stated_{prog:.2f}"})
    risks = [{"risk_id": f"R-{c['id']}", "description": f"{c['title']} ({c['status']})",
              "allowance_eur": f"{c['qty'] * c['rate_eur']:.2f}", "status": "unaccepted"}
             for c in f.get("changes", []) if c["status"] != "agreed"]
    return {"project": f["project"]["name"], "bundle": {"packages": pk, "risks": risks, "project": {
        "project": f'{f["project"]["name"]} (fictional)', "cutoff_date": f["status_at_data_date"]["data_date"],
        "currency": "EUR, exclusive of VAT/USt", "divergence_flag_threshold": "0.10"}}}


# ---- site gate: one shared site diary per project ------------------------------------------------
# crew -> (party, trade, people, plant or None). Fictional subcontractors.
CREWS = {
    "nordtor-stormwater": {"_main": "Brenner und Vogt Tiefbau GmbH",
        "Site management": ("Brenner und Vogt Tiefbau GmbH", "Site staff", 3, None),
        "Earthworks": ("Erdbau Kranich GmbH", "Groundworkers", 4, "Excavator 25 t"),
        "Steel fixers": ("Eisenflechterei Moll GmbH", "Steel fixers", 6, None),
        "Concrete gang 1": ("Brenner und Vogt Tiefbau GmbH", "Concrete operatives", 7, "Concrete pump"),
        "Concrete gang 2": ("Brenner und Vogt Tiefbau GmbH", "Concrete operatives", 5, "Mobile crane"),
        "Pipe gang B": ("Rohrbau Seidel GmbH", "Pipe layers", 5, "Excavator 14 t"),
        "_default": ("Brenner und Vogt Tiefbau GmbH", "General operatives", 4, None)},
    "lindenhof-office": {"_main": "Asmus Hochbau GmbH",
        "Site management": ("Asmus Hochbau GmbH", "Site staff", 4, "Tower crane"),
        "Drywall": ("Trockenbau Petersen GmbH", "Drywall fitters", 12, None),
        "Flooring": ("Bodentechnik Arndt GmbH", "Floor layers", 6, None),
        "Roofing": ("Dachbau Liebig GmbH", "Roofers", 5, None),
        "Landscaping": ("Grünbau Hollmann GmbH", "Landscapers", 4, "Mini excavator"),
        "Facade": ("Fassadentechnik Rhein GmbH", "Facade fitters", 8, "Mobile crane"),
        "_default": ("Asmus Hochbau GmbH", "General operatives", 4, None)},
    "mainfeld-datacentre": {"_main": "Kessler Rao Bau GmbH",
        "Site management": ("Kessler Rao Bau GmbH", "Site staff", 6, None),
        "Precast erection": ("Fertigteilbau Nordhessen GmbH", "Erectors", 8, "Crawler crane 300 t"),
        "Steel fixers": ("Eisenflechterei Moll GmbH", "Steel fixers", 10, None),
        "Envelope": ("Hüllbau Krämer GmbH", "Cladding fitters", 8, "Mobile elevating work platform"),
        "Fit-out": ("Innenausbau Tessmer GmbH", "Fit-out operatives", 6, None),
        "HV": ("Netzbau Albrecht GmbH", "HV fitters", 4, None),
        "_default": ("Kessler Rao Bau GmbH", "General operatives", 4, None)},
}


def crew_of(pid, crew):
    c = CREWS[pid]
    return c.get(crew) or c["_default"]


def weather(day: _dt.date) -> dict:
    """Deterministic late-autumn weather for the demo (Germany, November): code-made, not a forecast."""
    k = day.toordinal()
    rain = k % 5 == 2
    return {"sky": "rain" if rain else ("overcast" if k % 3 else "dry, cloudy"), "temp": 2 + (k * 7) % 8, "rain": rain}


def working_days(end: str, n: int) -> list[_dt.date]:
    out, d = [], D(end)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= _dt.timedelta(days=1)
    return sorted(out)


def diary(pid: str, f: dict, days: list[_dt.date]) -> list[dict]:
    """One row per (day, activity at work): party, trade, people, hours, plant, quantity done that day, delay."""
    rows = []
    for day in days:
        w = weather(day)
        for a in f["activities"]:
            if a["milestone"] or a["unit"] == "month" or a["crew"] == "-":  # "-": off-site (e.g. a supplier's delivery)
                continue
            s0, f0 = D(a["forecast_start"]), D(a["forecast_finish"])
            if not (s0 <= day <= f0):
                continue
            party, trade, people, plant = crew_of(pid, a["crew"])
            real = wd_between(s0, f0)
            outdoor = a["wbs"] in ("Enabling", "Tank", "Sewer A", "Sewer B", "Outfall", "Substructure", "External", "Envelope", "Shell and core")
            delay = 2 if (w["rain"] and outdoor) else 0
            qty = None if a["unit"] == "ls" else round(a["quantity"] / max(1, real) * (8 - delay) / 8, 1)
            rows.append({"date": day.isoformat(), "party": party, "trade": trade, "people": people, "hours": 8,
                         "plant": plant, "op_h": 8 - delay if plant else 0, "idle_h": delay if plant else 0,
                         "idle_reason": "rain" if delay and plant else "", "activity_id": a["id"],
                         "activity": a["name"].replace(",", ""), "unit": a["unit"], "qty": qty, "delay_h": delay,
                         "delay_reason": "rain stopped outdoor work" if delay else "", "weather": w})
    return rows


def de_num(x) -> str:
    return f"{x:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") if isinstance(x, float) else str(x)


UNIT_SHOW = {"m2": "m²", "m3": "m³"}


@tool("site-gate.daily-site-report")
def daily_report(pid, f):
    day = D(f["status_at_data_date"]["data_date"])
    rows = diary(pid, f, [day])
    pl = {p["kind"]: p for p in plants(pid, "site-gate.daily-site-report")}
    w = weather(day)
    notes, head = [], ["date,party,trade,headcount,hours_each"]
    main = CREWS[pid]["_main"]
    parties = sorted({r["party"] for r in rows}, key=lambda x: (x != main, x))  # the main contractor's note first
    for k, party in enumerate(parties, 1):
        mine = [r for r in rows if r["party"] == party]
        nid = f"N-{f['project']['id'][:2].upper()}-{day.strftime('%m%d')}-{k:02d}"
        labour = [{"trade": r["trade"], "people": str(r["people"]), "hours_each": str(r["hours"]), "activity": r["activity"]} for r in mine]
        plant = [{"plant": r["plant"], "operating_h": str(r["op_h"]), "idle_h": str(r["idle_h"]), "idle_reason": r["idle_reason"]}
                 for r in mine if r["plant"]]
        work = [{"activity": r["activity"], "qty_raw": de_num(r["qty"]), "unit": UNIT_SHOW.get(r["unit"], r["unit"])}
                for r in mine if r["qty"] is not None]
        delays = [{"hours_raw": str(r["delay_h"]), "reason": r["delay_reason"], "plant": r["plant"] or "", "place": r["activity"]}
                  for r in mine if r["delay_h"]]
        dm = pl.get("delay_mismatch")
        if dm and any(r["activity_id"] == dm["act"] for r in mine):  # planted: a delay reported, the plant shows no idle time
            r = next(r for r in mine if r["activity_id"] == dm["act"])
            delays.append({"hours_raw": str(dm["hours"]), "reason": dm["reason"], "plant": r["plant"] or "", "place": r["activity"]})
        text = [f"{day.strftime('%d.%m.%Y')}, {mine[0]['activity']}."]
        if k == 1:  # one weather reading per site: the main contractor's note carries the site station reading
            text[0] += f" Wetter laut Baustellenstation 14:00: {w['sky']}, {w['temp']} °C."
        text += [f"{x['people']} {x['trade']} je {x['hours_each']} Stunden ({x['activity']})." for x in labour]
        text += [f"{x['plant']} {x['operating_h']} Betriebsstunden, {x['idle_h']} Stillstand." for x in plant]
        text += [f"Leistung: {x['qty_raw']} {x['unit']} {x['activity']}." for x in work]
        text += [f"Behinderung {x['hours_raw']} h: {x['reason']}." for x in delays]
        notes.append({"id": nid, "sent": f"{day.isoformat()} 16:30", "author": f"Polier, {party}", "party": party,
                      "zone": mine[0]["activity"], "labour": labour, "plant": plant, "work": work, "deliveries": [], "delays": delays,
                      "weather": {"place": "site station", "time": "14:00", "sky": w["sky"], "temp_raw": str(w["temp"]), "unit": "°C",
                                  "source": "labelled site logger", "labelled": True} if k == 1 else None,
                      "safety": "Toolbox 07:00, no injuries", "instructions": [],
                      "photos": [{"id": f"PHOTO-{day.strftime('%m%d')}{k:02d}", "caption": mine[0]["activity"]}],
                      "text": "\n".join(text)})
        for r in mine:
            n = r["people"]
            if "headcount_differs" in pl and r["activity_id"] == pl["headcount_differs"]["act"]:
                n = pl["headcount_differs"]["sheet_people"]
            head.append(f'{day.isoformat()},{party},{r["trade"]},{n},{r["hours"]}')
    return {"project": f["project"]["name"], "extracted": {"project": f["project"]["name"], "work_date": day.isoformat(), "notes": notes},
            "headcount_csv": "\n".join(head) + "\n"}


def site_week(pid: str, f: dict, tid: str) -> dict:
    """The last full week before the data date, as the site files of that week (shared by the two weekly tools)."""
    dd = D(f["status_at_data_date"]["data_date"])
    mon = dd - _dt.timedelta(days=dd.weekday() + 7)
    days = [mon + _dt.timedelta(days=i) for i in range(5)]
    rows = diary(pid, f, days)
    pl = {p["kind"]: p for p in plants(pid, tid)}
    lab = ["date,party,trade,activity,people,hours_each"]
    pla = ["date,party,plant,activity,operating_h,idle_h,idle_reason"]
    for r in rows:
        mh = pl.get("missing_hours")
        hours = "" if mh and r["activity_id"] == mh["act"] and r["date"] == days[mh["day"]].isoformat() else r["hours"]
        lab.append(f'{r["date"]},{r["party"]},{r["trade"]},{r["activity"]},{r["people"]},{hours}')
        if r["plant"]:
            reason = r["idle_reason"]
            if "idle_no_reason" in pl and r["activity_id"] == pl["idle_no_reason"]["act"] and r["date"] == days[pl["idle_no_reason"]["day"]].isoformat():
                pla.append(f'{r["date"]},{r["party"]},{r["plant"]},{r["activity"]},{8 - pl["idle_no_reason"]["idle"]},{pl["idle_no_reason"]["idle"]},')
                continue
            pla.append(f'{r["date"]},{r["party"]},{r["plant"]},{r["activity"]},{r["op_h"]},{r["idle_h"]},{reason}')
    qty, units = {}, {}
    for r in rows:
        if r["qty"] is not None:
            qty[r["activity"]] = round(qty.get(r["activity"], 0) + r["qty"], 1)
            units[r["activity"]] = r["unit"]
    dl = ["date,signed,people,labour_h,plant_op_h,plant_idle_h,delay_h,delay_notes"]
    for d in days:
        rr = [r for r in rows if r["date"] == d.isoformat()]
        people = sum(r["people"] for r in rr)
        hours = sum(r["people"] * r["hours"] for r in rr)
        if "daily_total_differs" in pl and d == days[pl["daily_total_differs"]["day"]]:
            people += pl["daily_total_differs"]["extra_people"]
            hours += 8 * pl["daily_total_differs"]["extra_people"]
        signed = "no" if "unsigned_day" in pl and d == days[pl["unsigned_day"]["day"]] else "yes"
        notes = "; ".join(sorted({f'{r["plant"]} idle {r["idle_h"]} h {r["idle_reason"]}' for r in rr if r["idle_h"]}))
        dl.append(f'{d.isoformat()},{signed},{people},{hours},'
                  f'{sum(r["op_h"] for r in rr)},{sum(r["idle_h"] for r in rr)},{sum(r["idle_h"] for r in rr)},"{notes}"')
    plan = ["period_start,period_end,activity,zone,planned_qty,unit"]
    quantities = []
    for act, total in qty.items():
        a = next(x for x in f["activities"] if x["name"].replace(",", "") == act)
        planned = round(a["quantity"] / max(1, a["duration_wd"]) * 5, 1)
        plan.append(f'{days[0].isoformat()},{days[-1].isoformat()},{act},{a["wbs"]},{planned},{a["unit"]}')
        for r in rows:
            if r["activity"] == act and r["qty"] is not None:
                unit = r["unit"]
                if "unit_mismatch" in pl and a["id"] == pl["unit_mismatch"]["act"] and r["date"] == days[pl["unit_mismatch"]["day"]].isoformat():
                    unit = pl["unit_mismatch"]["unit"]
                quantities.append({"date": r["date"], "activity": act, "qty": str(r["qty"]), "unit": unit})
    photos = ["date,photo_id,named_in,caption_as_filed"]
    for d in days:
        for k, r in enumerate([r for r in rows if r["date"] == d.isoformat()][:2], 1):
            photos.append(f'{d.isoformat()},PHOTO-{d.strftime("%m%d")}{k:02d},DSR-{d.isoformat()},{r["activity"]}')
    return {"days": days, "labour_csv": "\n".join(lab) + "\n", "plant_csv": "\n".join(pla) + "\n",
            "quantities_csv": "activity,actual_qty,unit\n" + "".join(f"{a},{v},{units[a]}\n" for a, v in qty.items()),
            "dailies_csv": "\n".join(dl) + "\n", "plan_csv": "\n".join(plan) + "\n", "photos_csv": "\n".join(photos) + "\n",
            "quantities": quantities}


@tool("site-gate.labour-and-plant-records")
def labour_plant(pid, f):
    w = site_week(pid, f, "site-gate.labour-and-plant-records")
    crews = [c for k, c in CREWS[pid].items() if not k.startswith("_")] + [CREWS[pid]["_default"]]
    return {"project": f["project"]["name"], **{k: w[k] for k in ("labour_csv", "plant_csv", "quantities_csv", "dailies_csv",
                                                                   "plan_csv", "photos_csv", "quantities")},
            "known_trades": sorted({c[1] for c in crews}), "known_plants": sorted({c[3] for c in crews if c[3]})}


@tool("site-gate.weekly-progress-report")
def weekly_report(pid, f):
    w = site_week(pid, f, "site-gate.weekly-progress-report")
    return {"project": f["project"]["name"], **{k: w[k] for k in ("plan_csv", "dailies_csv", "photos_csv", "quantities")}}


# ---- buyer ----------------------------------------------------------------------------------------
# package -> (activity it feeds, design, submittal, fabrication, delivery days, float days, leads confirmed)
# Data-centre lead times from SOURCES.md: switchgear 52-84 weeks, large transformers about 128 weeks, generators over 18 months.
PACKAGES = {
    "nordtor-stormwater": [
        ("PKG-ME-01", "Penstocks and screens", "N019", 10, 15, 70, 7, 5, "yes"),
        ("PKG-PC-01", "Precast manholes DN 1500", "N041", 5, 10, 28, 5, 5, "yes"),
        ("PKG-VX-01", "Vortex flow-control valve", "N050", 15, 15, 56, 7, 5, "no"),
        ("PKG-AC-01", "Access covers and vents", "N020", 5, 10, 35, 5, 5, "yes"),
    ],
    "lindenhof-office": [
        ("PKG-LF-01", "Passenger lifts", "L033", 20, 20, 120, 10, 10, "yes"),
        ("PKG-BM-01", "Building management system", "L034", 15, 15, 40, 5, 5, "yes"),
        ("PKG-SN-01", "Sanitary ware", "L047", 5, 10, 21, 5, 5, "yes"),
        ("PKG-DR-01", "Door sets and ironmongery", "L044", 10, 15, 35, 5, 5, "no"),
        ("PKG-CL-01", "Suspended ceiling system", "L043", 5, 10, 28, 5, 5, "yes"),
    ],
    "mainfeld-datacentre": [
        ("PKG-GN-01", "Standby generators 2.5 MVA", "M024", 20, 20, 550, 14, 10, "no"),
        ("PKG-CR-01", "Computer-room air handlers", "M031", 10, 15, 120, 10, 10, "yes"),
        ("PKG-FS-01", "Gas suppression system", "M040", 10, 15, 60, 7, 10, "yes"),
        ("PKG-BM-01", "Building and power management controls", "M041", 15, 15, 60, 7, 10, "yes"),
    ],
}


# Only packages still to be ordered are on the schedule (orders already placed are tracked elsewhere).


@tool("buyer.procurement-schedule")
def procurement(pid, f):
    by = {a["id"]: a for a in f["activities"]}
    pk = []
    for pkg, name, act, de, su, fa, dl, fl, conf in PACKAGES[pid]:
        a = by[act]
        pk.append({"package_id": pkg, "name": name, "activity": f'{act} {a["name"]}', "need_by": a["forecast_start"],
                   "design_days": de, "submittal_days": su, "fabrication_days": fa, "delivery_days": dl, "float_days": fl,
                   "leads_confirmed": conf})
    return {"project": f["project"]["name"], "as_of": f["status_at_data_date"]["data_date"], "long_lead_days": 84, "packages": pk}


# package, scope rows (item, description, qty, unit, short, base rate), allowances for gaps, three quoters with price factors
QUOTES = {
    "nordtor-stormwater": ("precast manholes and chambers (route A and B)", [
        ("PM-01", "Precast manhole DN 1000, supply", 26, "nr", "DN 1000 manholes", 2300.0),
        ("PM-02", "Precast manhole DN 1500, supply", 12, "nr", "DN 1500 manholes", 3700.0),
        ("PM-03", "Covers and frames class D400", 38, "nr", "covers", 420.0),
        ("PM-04", "Delivery to site and crane offloading", 1, "ls", "delivery", 9500.0),
        ("PM-05", "Design of chamber reinforcement", 1, "ls", "design", 6000.0)],
        {"PM-04": "9500.00", "PM-05": "6000.00"},
        [("Betonwerk Ostheim", 1.00), ("Fertigteile Brandau", 0.94), ("Schachtbau Lindner", 1.07)]),
    "lindenhof-office": ("drywall partitions package", [
        ("DW-01", "Metal stud partitions, double-boarded", 9800, "m2", "partitions", 58.0),
        ("DW-02", "Acoustic upgrade to meeting rooms", 420, "m2", "acoustic upgrade", 34.0),
        ("DW-03", "Fire stopping at penetrations", 1, "ls", "fire stopping", 24000.0),
        ("DW-04", "Access towers and working platforms", 1, "ls", "access", 11000.0),
        ("DW-05", "Mobilisation and welfare share", 1, "ls", "mobilisation", 6500.0)],
        {"DW-03": "24000.00", "DW-04": "11000.00", "DW-05": "6500.00"},
        [("Trockenbau Petersen", 1.00), ("Innenwand Kühn", 0.93), ("Ausbau Sörensen", 1.05)]),
    "mainfeld-datacentre": ("standby generator package", [
        ("GN-01", "Generator set 2.5 MVA, containerised", 6, "nr", "generator sets", 1050000.0),
        ("GN-02", "Load-bank testing and commissioning", 1, "ls", "load-bank test", 85000.0),
        ("GN-03", "Delivery, offloading and setting in place", 1, "ls", "delivery", 60000.0),
        ("GN-04", "Exhaust stacks and silencers", 6, "nr", "exhaust stacks", 38000.0),
        ("GN-05", "Five-year maintenance and warranty", 1, "ls", "warranty", 240000.0)],
        {"GN-02": "85000.00", "GN-04": "228000.00", "GN-05": "240000.00"},
        [("Aggregatebau Hessen", 1.00), ("PowerGen Werke Süd", 0.95), ("Notstrom Rheinmain", 1.04)]),
}


@tool("buyer.quote-levelling")
def quote_levelling(pid, f):
    package, scope, allowances, quoters = QUOTES[pid]
    pl = plants(pid, "buyer.quote-levelling")
    quotes = []
    for qi, (name, factor) in enumerate(quoters):
        for item, desc, qty, unit, short, rate in scope:
            p = next((x for x in pl if x["quoter"] == name and x["item"] == item), None)
            r = round(rate * factor, 2)
            row = {"quoter": name, "item": item, "status": "included", "qty": str(qty), "rate": f"{r:.2f}", "amount": f"{qty * r:.2f}"}
            if p and p["kind"] == "excluded":
                row.update(status="excluded", qty=None, rate=None, amount="0.00")
            elif p and p["kind"] == "silent":
                row.update(status="silent", qty=None, rate=None, amount="0.00")
            elif p and p["kind"] == "qty_short":
                row.update(qty=str(p["qty"]), amount=f'{p["qty"] * r:.2f}')
            elif p and p["kind"] == "arithmetic":
                row.update(amount=f'{qty * r + p["add"]:.2f}')
            quotes.append(row)
    return {"project": f["project"]["name"], "package": package, "currency": "EUR",
            "scope": [{"item": i, "description": d, "qty": str(q_), "unit": u, "short": sh} for i, d, q_, u, sh, _ in scope],
            "allowances": allowances, "quotes": quotes}


# supply order per project: supplier, activity whose quantities it feeds, lines (line, description, unit, rate, qty per activity unit)
POS = {
    "nordtor-stormwater": ("PO-NT-2214", "Transportbeton Eschenau GmbH", "N016", [
        ("L1", "Ready-mix C30/37 XC4 XF1", "m3", 198.0, 1.0), ("L2", "Superplasticiser additive", "m3", 5.5, 1.0),
        ("L3", "Concrete pump hire per pour", "ls", 950.0, None)]),
    "lindenhof-office": ("PO-LH-3108", "Estrichwerk Wieland KG", "L041", [
        ("L1", "Cement screed CT-C25-F4, pumped", "m2", 14.2, 1.0), ("L2", "Edge insulation strip", "m", 0.9, 0.6),
        ("L3", "Screed pump per day", "ls", 480.0, None)]),
    "mainfeld-datacentre": ("PO-MF-0457", "Stahlhandel Taunus GmbH", "M007", [
        ("L1", "Reinforcing steel B500B, cut and bent", "t", 865.0, 1.0), ("L2", "Couplers M20", "nr", 7.8, 12.0),
        ("L3", "Delivery per load", "ls", 420.0, None)]),
}


@tool("buyer.po-invoice-matching")
def po_matching(pid, f):
    po_id, supplier, act, lines = POS[pid]
    a = next(x for x in f["activities"] if x["id"] == act)
    pl = {p["kind"]: p for p in plants(pid, "buyer.po-invoice-matching")}
    days = working_days(f["status_at_data_date"]["data_date"], 20)
    rows = [r for r in diary(pid, f, days) if r["activity_id"] == act]
    weeks: dict[str, float] = {}
    as_of = D(f["status_at_data_date"]["data_date"])
    for r in rows:  # one delivery per week: the week's quantity, delivered on the Monday; invoiced by the Thursday
        d = D(r["date"]); mon = (d - _dt.timedelta(days=d.weekday())).isoformat()
        if D(mon) + _dt.timedelta(days=3) > as_of:
            continue
        weeks[mon] = round(weeks.get(mon, 0) + (r["qty"] or a["quantity"] / max(1, a["duration_wd"])), 1)
    po_lines = [{"line": ln, "description": desc, "unit": unit, "qty": q(round(a["quantity"] * per, 1)) if per else str(len(weeks) + 2),
                 "rate": f"{rate:.2f}"} for ln, desc, unit, rate, per in lines]
    dns, invs = [], []
    for k, (mon, wq) in enumerate(sorted(weeks.items()), 1):
        dn = f"DN-{po_id[3:5]}{k:03d}"
        inv = f"RE-{po_id[3:5]}-{k:04d}"
        inv_date = (D(mon) + _dt.timedelta(days=3)).isoformat()
        for ln, desc, unit, rate, per in lines:
            qty = round(wq * per, 1) if per else 1
            dns.append({"dn": dn, "date": mon, "line": ln, "qty": q(float(qty))})
            iq, ir = qty, rate
            if "price_up" in pl and k == pl["price_up"]["delivery"] and ln == pl["price_up"]["line"]:
                ir = pl["price_up"]["rate"]
            if "qty_over" in pl and k == pl["qty_over"]["delivery"] and ln == pl["qty_over"]["line"]:
                iq = round(qty + pl["qty_over"]["extra"], 1)
            invs.append({"invoice": inv, "date": inv_date, "line": ln, "qty": q(float(iq)), "rate": f"{ir:.2f}",
                         "amount": f"{iq * ir:.2f}"})
    if "duplicate" in pl:  # the same invoice sent again a day later
        first = [x for x in invs if x["invoice"] == invs[0]["invoice"]]
        invs += [{**x, "date": (D(x["date"]) + _dt.timedelta(days=1)).isoformat()} for x in first]
    return {"project": f["project"]["name"], "as_of": f["status_at_data_date"]["data_date"],
            "po": {"po": po_id, "supplier": supplier, "currency": "EUR", "price_tolerance": "0.01", "lines": po_lines},
            "delivery_notes": dns, "invoices": invs}


# ---- contracts ------------------------------------------------------------------------------------
def person(f, role_word):
    return next(p for p in f["people"] if role_word.lower() in p["role"].lower())


def change_sources(f: dict) -> dict:
    """One source document per change, written from the facts: agreed = engineer's instruction, pending = contractor's
    letter, disputed = progress-meeting minutes. Returns {change id: (source id, type, text)}."""
    out, pr = {}, f["project"]["id"][:2].upper()
    par = f["parties"]
    for k, c in enumerate(f.get("changes", []), 1):
        d = D(c["instructed"]).strftime("%d %B %Y")
        unit = {"m2": "m²", "m3": "m³"}.get(c["unit"], c["unit"])
        qty = f'{c["qty"]:,}'.replace(",", " ") if c["unit"] != "ls" else "one lump sum"
        if c["status"] == "agreed":
            sid = f"ENG-{pr}{k:02d}"
            txt = (f'{par["engineer"]}  |  instruction {sid}  |  {d}\n{f["project"]["name"]}  [fictional]\n\n'
                   f'You are instructed to carry out the following: {c["title"]} (activity {c["activity"]}), '
                   f'quantity {qty} {unit}, to be valued at the agreed rate.\n')
            out[c["id"]] = (sid, "instruction", txt)
        elif c["status"] == "pending":
            sid = f"C-{pr}{k:02d}"
            txt = (f'{par["contractor"]}  |  letter {sid}  |  {d}\n{f["project"]["name"]}  [fictional]\n\n'
                   f'We record a change: {c["title"]} (activity {c["activity"]}), estimated quantity {qty} {unit}. '
                   f'We ask for the Engineer\'s instruction.\n')
            out[c["id"]] = (sid, "letter", txt)
        else:
            sid = f"MOM-{pr}{k:02d}"
            txt = (f'Progress meeting minutes {sid}  |  {d}\n{f["project"]["name"]}  [fictional]\n\n'
                   f'Item {k}.1: {c["title"]} (activity {c["activity"]}). The contractor claims {qty} {unit} as a change; '
                   f'the client\'s representative does not accept that this is a change. Not agreed.\n')
            out[c["id"]] = (sid, "minutes", txt)
    return out


@tool("contracts.change-register")
def change_register(pid, f):
    pl = {p["change"]: p for p in plants(pid, "contracts.change-register")}
    src = change_sources(f)
    by = {a["id"]: a for a in f["activities"]}
    rates, prod, cands, files = ["item_code,description,unit,rate_eur"], ["item_code,unit,units_per_working_day"], [], []
    for k, c in enumerate(f.get("changes", []), 1):
        sid, typ, _ = src[c["id"]]
        code = f'{c["id"]}-{c["unit"].upper()}'
        rates.append(f'{code},{c["title"].replace(",", " ")},{c["unit"]},{c["rate_eur"]:.2f}')
        a = by[c["activity"]]
        per_day = round(a["quantity"] / max(1, a["duration_wd"]), 2) if a["unit"] == c["unit"] else (1 if c["unit"] in ("ls", "nr", "wk") else 50)
        prod.append(f'{code},{c["unit"]},{per_day}')
        cand = {"change_id": f"CR-{k:03d}", "description": c["title"], "sources": [{"id": sid, "date": c["instructed"], "ref": ""}],
                "quantity": str(c["qty"]), "unit": c["unit"], "item_code": code,
                "clause_label": "VOB/B § 2 (5)" if c["status"] == "agreed" else "VOB/B § 2 (6)"}
        p = pl.get(c["id"])
        if p and p["kind"] == "no_quantity":
            cand.update(quantity=None)
        if p and p["kind"] == "unit_mismatch":
            cand.update(unit=p["unit"])
        cands.append(cand)
        files.append({"source_id": sid, "date": c["instructed"], "type": typ, "file": f"{sid}.txt"})
    dd = f["status_at_data_date"]["data_date"]
    return {"project": f["project"]["name"], "source_texts": {v[0]: v[2] for v in src.values()},
            "rates_csv": "\n".join(rates) + "\n", "productivity_csv": "\n".join(prod) + "\n",
            "desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True,
            "replay": {"gather": {"files": files, "missing": []},
                       "normalise": {"desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True, "candidates": cands},
                       "study": {"rows": [{"change_id": c["change_id"], "action": "new"} for c in cands]}}}


# hindrance events per project: (event id, description, awareness date, stated in (doc id), notice already sent)
EVENTS = {
    "nordtor-stormwater": [
        ("EV-01", "Groundwater above the design level in the tank excavation", "2026-06-15", "SITE-NT-0615", "yes"),
        ("EV-02", "Telecom duct not shown on the utility drawings", "2026-04-14", "C-NT03", "yes"),
        ("EV-03", "Contaminated soil (class Z2) found in the tank excavation", "2026-07-16", "SITE-NT-0716", "no"),
        ("EV-04", "Client instruction to widen the access road", "2026-08-03", "MOM-NT05", "yes")],
    "lindenhof-office": [
        ("EV-01", "Late layout drawings for floors 3 and 4 from the client", "2026-09-21", "SITE-LH-0921", "no"),
        ("EV-02", "Late approval of the facade colour sample", "2026-05-04", "C-LH03", "yes"),
        ("EV-03", "Client request for extra floor boxes", "2026-08-17", "ENG-LH02", "yes")],
    "mainfeld-datacentre": [
        ("EV-01", "Grid operator moves the connection date for the 110 kV supply", "2026-10-05", "C-MF01", "no"),
        ("EV-02", "Unsuitable ground at the piling area", "2026-06-03", "SITE-MF-0603", "yes"),
        ("EV-03", "Client change to the UPS topology", "2026-09-21", "MOM-MF03", "yes")],
}


@tool("contracts.notice-deadline-tracking")
def notices(pid, f):
    rp = json.loads((ROOT.parent / "tools" / "contracts" / "notice-deadline-tracking" / "fixtures" / "rule-packs.json").read_text())
    pack = f["contract"]["notice_rule_pack"]
    dd = f["status_at_data_date"]["data_date"]
    rows, ev, texts = ["event_id,description,awareness_date,awareness_stated_in,rule_pack,notice_already_sent"], [], {}
    for eid, desc, aw, doc, sent in EVENTS[pid]:
        stated = f"{doc} ({aw})"
        rows.append(f"{eid},{desc},{aw},{stated},{pack},{sent}")
        ev.append({"event_id": eid, "description": desc, "awareness_date": aw, "awareness_stated_in": stated, "rule_pack": pack,
                   "notice_already_sent": sent})
        texts[doc] = (f'{doc}  |  {D(aw).strftime("%d %B %Y")}\n{f["project"]["name"]}  [fictional]\n\n'
                      f'On {D(aw).strftime("%d %B %Y")}: {desc}. The work is hindered.\n')
    return {"project": f["project"]["name"], "events_csv": "\n".join(rows) + "\n", "rule_packs": rp, "source_texts": texts,
            "desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True,
            "replay": {"gather": {"files": [{"source_id": d, "file": f"{d}.txt"} for d in texts], "rule_packs_loaded": sorted(rp),
                                  "notices_already_sent": [e["event_id"] for e in ev if e["notice_already_sent"] == "yes"],
                                  "desk_date": dd, "timezone": "Europe/Berlin"},
                       "normalise": {"desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True, "events": ev},
                       "study": {"clocks_to_run": [{"event_id": e["event_id"], "clocks": ["no_fixed_day_count"]} for e in ev]}}}


# delay event per project: (event id, name, withheld activity, window = working days at the start of its real run, plant standing)
DELAY = {
    "nordtor-stormwater": ("EV-01", "Groundwater above the design level in the tank excavation", "N012", 18, "Excavator 25 t", 1450.0),
    "lindenhof-office": ("EV-01", "Late layout drawings for floors 3 and 4 from the client", "L040", 12, "Tower crane", 1250.0),
    "mainfeld-datacentre": ("EV-02", "Unsuitable ground at the piling area", "M004", 6, "Piling rig", 3900.0),
}


@tool("contracts.delay-claim-build-up")
def delay_claim(pid, f):
    eid, name, act, wd, plant, plant_rate = DELAY[pid]
    pl = {p["kind"]: p for p in plants(pid, "contracts.delay-claim-build-up")}
    by = {a["id"]: a for a in f["activities"]}
    a = by[act]
    start = D(a["forecast_start"])
    w0, w1 = start, add_wd(start, wd - 1)
    prog = ["activity_id,name,duration_wd,planned_start,planned_finish,predecessor"]
    for x in f["activities"]:
        prog.append(f'{x["id"]},{x["name"].replace(",", " ")},{x["duration_wd"]},{x["baseline_start"]},{x["baseline_finish"]},'
                    f'"{",".join(x["predecessors"])}"')
    prelim = next(x for x in f["activities"] if x["unit"] == "month")
    day_rate = round(prelim["rate_eur"] / 21.7, 2)
    rates = ["item,unit,rate_eur,source", f"Site preliminaries (time-related),working_day,{day_rate:.2f},{prelim['id']} monthly rate / 21.7",
             f"{plant} standing,working_day,{plant_rate:.2f},plant-hire-sheet", "Head-office overhead,working_day,,not in file"]
    days = [w0]
    while days[-1] < w1:
        days.append(add_wd(days[-1], 1))
    rec_days = days[: pl["records_short"]["days"]] if "records_short" in pl else days
    site = ["date,resource,status"] + [f"{d.isoformat()},{plant},standing - {name.lower()}" for d in rec_days]
    doc = next((e[3] for e in EVENTS[pid] if e[0] == eid), f"C-{eid}")
    aw = next((e[2] for e in EVENTS[pid] if e[0] == eid), w0.isoformat())
    dd = f["status_at_data_date"]["data_date"]
    case = {"desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True,
            "programme_ref": f'{f["project"]["id"]} baseline ({f["contract"]["start_date"]})', "calendar": "lab-weekdays-no-holidays-v1",
            "method": "TIA-single-event-lab-v1", "notice_status": "sent" if any(e[0] == eid and e[4] == "yes" for e in EVENTS[pid]) else "not sent",
            "letters": [f"{doc} ({aw})"], "calendar_notes": []}
    event = {"event_id": eid, "name": name, "withholds_activity": act, "window_start": w0.isoformat(), "window_finish": w1.isoformat(),
             "unit": "working_day", "stated_in": [f"{doc} ({aw})", f"SITE-{act} ({w0.isoformat()})"],
             "site_record_id": f"SITE-{act}"}
    return {"project": f["project"]["name"], "programme_csv": "\n".join(prog) + "\n", "event": event,
            "cost_rates_csv": "\n".join(rates) + "\n", "site_records_csv": "\n".join(site) + "\n", "case_input": case,
            "desk_date": dd, "timezone": "Europe/Berlin", "example_dates": True,
            "replay": {"gather": {"files": ["programme.csv", "event.json", "cost-rates.csv", f"SITE-{act}.csv"],
                                  "missing": ["head-office overhead rate", "disruption records"]},
                       "normalise": case,
                       "study": {"method": "TIA-single-event-lab-v1", "affected_activities": [{"activity": act, "record": f"SITE-{act}"}],
                                 "questions": ["Is a head-office overhead rate available?", "Are disruption records available?"]}}}


# ---- meeting room ---------------------------------------------------------------------------------
def _mr(f):
    """Shared bits: prefix, people, the activity in progress (not prelims), a pending and a disputed change."""
    pr = f["project"]["id"][:2].upper()
    ppl = f["people"]
    ip = [a for a in f["activities"] if a["status"] == "in_progress" and a["wbs"] != "Prelims"]
    ch = f.get("changes", [])
    pend = next(c for c in ch if c["status"] == "pending")
    disp = next(c for c in ch if c["status"] == "disputed")
    return pr, ppl, ip, pend, disp


# each project's last progress meeting before the data date (the chair steps follow the actions found in the minutes)
MEETING = {"nordtor-stormwater": 14, "lindenhof-office": 12, "mainfeld-datacentre": 21}


@tool("meeting-room.minutes-action-tracker")
def minutes(pid, f):
    """Progress meeting <m> on 2 Nov 2026 (m from MEETING). <m>.1 closed on time, <m>.2 closed late, <m>.3 no reply
    (plant), <m>.4 reply says still open (plant), <m>.5 not yet due."""
    pr, ppl, ip, pend, disp = _mr(f)
    m = MEETING[pid]
    eng, cl = ppl[4], ppl[5]
    a1, a4 = ip[0], ip[-1]
    acts = [(f"{m}.1", "Contractor", "2026-11-09", f"Contractor to issue the revised method statement for {a1['name']} by 2026-11-09."),
            (f"{m}.2", "Engineer", "2026-11-13", f"Engineer to confirm the instruction for {pend['title'].lower()} by 2026-11-13."),
            (f"{m}.3", "Client", "2026-11-16", f"Client to give a decision on {disp['title'].lower()} by 2026-11-16."),
            (f"{m}.4", "Contractor", "2026-11-06", f"Contractor to close out NCR-{pr}-0007 at {a4['name']} by 2026-11-06."),
            (f"{m}.5", "Contractor", "2026-12-04", "Contractor to issue the next interim payment application by 2026-12-04.")]
    mid = f"{pr}-MOM-{m:04d}"
    text = "\n".join(f"Action {i} \u2014 {q}" for i, _o, _d, q in acts) + \
        "\nItem 6.2 (discussion only, not listed under Actions): The weather outlook for December was discussed."
    docs = [{"id": f"{pr}-LET-0412", "date": "2026-11-06", "kind": "letter",
             "text": f"Please find attached the revised method statement for {a1['name']}, issued in response to Action {m}.1 of Progress Meeting {m}."},
            {"id": f"{pr}-LET-0419", "date": "2026-11-18", "kind": "letter",
             "text": f"We confirm the instruction for {pend['title'].lower()}, in response to Action {m}.2."},
            {"id": f"{pr}-NCR-0007", "date": "2026-11-30", "kind": "register",
             "text": f"{pr}-NCR-0007 at {a4['name']}, status open, target close 2026-11-06."}]
    matches = [{"action_id": f"{m}.1", "doc_id": docs[0]["id"], "completes": True, "quote": docs[0]["text"]},
               {"action_id": f"{m}.2", "doc_id": docs[1]["id"], "completes": True, "quote": docs[1]["text"]},
               {"action_id": f"{m}.4", "doc_id": docs[2]["id"], "completes": False, "quote": "status open, target close 2026-11-06"}]
    return {"project": f["project"]["name"], "as_of": f["status_at_data_date"]["data_date"],
            "minutes": {"id": mid, "date": "2026-11-02", "chair": eng["name"], "text": text}, "documents": docs,
            "replay": {"read_minutes": {"actions": [{"id": i, "owner": o, "due": d, "quote": q} for i, o, d, q in acts],
                                        "skipped": [{"item": "6.2", "reason": "discussion only: no owner, no due date"}]},
                       "match_replies": {"matches": matches}}}


@tool("meeting-room.decision-trail")
def trail(pid, f):
    """What was agreed about the disputed change? Nordtor and Mainfeld: in-principle agreement plus the contractor's
    statement of intent, no written instruction (plant). Lindenhof: instruction on file but no minutes in the set (plant)."""
    pr, ppl, ip, pend, disp = _mr(f)
    t = disp["title"].lower()
    p = plants(pid, "meeting-room.decision-trail")[0]
    d0 = D(disp["instructed"])
    day = lambda n: add_wd(d0, n).isoformat()
    docs, cls = [], []

    def add(i, date, kind, text, c, quote=None):
        docs.append({"id": i, "date": date, "kind": kind, "text": text})
        cls.append({"id": i, "class": c, "quote": quote or text.split(". ")[0] + ("" if text.split(". ")[0].endswith(".") else ".")})
    add(f"{pr}-LET-0{300 + 1}", day(-10), "letter", f"We propose to carry out the {t} and ask for the Engineer's instruction. Our price follows.", "proposal")
    if p["kind"] == "no_instruction":
        add(f"{pr}-MOM-0009", day(-5), "minutes", f"Agreed in principle: the {t} goes ahead, subject to the Engineer's written instruction and a priced offer under VOB/B \u00a7 2 (6).", "in_principle",
            f"Agreed in principle: the {t} goes ahead, subject to the Engineer's written instruction and a priced offer under VOB/B \u00a7 2 (6).")
        add(f"{pr}-EML-0233", day(-3), "email", f"Please send the priced offer for the {t}. No instruction is given until we have reviewed it.", "qualification")
        add(f"{pr}-EML-0251", day(2), "email", f"We will start the {t} on Monday, as agreed at Progress Meeting 9.", "statement_of_intent")
    else:
        add(f"{pr}-INS-0014", day(-4), "instruction", f"You are instructed to carry out the {t} under VOB/B \u00a7 1 (4). The price is to be agreed under \u00a7 2 (6).", "instruction")
        add(f"{pr}-EML-0240", day(-2), "email", f"We confirm receipt of instruction {pr}-INS-0014 for the {t}. Work starts on Monday.", "confirmation")
    return {"project": f["project"]["name"], "topic": f"What was agreed about the {t}?", "as_of": f["status_at_data_date"]["data_date"],
            "documents": docs, "replay": {"classification": cls}}


@tool("meeting-room.handover-pack")
def handover(pid, f):
    """The site manager hands one package to the planner. Plants: an RFI 21+ days overdue, an NCR marked closed with no
    close date, and an as-built record that is expected but not in the file."""
    pr, ppl, ip, pend, disp = _mr(f)
    a = ip[-1]
    pkg = f"{pr}-{a['wbs'].upper().replace(' ', '-')}"
    rows = {
        "RFI": [(f"{pr}-RFI-0088", f"Setting-out detail at {a['name']}", "open", "2026-10-26", "2026-11-09", None, "Engineer"),
                (f"{pr}-RFI-0071", f"Embedded items at {a['name']}", "closed", "2026-09-14", "2026-09-28", "2026-09-25", "Engineer")],
        "NCR": [(f"{pr}-NCR-0009", f"Cover to reinforcement below specification at {a['name']}", "closed", "2026-10-12", "2026-10-30", None, "Contractor"),
                (f"{pr}-NCR-0011", f"Damaged edge protection at {a['name']}", "open", "2026-11-10", "2026-11-20", None, "Contractor")],
        "Submittal": [(f"{pr}-SUB-0130", f"Method statement for {a['name']}, revision 2", "pending review", "2026-11-23", "2026-12-07", None, "Engineer review")],
        "Variation proposal": [(f"{pr}-VOP-{pend['id']}", pend["title"], "pending", pend["instructed"], None, None, "Engineer")],
    }
    regs, documents, quotes = {}, [], {}
    for reg, rs in rows.items():
        regs[reg] = []
        for i, title, st, iss, due, clo, own in rs:
            regs[reg].append({"id": i, "title": title, "status": st, "issued": iss, "due": due, "closed_on": clo, "owner": own, "package": pkg})
            txt = f"{title}. Status {st}, issued {iss}" + (f", due {due}" if due else "") + (f", closed {clo}" if clo else "") + "."
            documents.append({"id": i, "text": txt})
            quotes[i] = txt
    return {"project": f["project"]["name"], "package": pkg, "outgoing": ppl[1]["name"], "incoming": ppl[3]["name"],
            "contract_form": f["contract"]["form"],
            "as_of": f["status_at_data_date"]["data_date"], "registers": regs, "documents": documents, "quotes": quotes,
            "expected_deliverables": [{"item": f"As-built survey of {a['name']}", "source": f"{pkg} start-up note", "found_doc_id": None}]}


# ---- write --------------------------------------------------------------------------------------
def write_all(only: str | None = None) -> list[Path]:
    out = []
    for pid in PROJECTS:
        f = facts(pid)
        d = ROOT / pid / "inputs"
        d.mkdir(parents=True, exist_ok=True)
        for tid, fn in BUILDERS.items():
            if only and tid != only:
                continue
            p = d / f"{tid}.json"
            p.write_text(json.dumps(fn(pid, f), indent=1, ensure_ascii=False) + "\n")
            out.append(p)
        lines = [f"# Planted problems: {f['project']['name']}", "",
                 "Written from projects/_build/inputs.py (PLANTS) before the tools run. Each tool must report these.", "",
                 "| Tool | Plant | What was changed | The tool should report |", "|---|---|---|---|"]
        lines += [f"| {p['tool']} | {p['id']} | {p['what']} | {p['expect']} |" for p in PLANTS[pid]]
        (ROOT / pid / "PLANTED.md").write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    import sys
    for p in write_all(sys.argv[1] if len(sys.argv) > 1 else None):
        print(p.relative_to(ROOT.parent))
