"""Project layer: the three demo projects in projects/<id>/ (facts.yaml + inputs/<tool-id>.json).

Read-only. Code builds every figure here from the files; nothing is estimated. The planted problems
(PLANTED.md) are never served: the projects are a test, and the hover must not give the answers away.

  list_projects()            -> [card]   card = what the project box and its hover show
  get_project(pid)           -> card + parties, people, objectives in full, changes, data sets per tool
  tool_input(pid, tool_id)   -> the run input the project holds for that tool (KeyError if none)
"""
from __future__ import annotations

import datetime as dt
import json
import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent / "projects"
ORDER = ("nordtor-stormwater", "lindenhof-office", "mainfeld-datacentre")  # infrastructure, superstructure, high-tech


def _root() -> Path:
    return Path(os.environ.get("GW_PROJECTS_DIR") or ROOT)


def _rows(csv_text: str) -> int:
    return max(0, len([ln for ln in csv_text.splitlines() if ln.strip()]) - 1)


# what each tool's data set is, in an engineer's words, with a count read from the file
DATA_SETS = {
    "planner.programme-quality-check": ("Programme", lambda i: f"{_rows(i['csv_text'])} activities with logic and dates"),
    "planner.monthly-update-review": ("Monthly progress reports", lambda i: f"last month and this month, {_rows(i['rev04_progress_csv'])} activities reported"),
    "planner.three-week-look-ahead": ("Look-ahead network", lambda i: f"{len(i['network']['activities'])} activities, {len(i['capacity_crew_days_per_week'])} crews with weekly capacity"),
    "qs-office.monthly-valuation-check": ("Interim payment application", lambda i: f"{len(i['bundle']['works'])} work lines, {len(i['bundle']['variations'])} variations, {len(i['bundle']['materials'])} materials on site"),
    "qs-office.quantity-reconciliation": ("Bill against measured quantities", lambda i: f"{len(i['bundle']['items'])} items"),
    "qs-office.budget-against-forecast": ("Cost report", lambda i: f"{len(i['bundle']['packages'])} packages, {len(i['bundle']['risks'])} open risks"),
    "site-gate.daily-site-report": ("Daily site notes", lambda i: f"{len(i['extracted']['notes'])} notes for {i['extracted']['work_date']} and a headcount sheet"),
    "site-gate.labour-and-plant-records": ("Labour and plant records", lambda i: f"{_rows(i['labour_csv'])} labour rows, {_rows(i['plant_csv'])} plant rows, one week"),
    "site-gate.weekly-progress-report": ("Signed dailies and photos", lambda i: f"{_rows(i['dailies_csv'])} dailies, {_rows(i['photos_csv'])} photos, {len(i['quantities'])} quantities"),
    "buyer.procurement-schedule": ("Packages still to order", lambda i: f"{len(i['packages'])} packages with lead times"),
    "buyer.quote-levelling": ("Supplier quotes", lambda i: f"{len({q.get('quoter') for q in i['quotes']})} quotes for {i['package']}, {len(i['scope'])} scope items"),
    "buyer.po-invoice-matching": ("Order, deliveries and invoices", lambda i: f"{len(i['po']['lines'])} order lines, {len(i['delivery_notes'])} delivery notes, {len(i['invoices'])} invoices"),
    "contracts.change-register": ("Change documents", lambda i: f"{len(i['source_texts'])} instructions, letters and minutes"),
    "contracts.notice-deadline-tracking": ("Hindrance events", lambda i: f"{_rows(i['events_csv'])} events with their source documents"),
    "contracts.delay-claim-build-up": ("Delay event file", lambda i: f"{i['event']['name']}, programme, cost rates, {_rows(i['site_records_csv'])} site records"),
    "meeting-room.minutes-action-tracker": ("Meeting minutes and replies", lambda i: f"minutes {i['minutes']['id']}, {len(i['documents'])} later documents"),
    "meeting-room.decision-trail": ("Decision file", lambda i: f"{len(i['documents'])} documents on one question"),
    "meeting-room.handover-pack": ("Package registers", lambda i: f"{sum(len(v) for v in i['registers'].values())} register items for {i['package']}"),
}

def _d(s) -> dt.date:
    return s if isinstance(s, dt.date) else dt.date.fromisoformat(str(s))


