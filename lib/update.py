"""Monthly update: compare an update schedule with the baseline. Every number is computed here.

Port of update.js, from the earlier JS tools (blob 824857146be0dfd6e7ef8f43132053dc14d6fb59,
read-only). Same inputs give the same figures; JS number semantics are reproduced through lib/util.py.
`base` / `upd` are models and `rb` / `ru` are CPM results, as dicts with the JS key names (acts, byCode, defCal,
dataDate, oosList; es, ef, tf, off, loe, crit, n0, fin, start). cpm.longestPath comes from Platform's lib/cpm.py
(imported when needed). Dates are day numbers since 1970-01-01 UTC.

Behaviour differences from the JS are listed in docs/plans/lib-port-notes.md.
"""
from __future__ import annotations

import math
import re

from lib import util as U
from lib.util import (ACT_COLS, at, col, ge, gt, iso, js_cmp_str, js_max, js_min, js_or, js_str, kpi, le, lim,
                           lt, n, parse_float, pd, r1, sort_cmp, to_number, truthy)

DEF = {"lookahead_weeks": 3, "oos_handling": "ask", "progress_source": "xer", "sheet_unmatched": "ask", "critical_thr": 0}
AT_RISK_DAYS = 14
_BOM = "\ufeff"


# ---- progress sheet (CSV) ------------------------------------------------------------------------------
def _split(line: str) -> list[str]:
    r, c, q, i = [], "", False, 0
    while i < len(line):
        ch = line[i]
        if q:
            if ch == '"' and i + 1 < len(line) and line[i + 1] == '"':
                c += '"'
                i += 1
            elif ch == '"':
                q = False
            else:
                c += ch
        elif ch == '"':
            q = True
        elif ch in (",", ";", "\t"):
            r.append(c)
            c = ""
        else:
            c += ch
        i += 1
    r.append(c)
    return [U.js_trim(s) for s in r]


def _find(head: list[str], rx: str) -> int:
    pat = re.compile(rx)
    for k, h in enumerate(head):
        if pat.search(h):
            return k
    return -1


def parse_csv(text) -> dict:
    s = "" if not truthy(text) else str(text)
    if s.startswith(_BOM):
        s = s[1:]
    lines = [l for l in re.split(r"\r\n|\n|\r", s) if U.js_trim(l) != ""]
    out = []
    if not lines:
        return {"rows": [], "error": "empty"}
    head = [h.lower() for h in _split(lines[0])]
    c_id = _find(head, r"^(id|activity|activity_id|activity id|task_code|code)")
    c_p = _find(head, r"pct|percent|complete")
    c_s = _find(head, r"act.*start|actual_start|start")
    c_f = _find(head, r"act.*(fin|end)|actual_(fin|end)|finish|end")
    c_r = _find(head, r"remain")
    if c_id < 0:
        return {"rows": [], "error": "no_id_column"}
    for k in range(1, len(lines)):
        c = _split(lines[k])
        cell = lambda j: at(c, j)
        if not truthy(cell(c_id)):
            continue
        out.append({
            "id": c[c_id],
            "pct": parse_float(cell(c_p)) if c_p >= 0 and cell(c_p) != "" else None,
            "as": (js_or(cell(c_s), None) if c_s >= 0 else None),
            "af": (js_or(cell(c_f), None) if c_f >= 0 else None),
            "rem": parse_float(cell(c_r)) if c_r >= 0 and cell(c_r) != "" else None,
        })
    return {"rows": out}


def _by_code(acts: list) -> dict:
    m: dict = {}
    for a in acts:
        if a["code"] not in m:
            m[a["code"]] = a
    return m


