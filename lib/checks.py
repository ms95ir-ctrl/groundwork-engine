"""Programme check: DCMA-14-style metrics on a schedule model. Thresholds are parameters; every number is computed here.

Port of checks.js, from the earlier JS tools (blob 52d02d6311529a6401c28b32be1af6552e36972c,
read-only). Same inputs give the same figures; JS number semantics are reproduced through lib/util.py.
`model` is a dict with the JS key names (acts, byCode, rels, defCal, dataDate, counts, notes, mustFinish, afterDD,
hasResources); `res` is a CPM result dict (es, ef, tf, L, off, loe, crit, n0, fin, start). cpm.longestPath and
cpm.run come from Platform's lib/cpm.py (imported only by critical_path_test and driver code).

Behaviour differences from the JS are listed in docs/plans/lib-port-notes.md.
"""
from __future__ import annotations

import re

from lib import util as U
from lib.util import (ACT_COLS, at, col, ge, gt, is_finite, iso, js_round, js_str, kpi, le, lim, lt, param, pct,
                           r1, truthy)

DEF = {"thr_logic": 5, "thr_leads": 0, "thr_lags": 5, "thr_fs": 90, "thr_hard": 5, "thr_float": 44, "thr_dur": 44,
       "thr_invalid": 0, "thr_lag_long": 44, "cpt_days": 200, "critical_thr": 0}
CONTRACT_RE = re.compile(r"key date|contract|completion|handover|hand-over|substantial|section|\bKD\d|taking.?over|fertigstellung|vertrag", re.I | re.A)


def population(model, res) -> list:
    """Incomplete, non-LOE, scheduled activities."""
    out = []
    for i in range(res["n0"]):
        if truthy(res["off"][i]) or truthy(res["loe"][i]):
            continue
        if model["acts"][i]["status"] == "cp":
            continue
        out.append(i)
    return out


def is_contractual(model, a, ctx=None) -> bool:
    k = a.get("cstr")
    if not k or k.get("d") is None:
        return False
    if ctx and ctx.get("keyDates") and len(ctx["keyDates"]):
        return iso(k["d"]) in ctx["keyDates"]
    return bool(a["kind"] == "ms" and CONTRACT_RE.search(a["name"] + " " + a["code"]))


def hard_list(model, res) -> list:
    return [i for i in population(model, res) if model["acts"][i].get("cstr") and model["acts"][i]["cstr"].get("hard")]


def propose(model, res, ctx=None) -> list:
    pop = population(model, res)
    nn = len(pop)
    hard = hard_list(model, res)
    con = [i for i in hard if is_contractual(model, model["acts"][i], ctx)]
    P = []

    def pm(key, label, why):
        P.append(param(key, "number", DEF[key], "par." + key, label, "why." + key, {"n": nn}, why, "default"))

    pm("thr_logic", "Missing logic limit (% of incomplete activities)", "Common programme-check practice allows up to 5% of activities with a missing predecessor or successor.")
    pm("thr_leads", "Leads (negative lags) allowed", "Leads make the logic hard to follow; the usual limit is none.")
    pm("thr_lags", "Lags limit (% of relationships)", "Lags hide work; up to 5% of relationships is the usual limit.")
    pm("thr_fs", "Finish-to-start share at least (%)", "At least 90% of relationships should be finish-to-start.")
    pm("thr_hard", "Hard constraints limit (% of incomplete activities)", "Hard constraints override the logic; up to 5% is the usual limit.")
    pm("thr_float", "High total float above (working days)", "44 working days is about two months of float.")
    pm("thr_dur", "High duration above (working days)", "44 working days is about two months for one activity.")
    pm("thr_invalid", "Invalid dates allowed", "Actual dates after the data date or forecast dates in the past are errors; none allowed.")
    pm("thr_lag_long", "Long lag above (working days)", "A lag longer than this many working days is listed as a long lag.")
    pm("cpt_days", "Critical path test delay (working days)", "The check adds this delay to the first driving activity and checks the finish moves by the same amount.")
    P.append(param("critical_thr", "number", 0, "par.critical_thr", "Critical when total float is at most (working days)", "why.critical_thr", {}, "An activity is critical when its total float is zero or less.", "default"))
    cal_read = any(x["code"] == "nrm.calendar_read" for x in model["notes"])
    P.append(param("calendar_reading", "select", "file" if cal_read else "hours", "par.calendar_reading", "Calendar reading", "why.calendar_reading", {"read": cal_read},
                   "Working weeks and holidays were found in the file's calendars." if cal_read else "The file has no detailed calendars; the week is derived from hours per day and per week.", "data",
                   [{"value": "file", "text": "Use the calendars in the file"}, {"value": "hours", "text": "Derive the week from hours per day and per week"}]))
    P.append(param("contract_codes", "multi", [model["acts"][i]["code"] for i in con], "par.contract_codes", "Constraints that look contractual (activity IDs)", "why.contract_codes", {"n": len(con), "hard": len(hard)},
                   (js_str(len(con)) + " of " + js_str(len(hard)) + " hard constraints are on milestones named like contract dates or on a key date.") if hard else "No hard constraints found.", "data",
                   [{"value": model["acts"][i]["code"], "text": model["acts"][i]["code"] + " " + model["acts"][i]["name"]} for i in hard]))
    return P


