"""Code maths for the three-week look-ahead. Deterministic; no model call.

Early/late dates, float and critical flags are recomputed with lib/cpm.py (`recompute`) from the
network and compared with the input schedule (`compare_with_input`); build_lookahead then works on those rows.
"""
from __future__ import annotations

import importlib.util
import json
import math
import pathlib
import re
from datetime import date, timedelta

_ROOT = next(p for p in pathlib.Path(__file__).resolve().parents if (p / "lib" / "cpm.py").exists())
_s = importlib.util.spec_from_file_location("gw_lib_cpm_lookahead", _ROOT / "lib" / "cpm.py")
cpm = importlib.util.module_from_spec(_s)
_s.loader.exec_module(cpm)  # lib/cpm.py is Programme's; used read-only

DISCLAIMER = "Dates are recalculated by our own scheduling code; the CPM is not verified against P6."
CAPACITY_NOTE = "Weekly crew capacity is an assumption unless the user supplied it; an OVER flag is not a P6 resource limit."
COMPLETE = {"complete", "completed"}


def _d(s):
    return date.fromisoformat(s)


def window(data_date: str, weeks: int = 3):
    dd = _d(data_date)
    end = dd + timedelta(days=7 * weeks)
    return dd, end


def week_bounds(data_date: str, weeks: int = 3):
    """[(label, start, end)]; week k = DD+7(k-1)..DD+7k-1; the last week runs to the window end."""
    dd, end = window(data_date, weeks)
    out = []
    for k in range(1, weeks + 1):
        s = dd + timedelta(days=7 * (k - 1))
        e = end if k == weeks else s + timedelta(days=6)
        out.append((f"W{k}", s, e))
    return out


def workdays(start: date, end: date):
    """Mon-Fri days from start to end inclusive. ASSUMPTION: no holidays (file calendar not read)."""
    d, out = start, []
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def select(activities, data_date: str, weeks: int = 3):
    """Incomplete, non-milestone activities whose early start <= window end and early finish >= data date."""
    dd, end = window(data_date, weeks)
    sel = []
    for a in activities:
        if a.get("milestone") or a["status"] in COMPLETE:
            continue
        if not a.get("early_start") or not a.get("early_finish"):
            continue
        if _d(a["early_start"]) <= end and _d(a["early_finish"]) >= dd:
            sel.append(a)
    sel.sort(key=lambda a: (a["early_start"], a["id"]))
    return sel


def build_lookahead(activities, data_date, weeks=3, capacity=None, key_date=None):
    dd, end = window(data_date, weeks)
    wb = week_bounds(data_date, weeks)
    rows, loading = [], {}
    for a in select(activities, data_date, weeks):
        es, ef = _d(a["early_start"]), _d(a["early_finish"])
        lo, hi = max(es, dd), min(ef, end)
        per_week = {}
        for lbl, s, e in wb:
            n = len(workdays(max(s, lo), min(e, hi))) if max(s, lo) <= min(e, hi) else 0
            if n:
                per_week[lbl] = n
        tf = a.get("total_float_wd")
        row = {"id": a["id"], "name": a["name"], "status": a["status"], "remaining_wd": a["remaining_wd"],
               "early_start": a["early_start"], "early_finish": a["early_finish"], "total_float_wd": tf,
               "critical": tf is not None and tf <= 0, "crew": a.get("crew"), "material": a.get("material"),
               "weeks": list(per_week), "crew_days_by_week": per_week, "crew_days_in_window": sum(per_week.values()),
               "need_by": a["early_start"] if a.get("material") else None,
               # a row may state material_on_site: true (delivered): then a past need-by is no longer an open question
               "need_by_past": bool(a.get("material")) and es < dd and not a.get("material_on_site"),
               "no_crew": not a.get("crew"),
               "constraint_type": a.get("constraint_type"), "stated_constraint_date": a.get("stated_constraint_date")}
        rows.append(row)
        if row["crew"]:
            c = loading.setdefault(row["crew"], {"activities": [], "by_week": {}})
            c["activities"].append((a["id"], row["crew_days_in_window"]))
            for w, n in per_week.items():
                c["by_week"][w] = c["by_week"].get(w, 0) + n
    crews = sorted(({"crew": k, "activities": len(v["activities"]),
                     "crew_days": sum(n for _, n in v["activities"]),
                     "breakdown": ", ".join(f"{i} ({n} wd)" for i, n in v["activities"])} for k, v in loading.items()),
                   key=lambda c: (-c["crew_days"], c["crew"]))
    weekly = []
    for lbl, s, e in wb:
        for k, v in loading.items():
            if lbl in v["by_week"]:
                n = v["by_week"][lbl]
                cap = capacity.get(k, capacity.get("*")) if isinstance(capacity, dict) else capacity  # one number, or per crew
                days = len(workdays(s, e))
                # per-crew capacity (a dict) is per 5-day week, so a longer last week (to the window end) gets more;
                # a single number keeps the spec's original meaning (the demo's figures)
                if isinstance(capacity, dict) and cap is not None and days != 5:
                    cap = round(cap * days / 5, 1)
                weekly.append({"week": lbl, "span": f"{s.isoformat()}\u2013{e.isoformat()}", "crew": k, "crew_days": n,
                               "capacity": cap, "flag": ("OVER" if cap is not None and n > cap else "ok")})
    order = {lbl: i for i, (lbl, _, _) in enumerate(wb)}
    weekly.sort(key=lambda w: (order[w["week"]], -w["crew_days"], w["crew"]))
    flags = {
        "no_crew": [r["id"] for r in rows if r["no_crew"]],
        "need_by_past": [{"id": r["id"], "material": r["material"], "need_by": r["need_by"]} for r in rows if r["need_by_past"]],
        "capacity_over": [{"week": w["week"], "crew": w["crew"], "crew_days": w["crew_days"], "capacity": w["capacity"]}
                          for w in weekly if w["flag"] == "OVER"],
    }
    n_crit = sum(1 for r in rows if r["critical"])
    return {"window": {"start": dd.isoformat(), "end": end.isoformat(), "weeks": weeks,
                       "week_spans": [{"week": l, "start": s.isoformat(), "end": e.isoformat()} for l, s, e in wb]},
            "activities": rows, "crew_loading": crews, "weekly_loading": weekly,
            "materials": [{"id": r["id"], "material": r["material"], "need_by": r["need_by"], "weeks": r["weeks"]}
                          for r in rows if r["material"]],
            "flags": flags,
            "constraints": constraint_checks(activities, key_date),
            "counts": {"in_window": len(rows), "critical": n_crit,
                       "critical_ids": [r["id"] for r in rows if r["critical"]],
                       "over_flags": len(flags["capacity_over"]), "need_by_past": len(flags["need_by_past"]),
                       "no_crew": len(flags["no_crew"])},
            "outside_window": [a["id"] for a in activities
                               if not a.get("milestone") and a["status"] not in COMPLETE
                               and a not in select(activities, data_date, weeks)],
            "disclaimer": DISCLAIMER, "capacity_note": CAPACITY_NOTE, "key_date": key_date}