def apply_sheet(model: dict, rows: list, data_date) -> dict:
    """Apply a progress sheet to a copy of a model; unmatched ids are returned, not applied."""
    acts, unmatched, matched, cnt = list(model["acts"]), [], [], 0
    for r in rows:
        b = model["byCode"].get(r["id"])
        if not b:
            unmatched.append(r["id"])
            continue
        matched.append(r["id"])
        a = dict(b)
        as_, af = pd(r["as"]), pd(r["af"])
        if r["pct"] is not None:
            a["pct"] = r["pct"]
        if as_ is not None:
            a["as"] = as_
        if af is not None:
            a["af"] = af
        if a.get("af") is not None or (r["pct"] is not None and ge(r["pct"], 100)):
            a["status"], a["rem"], a["remH"] = "cp", 0, 0
            if a.get("af") is None:
                a["af"] = data_date
            if a.get("as") is None:
                a["as"] = a["af"]
        elif a.get("as") is not None or (r["pct"] is not None and gt(r["pct"], 0)):
            a["status"] = "ip"
            if a.get("as") is None:
                a["as"] = data_date
            if r["rem"] is not None:
                a["rem"] = _ceil(r["rem"])
            else:
                a["rem"] = js_max(1, _ceil(a["dur"] * (1 - js_or(a.get("pct"), 0) / 100)))
        acts[b["i"]] = a
        cnt += 1
    m2 = dict(model)
    m2["acts"], m2["dataDate"] = acts, data_date
    m2["byCode"] = _by_code(acts)
    m2["oosList"] = []
    for a in acts:
        if a["status"] == "ns" or a["kind"] == "loe":
            continue
        for r in a["preds"]:
            p = acts[r["from"]]
            if p["kind"] != "loe" and (p["status"] != "cp" if r["type"] == "FS" else p["status"] == "ns" if r["type"] == "SS" else False):
                m2["oosList"].append(a["code"])
                break
    return {"model": m2, "matched": matched, "unmatched": unmatched, "applied": cnt}


def _ceil(x):
    return x if isinstance(x, float) and not math.isfinite(x) else math.ceil(x)


# ---- parameters ----------------------------------------------------------------------------------------
def propose(base, upd, ctx=None) -> list:
    dd, oos = upd["dataDate"], len(upd["oosList"])
    sheet = bool(ctx and ctx.get("sheet"))
    P = [
        U.param("data_date", "date", iso(dd), "par.data_date", "Data date", "why.data_date", {"dataDate": iso(dd)}, "Taken from the update file.", "data" if dd is not None else "default"),
        U.param("progress_source", "select", "sheet" if sheet else "xer", "par.progress_source", "Progress source", "why.progress_source", {"sheet": sheet},
                "A progress sheet was supplied; it is applied to the update." if sheet else "Progress is read from the actual dates in the update file.", "data",
                [{"value": "xer", "text": "Actual dates in the update file"}, {"value": "sheet", "text": "Progress sheet (CSV)"}]),
        U.param("lookahead_weeks", "select", 3, "par.lookahead_weeks", "Look-ahead (weeks)", "why.lookahead_weeks", {}, "Three weeks is the usual look-ahead for a monthly update.", "default",
                [{"value": 2, "text": "2"}, {"value": 3, "text": "3"}, {"value": 6, "text": "6"}]),
        U.param("oos_handling", "select", "ask", "par.oos_handling", "Out-of-sequence progress", "why.oos_handling", {"count": oos},
                (js_str(oos) + " activities show progress out of sequence; the tool will ask how to treat them.") if oos else "No out-of-sequence progress found; retained logic is used.", "data",
                [{"value": "ask", "text": "Ask me if it occurs"}, {"value": "retained", "text": "Retained logic"}, {"value": "override", "text": "Progress override"}]),
        U.param("critical_thr", "number", 0, "par.critical_thr", "Critical when total float is at most (working days)", "why.critical_thr", {}, "An activity is critical when its total float is zero or less.", "default"),
    ]
    return P