def _uniq(seq):
    return list(dict.fromkeys(seq))


def compute(model, res, p=None, ctx=None) -> list:
    p = {**DEF, **(p or {})}
    acts = model["acts"]
    pop = population(model, res)
    nn = len(pop)
    M = []
    code = lambda i: acts[i]["code"]
    ex = lambda a: [code(i) for i in a[:12]]
    in_pop = [0] * res["n0"]
    for i in pop:
        in_pop[i] = 1
    ip = lambda i: at(in_pop, i) or 0
    non_loe_succ = lambda i: len(acts[i]["succs"]) > 0
    non_loe_pred = lambda i: len(acts[i]["preds"]) > 0   # a relationship to an LOE task counts as a relationship
    first = last = -1
    for i in pop:
        if not non_loe_pred(i) and (first < 0 or res["es"][i] < res["es"][first]):
            first = i
        if not non_loe_succ(i) and (last < 0 or res["ef"][i] > res["ef"][last]):
            last = i
    no_pred = [i for i in pop if not non_loe_pred(i) and i != first]
    no_succ = [i for i in pop if not non_loe_succ(i) and i != last]
    miss = _uniq(no_pred + no_succ)
    M.append({"id": "logic_missing", "code": "chk.logic_missing", "count": len(miss), "total": nn, "value": pct(len(miss), nn), "unit": "%", "threshold": p["thr_logic"],
              "status": "pass" if le(pct(len(miss), nn), p["thr_logic"]) else "fail", "params": {"missingPred": len(no_pred), "missingSucc": len(no_succ), "n": nn},
              "ids": [code(i) for i in miss], "examples": ex(miss),
              "text": f"{len(miss)} of {nn} incomplete activities ({js_str(pct(len(miss), nn))}%) miss a predecessor ({len(no_pred)}) or a successor ({len(no_succ)}); limit {js_str(p['thr_logic'])}%.",
              "detail": {"noPred": [code(i) for i in no_pred], "noSucc": [code(i) for i in no_succ]}})
    M.append({"id": "open_ends", "code": "chk.open_ends", "count": len(no_succ), "total": nn, "value": len(no_succ), "unit": "", "threshold": 0, "status": "pass" if len(no_succ) == 0 else "fail",
              "params": {"n": len(no_succ)}, "ids": [code(i) for i in no_succ], "examples": ex(no_succ),
              "text": f"{len(no_succ)} activities have no successor (open end) although they are not the project finish."})
    # relationships among incomplete activities (both ends in the network)
    rels = [r for r in model["rels"] if (ip(r["from"]) and ip(r["to"])) or (ip(r["to"]) and acts[r["from"]]["kind"] != "loe")]
    leads = [r for r in rels if lt(r["lag"], 0)]
    lags = [r for r in rels if gt(r["lag"], 0)]
    long_lags = [r for r in lags if gt(r["lag"], p["thr_lag_long"])]
    not_fs = [r for r in rels if r["type"] != "FS"]
    rtxt = lambda r: acts[r["from"]]["code"] + " -> " + acts[r["to"]]["code"]
    M.append({"id": "leads", "code": "chk.leads", "count": len(leads), "total": len(rels), "value": len(leads), "unit": "", "threshold": p["thr_leads"], "status": "pass" if le(len(leads), p["thr_leads"]) else "fail",
              "params": {"n": len(leads)}, "ids": [acts[r["to"]]["code"] for r in leads], "examples": [rtxt(r) for r in leads[:12]],
              "text": f"{len(leads)} relationships have a lead (negative lag); limit {js_str(p['thr_leads'])}.", "rel": leads})
    M.append({"id": "lags", "code": "chk.lags", "count": len(lags), "total": len(rels), "value": pct(len(lags), len(rels)), "unit": "%", "threshold": p["thr_lags"],
              "status": "pass" if le(pct(len(lags), len(rels)), p["thr_lags"]) else "fail",
              "params": {"n": len(lags), "long": len(long_lags), "longFrom": p["thr_lag_long"], "total": len(rels)}, "ids": [acts[r["to"]]["code"] for r in lags], "examples": [rtxt(r) for r in long_lags[:12]],
              "text": f"{len(lags)} of {len(rels)} relationships ({js_str(pct(len(lags), len(rels)))}%) have a lag, {len(long_lags)} of them longer than {js_str(p['thr_lag_long'])} working days; limit {js_str(p['thr_lags'])}%.",
              "rel": lags, "longRel": long_lags})
    fs_share = pct(len(rels) - len(not_fs), len(rels))
    cnt = {"FS": 0, "SS": 0, "FF": 0, "SF": 0}
    for r in rels:
        cnt[r["type"]] = cnt.get(r["type"], 0) + 1
    M.append({"id": "rel_types", "code": "chk.rel_types", "count": len(not_fs), "total": len(rels), "value": fs_share, "unit": "%", "threshold": p["thr_fs"], "status": "pass" if ge(fs_share, p["thr_fs"]) else "fail",
              "params": {"fs": fs_share, "ss": cnt["SS"], "ff": cnt["FF"], "sf": cnt["SF"]}, "ids": [], "examples": [],
              "text": f"{js_str(fs_share)}% of relationships are finish-to-start (SS {cnt['SS']}, FF {cnt['FF']}, SF {cnt['SF']}); at least {js_str(p['thr_fs'])}% expected."})
    # hard constraints
    hard = hard_list(model, res)
    con = [i for i in hard if is_contractual(model, acts[i], ctx)]
    codes = p.get("contract_codes")
    con_sel = [i for i in hard if acts[i]["code"] in codes] if isinstance(codes, list) else con
    other = [i for i in hard if i not in con_sel]
    hc = 0 if (p.get("treat_other_hard") == "soft" or p.get("treat_other_hard") is False) else len(other)
    M.append({"id": "hard_constraints", "code": "chk.hard_constraints", "count": len(hard), "total": nn, "value": pct(hc, nn), "unit": "%", "threshold": p["thr_hard"], "status": "pass" if le(pct(hc, nn), p["thr_hard"]) else "fail",
              "params": {"n": len(hard), "contractual": len(con_sel), "other": len(other)}, "ids": [code(i) for i in hard], "examples": ex(other),
              "text": f"{len(hard)} hard constraints ({len(con_sel)} look contractual, {len(other)} do not); {js_str(pct(hc, nn))}% of incomplete activities (the non-contractual ones) counted against a limit of {js_str(p['thr_hard'])}%.",
              "detail": {"contractual": [code(i) for i in con_sel], "other": [code(i) for i in other]}})
    # float
    tf = res["tf"]
    hf = [i for i in pop if is_finite(tf[i]) and gt(tf[i], p["thr_float"])]
    nf = [i for i in pop if is_finite(tf[i]) and lt(tf[i], 0)]
    M.append({"id": "high_float", "code": "chk.high_float", "count": len(hf), "total": nn, "value": pct(len(hf), nn), "unit": "%", "threshold": p["thr_logic"], "status": "pass" if le(pct(len(hf), nn), 5) else "fail",
              "params": {"n": len(hf), "above": p["thr_float"]}, "ids": [code(i) for i in hf], "examples": ex(hf),
              "text": f"{len(hf)} of {nn} incomplete activities ({js_str(pct(len(hf), nn))}%) have total float above {js_str(p['thr_float'])} working days; limit 5%."})
    M.append({"id": "negative_float", "code": "chk.negative_float", "count": len(nf), "total": nn, "value": len(nf), "unit": "", "threshold": 0, "status": "pass" if len(nf) == 0 else "fail",
              "params": {"n": len(nf)}, "ids": [code(i) for i in nf], "examples": ex(nf), "text": f"{len(nf)} incomplete activities have negative total float."})
    hd = [i for i in pop if acts[i]["kind"] == "task" and gt(res["L"][i], p["thr_dur"])]
    M.append({"id": "high_duration", "code": "chk.high_duration", "count": len(hd), "total": nn, "value": pct(len(hd), nn), "unit": "%", "threshold": 5, "status": "pass" if le(pct(len(hd), nn), 5) else "fail",
              "params": {"n": len(hd), "above": p["thr_dur"]}, "ids": [code(i) for i in hd], "examples": ex(hd),
              "text": f"{len(hd)} activities ({js_str(pct(len(hd), nn))}%) have a duration above {js_str(p['thr_dur'])} working days; limit 5%."})
    # invalid dates
    dd = model.get("dataDate")
    bad: list = []
    if dd is not None:
        for a in acts:
            if a["kind"] == "loe":
                continue
            st = a.get("stored") or {}
            if (a.get("as") is not None and a["as"] > dd) or (a.get("af") is not None and a["af"] > dd):
                bad.append(a["i"])
            elif a["status"] == "ns" and st.get("es") is not None and st["es"] < dd:
                bad.append(a["i"])
            elif a["status"] == "ip" and st.get("ef") is not None and st["ef"] < dd and gt(a.get("rem"), 0):
                bad.append(a["i"])
    rem_on_100 = [a for a in acts if (a["status"] == "cp" and gt(a.get("remH"), 0)) or (ge(a.get("pct"), 100) and a["status"] != "cp" and gt(a.get("remH"), 0) and a["kind"] != "loe")]
    for a in rem_on_100:
        if a["i"] not in bad:
            bad.append(a["i"])
    M.append({"id": "invalid_dates", "code": "chk.invalid_dates", "count": len(bad), "total": len(acts), "value": len(bad), "unit": "", "threshold": p["thr_invalid"], "status": "pass" if le(len(bad), p["thr_invalid"]) else "fail",
              "params": {"n": len(bad), "afterDD": len(model["afterDD"]), "remaining100": len(rem_on_100)}, "ids": [code(i) for i in bad], "examples": ex(bad),
              "text": f"{len(bad)} activities have invalid dates ({len(model['afterDD'])} with actual dates after the data date, {len(rem_on_100)} with remaining duration on a finished activity)."})
    # resources
    has_rs = bool(model.get("hasResources"))
    no_rs = [i for i in pop if acts[i]["kind"] == "task" and gt(acts[i]["dur"], 0) and not truthy(acts[i].get("nrsrc"))] if has_rs else None
    if has_rs:
        M.append({"id": "resources_na", "code": "chk.resources_na", "count": len(no_rs), "total": nn, "value": pct(len(no_rs), nn), "unit": "%", "threshold": 0, "status": "pass" if len(no_rs) == 0 else "warn",
                  "params": {"n": len(no_rs), "available": True}, "ids": [code(i) for i in no_rs], "examples": ex(no_rs), "text": f"{len(no_rs)} activities with a duration have no resource assignment."})
    else:
        M.append({"id": "resources_na", "code": "chk.resources_na", "count": 0, "total": 0, "value": None, "unit": "", "status": "info", "params": {"available": False}, "ids": [], "examples": [],
                  "text": "The file has no resource assignments, so the resource check is not applicable."})
    # missed tasks and BEI (planned = target dates in the file)
    due, done_due, missed = [], 0, []
    if dd is not None:
        for a in acts:
            if a["kind"] == "loe":
                continue
            tfn = (a.get("stored") or {}).get("tf")
            if tfn is None or tfn > dd:
                continue
            due.append(a["i"])
            if a["status"] == "cp":
                done_due += 1
                if gt(a.get("af"), tfn):
                    missed.append(a["i"])
            else:
                missed.append(a["i"])
    if due and model["counts"]["complete"] + model["counts"]["active"] > 0:
        bei = js_round(done_due / len(due) * 100) / 100
        M.append({"id": "missed_tasks", "code": "chk.missed_tasks", "count": len(missed), "total": len(due), "value": pct(len(missed), len(due)), "unit": "%", "threshold": 5,
                  "status": "pass" if le(pct(len(missed), len(due)), 5) else "fail", "params": {"n": len(missed), "due": len(due)}, "ids": [code(i) for i in missed], "examples": ex(missed),
                  "text": f"{len(missed)} of {len(due)} activities planned to finish by the data date finished late or are not finished."})
        M.append({"id": "bei", "code": "chk.bei", "count": done_due, "total": len(due), "value": bei, "unit": "", "threshold": 0.95, "status": "pass" if done_due / len(due) >= 0.95 else "fail",
                  "params": {"done": done_due, "due": len(due)}, "ids": [], "examples": [],
                  "text": f"Baseline execution index {js_str(bei)}: {done_due} of {len(due)} activities due by the data date are finished."})
    else:
        M.append({"id": "missed_tasks", "code": "chk.missed_tasks", "count": 0, "total": 0, "value": None, "unit": "%", "status": "info", "params": {"available": False}, "ids": [], "examples": [],
                  "text": "No activity is planned to finish before the data date, so missed tasks cannot be measured."})
        M.append({"id": "bei", "code": "chk.bei", "count": 0, "total": 0, "value": None, "unit": "", "status": "info", "params": {"available": False}, "ids": [], "examples": [],
                  "text": "Baseline execution index is not applicable before any activity is due."})
    # critical path length index
    pc = model["defCal"]
    frm = dd if dd is not None else res["start"]
    if model.get("mustFinish") is not None and gt(res["fin"], -1e8):
        cpl = U.js_max(1, pc.cnt(res["fin"] + 1) - pc.cnt(frm))
        tfp = pc.cnt(model["mustFinish"] + 1) - pc.cnt(res["fin"] + 1)
        cpli = js_round((cpl + tfp) / cpl * 100) / 100
        M.append({"id": "cpli", "code": "chk.cpli", "count": 0, "total": 0, "value": cpli, "unit": "", "threshold": 0.95, "status": "pass" if cpli >= 0.95 else "fail",
                  "params": {"cpl": cpl, "float": tfp, "finish": iso(res["fin"]), "target": iso(model["mustFinish"])}, "ids": [], "examples": [],
                  "text": f"Critical path length index {js_str(cpli)}: {js_str(cpl)} working days of critical path, {js_str(tfp)} working days of float to the planned finish {js_str(iso(model['mustFinish']))}."})
    else:
        M.append({"id": "cpli", "code": "chk.cpli", "count": 0, "total": 0, "value": None, "unit": "", "status": "info", "params": {"available": False}, "ids": [], "examples": [],
                  "text": "No planned finish date in the file, so the critical path length index is not applicable."})
    return M