def foreign_numbers(text, allowed):
    """Digit groups in drafted text that are not in the code result `allowed`."""
    have = set(re.findall(r"\d+", json.dumps(allowed, default=str, ensure_ascii=False)))
    return sorted({n for n in re.findall(r"\d+", text or "") if n not in have})


def missing_assignments(activities, data_date, weeks=3):
    return [{"id": a["id"], "crew": a.get("crew"), "material": a.get("material")}
            for a in select(activities, data_date, weeks) if not a.get("crew") or not a.get("material")]


STATUS = {"ns": "not_started", "ip": "in_progress", "cp": "complete"}


def recompute(network):
    """Run lib/cpm.py on the network; return activity rows in the shape build_lookahead expects.

    Float is NaN in cpm for completed activities; it becomes None here, as do their dates.
    Total float is in working days (late finish minus early finish).
    """
    acts = [{k: v for k, v in a.items() if k not in ("crew", "material", "material_on_site")} for a in network["activities"]]
    model = cpm.build_model(acts, network["relationships"], network["plan_start"], network["data_date"],
                            dd_next=network.get("dd_next", True))
    res = cpm.run(model)
    if "error" in res:
        raise ValueError(f"CPM could not run: {res['error']}")
    rows = []
    for a in network["activities"]:
        i = model["byCode"][a["id"]]["i"]
        done = a["status"] == "cp"
        tf = res["tf"][i]
        has_tf = not done and not (isinstance(tf, float) and math.isnan(tf))
        rows.append({"id": a["id"], "name": a["name"], "status": STATUS[a["status"]],
                     "milestone": a.get("kind") == "ms" or a["dur"] == 0, "remaining_wd": None if done else a["rem"],
                     "early_start": None if done else cpm.to_iso(res["es"][i]),
                     "early_finish": None if done else cpm.to_iso(res["ef"][i]),
                     "total_float_wd": int(tf) if has_tf else None,
                     "crew": a.get("crew"), "material": a.get("material"), "material_on_site": a.get("material_on_site"),
                     # the stated constraint stays its own field beside the computed dates (never overwritten)
                     "constraint_type": (a.get("cstr") or {}).get("code") or (a.get("cstr") or {}).get("k"),
                     "constraint_kind": (a.get("cstr") or {}).get("k"),
                     "stated_constraint_date": (a.get("cstr") or {}).get("d"),
                     "constraint_contractual": (a.get("cstr") or {}).get("contractual")})
    return rows


FINISH_KINDS = ("FB", "MF")  # cpm kinds: finish no later than (FNLT), must finish on