def look_ahead(upd, ru, p) -> list:
    dd = upd["dataDate"]
    end = dd + 7 * js_or(to_number(p.get("lookahead_weeks")), 3)
    rows = []
    for i in range(ru["n0"]):
        a = upd["acts"][i]
        if a["status"] == "cp" or a["kind"] == "loe" or truthy(ru["off"][i]):
            continue
        if le(ru["es"][i], end) and ge(ru["ef"][i], dd):
            rows.append(i)
    return sort_cmp(rows, lambda x, y: js_or(ru["es"][x] - ru["es"][y], x - y))


def compare(base, upd, rb, ru, p) -> dict:
    """Full comparison of the update with the baseline."""
    thr = js_or(p.get("critical_thr"), 0)
    n0 = ru["n0"]

    def b_idx(code):
        a = base["byCode"].get(code)
        return a["i"] if a else -1

    matched, only_upd, only_base = 0, [], []
    for i in range(n0):
        a = upd["acts"][i]
        if a["kind"] == "loe":
            continue
        if b_idx(a["code"]) < 0:
            only_upd.append(a["code"])
        else:
            matched += 1
    for a in base["acts"]:
        if a["kind"] != "loe" and a["code"] not in upd["byCode"]:
            only_base.append(a["code"])
    slip = [None] * n0
    for i in range(n0):
        a = upd["acts"][i]
        if a["kind"] == "loe":
            continue
        b = b_idx(a["code"])
        if b >= 0:
            slip[i] = ru["ef"][i] - rb["ef"][b]
    slip_fin = ru["fin"] - rb["fin"]
    slip_wd = base["defCal"].cnt(ru["fin"] + 1) - base["defCal"].cnt(rb["fin"] + 1)
    # key dates: milestones
    keys = []
    for i in range(n0):
        a = upd["acts"][i]
        if a["kind"] != "ms" or truthy(ru["off"][i]):
            continue
        b = b_idx(a["code"])
        if b < 0:
            continue
        keys.append({"i": i, "b": b, "slip": ru["ef"][i] - rb["ef"][b]})
    keys = sort_cmp(keys, lambda x, y: rb["ef"][x["b"]] - rb["ef"][y["b"]])
    # critical sets
    crit_u, new_crit, lost = [], [], []
    for i in range(n0):
        if upd["acts"][i]["status"] == "cp" or upd["acts"][i]["kind"] == "loe" or truthy(ru["off"][i]):
            continue
        if le(ru["tf"][i], thr):
            crit_u.append(i)
            b = b_idx(upd["acts"][i]["code"])
            if b < 0 or not le(rb["tf"][b], thr):
                new_crit.append(i)
    crit_base: dict = {}
    for b in range(rb["n0"]):
        if le(rb["tf"][b], thr) and base["acts"][b]["kind"] != "loe":
            crit_base[base["acts"][b]["code"]] = True
    crit_uset = {upd["acts"][i]["code"] for i in crit_u}
    for c in crit_base:
        u = upd["byCode"].get(c)
        if u and u["status"] != "cp" and c not in crit_uset:
            lost.append(u["i"])
    # groups by WBS
    g: dict = {}
    for i in range(n0):
        if slip[i] is None:
            continue
        a = upd["acts"][i]
        k = js_or(a.get("wbs"), "(none)")
        o = g.get(k)
        if o is None:
            o = g[k] = {"wbs": k, "n": 0, "slipped": 0, "max": 0, "sum": 0, "who": None}
        o["n"] += 1
        if slip[i] > 0:
            o["slipped"] += 1
            o["sum"] += slip[i]
            if slip[i] > o["max"]:
                o["max"], o["who"] = slip[i], a["code"]
    groups = sort_cmp([o for o in g.values() if o["slipped"]],
                      lambda a, b: js_or(js_or(b["max"] - a["max"], b["slipped"] - a["slipped"]), -1 if js_cmp_str(a["wbs"], b["wbs"]) < 0 else 1))
    top = [i for i in range(n0) if gt(slip[i], 0) and upd["acts"][i]["kind"] != "ms"]
    top = sort_cmp(top, lambda x, y: js_or(slip[y] - slip[x], x - y))
    # progress
    w = wd = 0
    for i in range(n0):
        a = upd["acts"][i]
        if a["kind"] == "loe" or a["kind"] == "ms":
            continue
        d = js_max(1, a["dur"])
        w += d
        if a["status"] == "cp":
            f = 1
        elif a["status"] == "ip":
            f = a["pct"] / 100 if gt(a.get("pct"), 0) else js_max(0, 1 - _div(a.get("rem"), d))
        else:
            f = 0
        wd += d * f
    return {"matched": matched, "onlyUpd": only_upd, "onlyBase": only_base, "slip": slip, "slipFin": slip_fin, "slipWd": slip_wd,
            "keys": keys, "critU": crit_u, "newCrit": new_crit, "lost": lost, "groups": groups, "top": top,
            "pctComplete": r1(wd / w * 100 if truthy(w) else 0), "finBase": rb["fin"], "finUpd": ru["fin"]}