def critical_path_test(model, res, p=None, opts=None) -> dict:
    """Delay the first driving activity and check the finish moves by the same number of working days."""
    p = {**DEF, **(p or {})}
    longest = U.cpm_fn("longestPath", "longest_path")
    run = U.cpm_fn("run")
    path = [i for i in longest(res) if not truthy(res["loe"][i]) and model["acts"][i] and model["acts"][i]["status"] != "cp"]
    if not path:
        return {"id": "critical_path_test", "code": "chk.critical_path_test", "status": "info", "value": None, "count": 0, "total": 0, "ids": [], "examples": [], "params": {"available": False},
                "text": "No incomplete critical activity, so the critical path test is not applicable."}
    t, days = path[0], p["cpt_days"]
    r2 = run(model, {**(opts or {}), "delay": {t: days}})
    if r2.get("error"):
        return {"id": "critical_path_test", "code": "chk.critical_path_test", "status": "fail", "value": None, "count": 0, "total": 0, "ids": [], "examples": [], "params": {"error": r2["error"]},
                "text": "The test could not run: " + str(r2["error"])}
    pc = model["defCal"]
    moved = pc.cnt(r2["fin"] + 1) - pc.cnt(res["fin"] + 1)
    ok = abs(moved - days) <= 1
    a = model["acts"][t]
    return {"id": "critical_path_test", "code": "chk.critical_path_test", "status": "pass" if ok else "fail", "value": moved, "unit": "wd", "count": 0, "total": 0, "threshold": days,
            "ids": [a["code"]], "examples": [a["code"]], "params": {"activity": a["code"], "delay": days, "moved": moved, "newFinish": iso(r2["fin"])},
            "text": f"Adding {js_str(days)} working days to {a['code']} moved the project finish by {js_str(moved)} working days ({'as expected' if ok else 'the path does not carry the delay through'})."}