def constraint_checks(rows, key_date=None):
    """One entry per activity or milestone with a finish-no-later-than / must-finish constraint, computed by code.

    slip_calendar_days = computed early finish minus the stated date; slip_working_days = Mon-Fri days after the
    stated date up to and including the computed finish (no holidays). Breached only when the computed finish is
    later than the stated date. Contractual when the input flags it (`contractual: true` on the constraint) or
    the constraint date equals the input key date; otherwise treated as non-contractual (ASSUMPTION).
    Severity: high if contractual, else medium."""
    out = []
    for r in rows:
        if r.get("constraint_kind") not in FINISH_KINDS or not r.get("stated_constraint_date") or not r.get("early_finish"):
            continue
        cd, ef = _d(r["stated_constraint_date"]), _d(r["early_finish"])
        slip = (ef - cd).days
        wd = len(workdays(cd + timedelta(days=1), ef)) if ef > cd else 0
        contractual = bool(r.get("constraint_contractual")) or (key_date is not None and r["stated_constraint_date"] == key_date)
        why = ("flagged contractual in the input" if r.get("constraint_contractual")
               else "constraint date equals the key date" if contractual else "not flagged; treated as non-contractual")
        out.append({"id": r["id"], "name": r["name"], "constraint_type": r["constraint_type"],
                    "stated_constraint_date": r["stated_constraint_date"],
                    "computed_early_start": r["early_start"], "computed_early_finish": r["early_finish"],
                    "total_float_wd": r["total_float_wd"], "breached": slip > 0,
                    "slip_calendar_days": max(slip, 0), "slip_working_days": wd,
                    "contractual": contractual, "contractual_basis": why,
                    "severity": "high" if contractual else "medium"})
    return out


COMPARED = ("early_start", "early_finish", "total_float_wd")


def compare_with_input(recomputed, stated):
    """Differences between recomputed rows and the input schedule (only fields the input states, only
    activities that are incomplete and not milestones). Empty list = they agree."""
    by = {r["id"]: r for r in recomputed}
    diffs = []
    for s in stated:
        if s.get("milestone") or s["status"] in COMPLETE or s["id"] not in by:
            continue
        for f in COMPARED:
            if s.get(f) is not None and by[s["id"]][f] != s[f]:
                diffs.append({"id": s["id"], "field": f, "input": s[f], "recomputed": by[s["id"]][f]})
    return diffs


# ---- findings rules F: computed here from the recomputed rows and the relationships --------------------------
DEFAULT_RULE_THRESHOLDS = {"thr_start_soon_days": 14}   # an activity starting within this many calendar days (the committed first two weeks) of the data date
RULES_NOTE = ("Findings rules F: make-ready conventions computed in code from the recomputed network; the limit is an input with a "
              "default. A researched summary of public secondary sources (look-ahead practice, Deltek Acumen help); the paid DCMA "
              "manual was not bought. Not a contract rule.")


def start_soon_rule(window_rows, all_rows, relationships, data_date, TH):
    """lookahead.start_soon_unstarted_predecessor: a window activity that starts within thr days of the data date
    while a finish-to-start predecessor has not started (that work must start and finish first). Severity medium."""
    dd = _d(data_date)
    byid = {r["id"]: r for r in all_rows}
    limit = TH["thr_start_soon_days"]
    hits = []
    for r in window_rows:
        if r["status"] != "not_started" or _d(r["early_start"]) > dd + timedelta(days=limit):
            continue
        for rel in relationships:
            p = byid.get(rel["from"])
            if rel["to"] == r["id"] and rel["type"] == "FS" and p and p["status"] == "not_started" and not p["milestone"]:
                hits.append({"id": r["id"], "early_start": r["early_start"], "predecessor": p["id"],
                             "predecessor_remaining_wd": p["remaining_wd"]})
    ids = sorted({h["id"] for h in hits})
    text = (f"{len(ids)} {'activity starts' if len(ids) == 1 else 'activities start'} within {limit} calendar days of the data date "
            f"{data_date} while a finish-to-start predecessor has not started: "
            + ("; ".join(f"{h['id']} starts {h['early_start']} after {h['predecessor']} ({h['predecessor_remaining_wd']} wd to do)" for h in hits) if hits else "none") + ".")
    return {"id": "start_soon_unstarted_predecessor", "rule": "lookahead.start_soon_unstarted_predecessor",
            "title": "Starts soon, predecessor not started", "value": len(ids), "unit": "", "limit": limit,
            "status": "fail" if hits else "pass", "text": text, "ids": ids, "hits": hits, "severity": "medium"}


def rule_checks(window_rows, all_rows, relationships, data_date, thresholds=None):
    TH = dict(DEFAULT_RULE_THRESHOLDS, **(thresholds or {}))
    return {"checks": [start_soon_rule(window_rows, all_rows, relationships, data_date, TH)], "thresholds": TH, "note": RULES_NOTE}