def _div(a, b):
    """a / b with JS semantics: undefined -> NaN, null -> 0, x/0 -> +-Infinity or NaN."""
    if a is None and False:
        return math.nan
    a = n(a)
    if b == 0:
        return math.nan if (a == 0 or (isinstance(a, float) and math.isnan(a))) else math.copysign(math.inf, a)
    return a / b


def driver(upd, ru, cmp_) -> dict:
    longest = U.cpm_fn("longestPath", "longest_path")
    path = [i for i in longest(ru) if not truthy(ru["loe"][i])]
    first = -1
    for i in path:
        if upd["acts"][i]["status"] != "cp":
            first = i
            break
    cause = -1
    for i in path:
        if gt(cmp_["slip"][i], 0) and upd["acts"][i]["status"] != "cp" and (cause < 0 or cmp_["slip"][i] > cmp_["slip"][cause]):
            cause = i
    return {"path": path, "first": first, "cause": cause}


def key_rows(base, upd, rb, ru, ctx=None) -> list:
    """Key dates: activities named in meta.keyDateMilestones, or carrying a constraint on a contract date.
    margin = key date minus forecast finish (calendar days)."""
    ki = (ctx or {}).get("keyInfo") or {"dates": [], "milestones": {}}
    by_date = {k["date"]: k["name"] for k in ki["dates"]}
    sel: dict = {}
    for name in (ki.get("milestones") or {}):
        a = upd["byCode"].get(ki["milestones"][name])
        if a:
            dt = next((k for k in ki["dates"] if k["name"] == name), {}).get("date")
            sel[a["i"]] = {"name": name, "date": pd(dt) if truthy(dt) else (a.get("cstr") and a["cstr"].get("d"))}
    for a in upd["acts"]:
        if a["kind"] == "loe" or a["i"] in sel or not a.get("cstr") or a["cstr"].get("d") is None:
            continue
        nm = by_date.get(iso(a["cstr"]["d"]))
        if nm and a["cstr"].get("hard"):
            sel[a["i"]] = {"name": nm, "date": a["cstr"]["d"]}
    rows = []
    for i, k in sel.items():
        a = upd["acts"][i]
        b = base["byCode"].get(a["code"])
        fc = ru["ef"][i]
        cs = a.get("cstr")
        fin = (not cs) or cs.get("k") in ("FB", "MF", "FO")
        margin = k["date"] - fc if (k["date"] is not None and fin) else None
        rows.append({"i": i, "b": b["i"] if b else -1, "key": k["name"], "date": k["date"], "forecast": fc,
                     "baseline": rb["ef"][b["i"]] if b else None, "slip": fc - rb["ef"][b["i"]] if b else None, "margin": margin,
                     "status": "info" if margin is None else "fail" if margin < 0 else "warn" if margin <= AT_RISK_DAYS else "pass"})
    return sort_cmp(rows, lambda x, y: js_or(js_or(x["date"], 0) - js_or(y["date"], 0), x["i"] - y["i"]))


