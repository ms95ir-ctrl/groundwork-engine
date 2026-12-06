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
        {"tool": "planner.monthly-update-review", "id": "MU1", "kind": "out_of_sequence", "act": "M009",
         "what": "Internal walls M009 reported as started before roof and cladding M008 has finished", "expect": "M009 progress is out of sequence"},
        {"tool": "planner.monthly-update-review", "id": "MU2", "kind": "late_start", "act": "M020",
         "what": "Story: the HV substation M020 cannot start, the transformers are not delivered",
         "expect": "M020 should have started by the data date but has no actual start"},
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
            if a["milestone"] or a["unit"] == "month":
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