def build(model, res, M, p=None, ctx=None) -> dict:
    p = {**DEF, **(p or {})}
    find = lambda id_: next((m for m in M if m["id"] == id_), None)
    tables: list = []
    acts = model["acts"]
    kp: list = []
    order = ["logic_missing", "leads", "lags", "rel_types", "hard_constraints", "high_float", "negative_float", "high_duration", "invalid_dates", "resources_na", "missed_tasks",
             "critical_path_test", "cpli", "bei", "open_ends"]
    for id_ in order:
        m = find(id_)
        if not m:
            continue
        kp.append(kpi(id_, id_.replace("_", " "), m.get("value"), m.get("unit"), m.get("status")))
        kp[-1]["code"] = m["code"]
    tables.append({"id": "metrics", "titleCode": "tbl.metrics", "title": "Programme check, metric by metric",
                   "columns": [col("metric", "Check"), col("value", "Result", "num"), col("limit", "Limit", "num"), col("status", "Status", "status"), col("text", "What the check found")],
                   "rows": [{"metric": {"code": "kpi." + m["id"], "text": m["id"].replace("_", " ")}, "value": m.get("value"), "limit": "" if m.get("threshold") is None else m["threshold"], "status": m["status"],
                             "text": {"code": m["code"] + (".na" if m["params"].get("available") is False else ".error" if truthy(m["params"].get("error")) else ""), "params": m["params"], "text": m["text"]}}
                            for m in (find(i) for i in order) if m]})

    def list_table(id_, title, ids):
        if not ids:
            return
        rows = [U.act_row(model, res, model["byCode"][c]["i"]) for c in lim(ids, 200)]
        tables.append({"id": id_, "titleCode": "tbl." + id_, "title": title, "columns": ACT_COLS, "rows": rows})

    hl = find("logic_missing")["detail"]
    list_table("missing_pred", "Activities without predecessor", hl["noPred"])
    list_table("open_ends", "Activities without successor (open ends)", hl["noSucc"])

    def rel_table(id_, title, rels):
        if not rels:
            return
        tables.append({"id": id_, "titleCode": "tbl." + id_, "title": title,
                       "columns": [col("id", "Successor", "id"), col("pred", "Predecessor", "id"), col("type", "Type"), col("lag", "Lag (wd)", "num"), col("name", "Name")],
                       "rows": [{"id": acts[r["to"]]["code"], "_id": acts[r["to"]]["code"], "pred": acts[r["from"]]["code"], "type": r["type"], "lag": r["lag"], "name": acts[r["to"]]["name"]} for r in lim(rels, 200)]})

    rel_table("leads", "Leads (negative lags)", find("leads").get("rel"))
    rel_table("long_lags", "Long lags", find("lags").get("longRel"))
    hc = find("hard_constraints")
    if hc["ids"]:
        rows = []
        for c in hc["ids"][:200]:
            a = model["byCode"][c]
            rows.append({"id": c, "_id": c, "name": a["name"], "constraint": a["cstr"].get("type"), "date": iso(a["cstr"].get("d")), "contract": "yes" if c in hc["detail"]["contractual"] else "no"})
        tables.append({"id": "hard_constraints", "titleCode": "tbl.hard_constraints", "title": "Hard constraints",
                       "columns": [col("id", "Activity", "id"), col("name", "Name"), col("constraint", "Constraint"), col("date", "Constraint date", "date"), col("contract", "Looks contractual")], "rows": rows})
    list_table("high_float", "High total float", find("high_float")["ids"])
    list_table("negative_float", "Negative total float", find("negative_float")["ids"])
    list_table("high_duration", "High duration", find("high_duration")["ids"])
    list_table("invalid_dates", "Invalid dates", find("invalid_dates")["ids"])
    mt = find("missed_tasks")
    if mt and mt["ids"]:
        list_table("missed_tasks", "Missed tasks", mt["ids"])
    failed = len([m for m in M if m["status"] == "fail"])
    tested = len([m for m in M if m["status"] in ("pass", "fail")])
    kp.insert(0, kpi("failed", "Checks failed", failed, "/ " + str(tested), "fail" if failed else "pass"))
    longest = U.cpm_fn("longestPath", "longest_path")
    crit_rows = [{"id": acts[i]["code"], "name": acts[i]["name"], "start": iso(res["es"][i]), "finish": iso(res["ef"][i]), "critical": True, "pct": acts[i].get("pct")}
                 for i in [i for i in longest(res) if not truthy(res["loe"][i])][-60:]]
    notes = [{"code": m["code"], "params": m["params"], "text": m["text"]} for m in M if m["status"] == "fail"]
    out = {"job": "check", "title": {"code": "res.check", "text": "Programme check of " + (model.get("name") or "the programme")}, "kpis": kp, "tables": tables, "notes": notes}
    if crit_rows:
        out["gantt"] = {"rangeStart": iso(res["start"]), "rangeEnd": iso(res["fin"]), "dataDate": iso(model.get("dataDate")), "rows": crit_rows}
    out["disclaimer"] = U.DISCLAIMER_P6
    return out