@lru_cache(maxsize=None)
def _load(root: str, pid: str) -> dict:
    base = Path(root) / pid
    facts = yaml.safe_load((base / "facts.yaml").read_text())
    inputs = {p.stem: json.loads(p.read_text()) for p in sorted((base / "inputs").glob("*.json"))}
    return {"facts": facts, "inputs": inputs}


def ids() -> list[str]:
    root = _root()
    found = [p.name for p in root.iterdir() if (p / "facts.yaml").is_file()] if root.is_dir() else []
    return [i for i in ORDER if i in found] + sorted(i for i in found if i not in ORDER)


def _objectives(f: dict) -> list[dict]:
    """Each objective names the activity and/or the tool that measures it (projects/_build specs). Code states a status
    only where the facts give it: an activity's forecast finish against its target (the stated date, else its planned
    finish). Objectives measured by a tool, or by a result that does not exist yet, keep status None."""
    by = {a["id"]: a for a in f["activities"]}
    out = []
    for o in f.get("objectives", []):
        row = {"id": o["id"], "text": o["text"], "measure": o["measure"], "checked_by": o.get("tool"),
               "activity": o.get("activity"), "result_only": bool(o.get("result_only")), "status": None,
               "on_track": None}
        a = by.get(o.get("activity") or "")
        if a and o.get("result_only"):
            row["status"] = "test done; the result is not in the data" if a["status"] == "complete" else \
                f"test not yet done (forecast {a['forecast_finish']})"
        elif a:
            target = _d(o.get("target") or a["baseline_finish"])
            fin = _d(a["forecast_finish"])
            late = (fin - target).days
            word = "finished" if a["status"] == "complete" else "forecast"
            row["status"] = f"{word} {fin.isoformat()}, " + ("on time" if late <= 0 else f"{late} calendar days after {target.isoformat()}")
            row["on_track"] = late <= 0
        out.append(row)
    return out


def _card(pid: str) -> dict:
    d = _load(str(_root()), pid)
    f = d["facts"]
    p, c, st, m = f["project"], f["contract"], f["status_at_data_date"], f["maturity"]
    acts = f["activities"]
    return {
        "id": pid, "name": p["name"], "sector": p["sector"], "description": p["description"], "location": p["location"],
        "fictional": bool(p.get("fictional", True)),
        "client": f["parties"].get("client"), "contractor": f["parties"].get("contractor"),
        "contract": {"form": c["form"], "sum_eur": c["contract_sum_eur"], "start": str(c["start_date"]),
                     "planned_completion": str(c["baseline_completion_date"])},
        "status": {"data_date": str(st["data_date"]), "forecast_completion": str(st["forecast_completion_date"]),
                   "earned_value_eur": st.get("earned_value_eur"),
                   "activities": {k: sum(1 for a in acts if a["status"] == k) for k in ("complete", "in_progress", "not_started")}},
        "maturity": {"word": m["word"], "percent": m["percent"]},
        "objectives": _objectives(f),
        "data": {"activities": len(acts), "changes": len(f.get("changes", [])), "people": len(f.get("people", [])),
                 "tools_ready": sorted(d["inputs"]),
                 "sets": [{"tool_id": t, "label": DATA_SETS[t][0], "detail": DATA_SETS[t][1](d["inputs"][t])}
                          for t in DATA_SETS if t in d["inputs"]]},
    }


def list_projects() -> list[dict]:
    return [_card(i) for i in ids()]


def get_project(pid: str) -> dict:
    if pid not in ids():
        raise KeyError(pid)
    f = _load(str(_root()), pid)["facts"]
    return {**_card(pid), "parties": f["parties"], "people": f.get("people", []),
            "changes": [{k: ch[k] for k in ("id", "title", "status", "activity")} for ch in f.get("changes", [])]}


def tool_input(pid: str, tool_id: str) -> dict:
    if pid not in ids():
        raise KeyError(f"unknown project {pid}")
    inp = _load(str(_root()), pid)["inputs"].get(tool_id)
    if inp is None:
        raise KeyError(f"project {pid} has no data for {tool_id}")
    return json.loads(json.dumps(inp))  # a copy: a run may add to its input
