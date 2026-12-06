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