def _status_cell(s):
    if s == "cp":
        return {"code": "val.complete", "text": "complete"}
    if s == "ip":
        return {"code": "val.in_progress", "text": "in progress"}
    return {"code": "val.not_started", "text": "not started"}


def build(base, upd, rb, ru, cmp_, la, drv, p, ctx=None) -> dict:
    acts, d = upd["acts"], iso(upd["dataDate"])
    crit = lambda i: truthy(ru["crit"][i])
    kp = [kpi("finish_base", "Baseline finish", iso(cmp_["finBase"]), ""),
          kpi("finish_forecast", "Forecast finish", iso(cmp_["finUpd"]), "", "warn" if gt(cmp_["slipFin"], 0) else "pass"),
          kpi("finish_slip", "Slip of the project finish (calendar days)", cmp_["slipFin"], "days", "fail" if gt(cmp_["slipFin"], 0) else "pass"),
          kpi("pct_complete", "Complete (weighted by duration)", cmp_["pctComplete"], "%", "info"),
          kpi("critical_count", "Critical activities", len(cmp_["critU"]), "", "info"),
          kpi("new_critical", "New critical activities", len(cmp_["newCrit"]), "", "warn" if cmp_["newCrit"] else "pass"),
          kpi("lost_critical", "Activities no longer critical", len(cmp_["lost"]), "", "info"),
          kpi("oos_count", "Out-of-sequence activities", len(upd["oosList"]), "", "warn" if upd["oosList"] else "pass"),
          kpi("look_ahead", "Activities in the look-ahead", len(la), "", "info")]
    tables = []
    kr = key_rows(base, upd, rb, ru, ctx)
    if kr:
        tables.append({"id": "key_dates", "titleCode": "tbl.key_dates", "title": "Key dates and milestones",
                       "columns": [col("id", "Activity", "id"), col("name", "Name"), col("key", "Key date"), col("date", "Date required", "date"), col("base", "Baseline", "date"),
                                   col("forecast", "Forecast", "date"), col("slip", "Slip (days)", "num"), col("margin", "Margin to the key date (days)", "num"), col("status", "Status", "status")],
                       "rows": [{"id": acts[k["i"]]["code"], "_id": acts[k["i"]]["code"], "name": acts[k["i"]]["name"], "key": k["key"], "date": iso(k["date"]), "base": iso(k["baseline"]),
                                 "forecast": iso(ru["ef"][k["i"]]), "slip": k["slip"], "margin": k["margin"], "status": k["status"]} for k in kr]})
    else:
        tables.append({"id": "key_dates", "titleCode": "tbl.key_dates", "title": "Key dates and milestones",
                       "columns": [col("id", "Activity", "id"), col("name", "Name"), col("base", "Baseline", "date"), col("forecast", "Forecast", "date"), col("slip", "Slip (days)", "num")],
                       "rows": [{"id": acts[k["i"]]["code"], "_id": acts[k["i"]]["code"], "name": acts[k["i"]]["name"], "base": iso(rb["ef"][k["b"]]), "forecast": iso(ru["ef"][k["i"]]), "slip": k["slip"]}
                                for k in lim(cmp_["keys"], 60)]})
    if kr:
        risk = [k for k in kr if k["status"] in ("fail", "warn")]
        kp.append(kpi("key_margin", "Smallest margin to a key date (days)", js_min(*[1e9 if k["margin"] is None else k["margin"] for k in kr]), "days",
                      "fail" if any(k["status"] == "fail" for k in risk) else "warn" if risk else "pass"))
    tables.append({"id": "driver", "titleCode": "tbl.driver", "title": "Driving path to completion",
                   "columns": [col("id", "Activity", "id"), col("name", "Name"), col("start", "Start", "date"), col("finish", "Finish", "date"), col("slip", "Slip (days)", "num"), col("status", "Status")],
                   "rows": [{"id": acts[i]["code"], "_id": acts[i]["code"], "name": acts[i]["name"], "start": iso(ru["es"][i]), "finish": iso(ru["ef"][i]), "slip": cmp_["slip"][i],
                             "status": _status_cell(acts[i]["status"])} for i in lim(drv["path"], 80)]})
    tables.append({"id": "top_slip_wbs", "titleCode": "tbl.top_slip_wbs", "title": "Where the slip is, by WBS",
                   "columns": [col("wbs", "WBS"), col("slipped", "Activities slipped", "num"), col("n", "Activities", "num"), col("max", "Largest slip (days)", "num"), col("who", "Activity", "id")],
                   "rows": [{"wbs": o["wbs"], "slipped": o["slipped"], "n": o["n"], "max": o["max"], "who": o["who"], "_id": o["who"]} for o in lim(cmp_["groups"], 15)]})
    tables.append({"id": "top_slip_act", "titleCode": "tbl.top_slip_act", "title": "Activities with the largest slip",
                   "columns": ACT_COLS + [col("slip", "Slip (days)", "num")],
                   "rows": [U.act_row(upd, ru, i, {"slip": cmp_["slip"][i]}) for i in lim(cmp_["top"], 20)]})
    tables.append({"id": "look_ahead", "titleCode": "tbl.look_ahead", "title": "Look-ahead, " + js_str(p.get("lookahead_weeks")) + " weeks from the data date " + js_str(d),
                   "columns": [col("id", "Activity", "id"), col("name", "Name"), col("start", "Start", "date"), col("finish", "Finish", "date"), col("float", "Total float (wd)", "num"),
                               col("critical", "Critical"), col("pct", "Percent", "num")],
                   "rows": [{"id": acts[i]["code"], "_id": acts[i]["code"], "name": acts[i]["name"], "start": iso(ru["es"][i]), "finish": iso(ru["ef"][i]), "float": r1(ru["tf"][i]),
                             "critical": "yes" if crit(i) else "", "pct": acts[i].get("pct")} for i in lim(la, 120)]})
    if cmp_["newCrit"] or cmp_["lost"]:
        rows = [{"id": acts[i]["code"], "_id": acts[i]["code"], "name": acts[i]["name"], "change": {"code": "val.new_critical", "text": "new critical"}, "float": ru["tf"][i]} for i in cmp_["newCrit"]]
        rows += [{"id": acts[i]["code"], "_id": acts[i]["code"], "name": acts[i]["name"], "change": {"code": "val.lost_critical", "text": "no longer critical"},
                  "float": ru["tf"][i] if U.is_finite(ru["tf"][i]) else None} for i in cmp_["lost"]]
        tables.append({"id": "critical_changes", "titleCode": "tbl.critical_changes", "title": "Changes in the critical path",
                       "columns": [col("id", "Activity", "id"), col("name", "Name"), col("change", "Change"), col("float", "Total float (wd)", "num")], "rows": lim(rows, 150)})
    if upd["oosList"]:
        tables.append({"id": "oos", "titleCode": "tbl.oos", "title": "Out-of-sequence progress", "columns": ACT_COLS,
                       "rows": [U.act_row(upd, ru, upd["byCode"][c]["i"]) for c in upd["oosList"][:100]]})
    notes = []
    sf = cmp_["slipFin"]
    notes.append({"code": "upd.finish_slip", "params": {"from": iso(cmp_["finBase"]), "to": iso(cmp_["finUpd"]), "days": sf},
                  "text": "The forecast finish is " + js_str(iso(cmp_["finUpd"])) + ", " + js_str(sf) + " calendar days " + ("after" if ge(sf, 0) else "before") + " the baseline finish " + js_str(iso(cmp_["finBase"])) + "."})
    for k in [k for k in kr if k["status"] in ("fail", "warn")]:
        a = acts[k["i"]]
        notes.append({"code": "upd.key_risk", "params": {"name": k["key"] + " (" + a["code"] + ")", "date": iso(k["date"]), "to": iso(ru["ef"][k["i"]]), "days": k["margin"]},
                      "text": k["key"] + ": forecast " + js_str(iso(ru["ef"][k["i"]])) + " against the required " + js_str(iso(k["date"])) + ", margin " + js_str(k["margin"]) + " days (" + ("late" if k["status"] == "fail" else "at risk") + ")."})
    for k in ([] if kr else [k for k in cmp_["keys"] if k["slip"] != 0][:5]):
        a = acts[k["i"]]
        notes.append({"code": "upd.key_date", "params": {"name": a["code"] + " " + a["name"], "from": iso(rb["ef"][k["b"]]), "to": iso(ru["ef"][k["i"]]), "days": k["slip"]},
                      "text": a["name"] + " moves from " + js_str(iso(rb["ef"][k["b"]])) + " to " + js_str(iso(ru["ef"][k["i"]])) + " (" + js_str(k["slip"]) + " days)."})
    notes.append({"code": "upd.critical_changed", "params": {"count": len(cmp_["newCrit"]), "lost": len(cmp_["lost"])},
                  "text": js_str(len(cmp_["newCrit"])) + " activities became critical and " + js_str(len(cmp_["lost"])) + " are no longer critical."})
    if drv["cause"] >= 0:
        c = acts[drv["cause"]]
        notes.append({"code": "upd.driver", "params": {"name": c["code"] + " " + c["name"], "days": cmp_["slip"][drv["cause"]]},
                      "text": "The driving path contains " + c["name"] + ", which slipped " + js_str(cmp_["slip"][drv["cause"]]) + " days."})
    for o in cmp_["groups"][:3]:
        notes.append({"code": "upd.top_slip", "params": {"name": o["wbs"], "days": o["max"], "count": o["slipped"]},
                      "text": "WBS " + o["wbs"] + ": " + js_str(o["slipped"]) + " activities slipped, the largest by " + js_str(o["max"]) + " days."})
    ncrit = len([i for i in la if crit(i)])
    notes.append({"code": "upd.look_ahead", "params": {"count": len(la), "weeks": p.get("lookahead_weeks"), "critical": ncrit},
                  "text": js_str(len(la)) + " activities are planned in the next " + js_str(p.get("lookahead_weeks")) + " weeks, " + js_str(ncrit) + " of them critical."})
    if upd["oosList"]:
        notes.append({"code": "upd.oos", "params": {"count": len(upd["oosList"]), "mode": ru.get("mode")},
                      "text": js_str(len(upd["oosList"])) + " activities show out-of-sequence progress; " + ("retained logic" if ru.get("mode") == "retained" else "progress override") + " was used."})
    rows = []
    for i in drv["path"][-40:]:
        a = acts[i]
        b = base["byCode"].get(a["code"])
        row = {"id": a["code"], "name": a["name"], "start": iso(a["as"] if a["status"] != "ns" and a.get("as") is not None else ru["es"][i]), "finish": iso(ru["ef"][i])}
        if b:  # JS leaves these undefined (key absent in JSON) when the activity is not in the baseline
            row["baseStart"], row["baseFinish"] = iso(rb["es"][b["i"]]), iso(rb["ef"][b["i"]])
        row["critical"] = crit(i)
        if "pct" in a:
            row["pct"] = a["pct"]
        rows.append(row)
    return {"job": "update", "title": {"code": "res.update", "text": "Monthly update, data date " + js_str(d)}, "kpis": kp, "tables": tables, "notes": notes,
            "gantt": {"rangeStart": iso(js_min(ru["start"], rb["start"])), "rangeEnd": iso(js_max(ru["fin"], rb["fin"])), "dataDate": d, "rows": rows}, "disclaimer": U.DISCLAIMER_P6}
