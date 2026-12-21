"""lib/cpm.py against the original JS (the earlier JS tools (cpm.js), blob b7b48700b469b243ad09eba49f927ceabbd1e85e).

Expected values in fixtures/cpm_js_expected.json were captured by running the ORIGINAL cpm.js and xer.js (byte-identical
to main) with node on: (1) the "cpm:" cases of the earlier JS tools (run.js), same inputs (cases 1-19), (2) the Northgate
quality-check demo network, (3) 40 seeded random networks (all link types, +/- lags, two calendars with holidays,
constraints, start/finish milestones). fixtures/gen_cpm_cases.js is the generator (needs the JS sources next to it).
Every start, finish, late date, total float, free float, critical flag, driving predecessor and longest path must match.

Assertions that need XER parsing or LOE-with-NaN-float semantics are covered through the same fixtures; the JS-only
tests in run.js for xer.js, checks.js, update.js, jobs.js are not ported here (not part of cpm.js).
"""
import json
import math
from pathlib import Path

import pytest

from lib import cpm

HERE = Path(__file__).parent
CASES = json.loads((HERE / "fixtures" / "cpm_js_expected.json").read_text())
CK = {"CS_MSO": "SO", "CS_MEO": "FO", "CS_MSOA": "SA", "CS_MEOA": "FA", "CS_MSOB": "SB", "CS_MEOB": "FB",
      "CS_MANDSTART": "MS", "CS_MANDFIN": "MF", "CS_ALAP": "AL"}
WK5 = [0, 8, 8, 8, 8, 8, 0]


def build(case):
    """Mirror of xer.js toModel for the fields cpm.js reads."""
    spec = case["spec"]
    ps = cpm.pd(case["planStart"])
    base, span = ps - 400, 5000
    cal_specs = spec["cals"] or [{"id": 1, "name": "5d", "week": WK5, "def": "Y"}]
    cals = {}
    for c in cal_specs:
        exc = {cpm.pd(h): 0 for h in c.get("hol", [])}
        cals[c["id"]] = cpm.make_calendar(c["week"], base, span, exc, id=c["id"], name=c["name"])
    default = next((c["id"] for c in cal_specs if c.get("def") == "Y"), cal_specs[0]["id"])
    acts, by = [], {}
    for t in spec["tasks"]:
        tt = t.get("task_type", "TT_Task")
        kind = "loe" if tt == "TT_LOE" else "ms" if tt in ("TT_Mile", "TT_FinMile") else "task"
        cal = cals[t.get("clndr_id", default)]
        hpd = cal.hpd
        dur_h = t["days"] * 8
        act_s, act_e = t.get("act_start_date"), t.get("act_end_date")
        status = "cp" if act_e else "ip" if act_s else "ns"
        rem_h = t.get("remain_drtn_hr_cnt", dur_h)
        a = {"id": t["code"], "name": t["code"], "cal": t.get("clndr_id", default), "kind": kind, "finMs": tt == "TT_FinMile",
             "dur": math.ceil(dur_h / hpd - 1e-9) if dur_h > 0 else 0, "status": status,
             "rem": 0 if status == "cp" else (max(1, math.ceil(rem_h / hpd - 1e-9)) if rem_h > 0 else 0),
             "as": act_s[:10] if act_s else None, "af": act_e[:10] if act_e else None}
        ck = CK.get(t.get("cstr_type"))
        if ck and t.get("cstr_date"):
            a["cstr"] = {"k": ck, "d": t["cstr_date"][:10]}
        acts.append(a)
        by[t["code"]] = a
    rels = []
    for p in spec["preds"]:
        typ = p[2] if len(p) > 2 else "FS"
        lag_h = p[3] if len(p) > 3 else 0
        pc = cals[by[p[0]]["cal"]]
        rels.append({"from": p[0], "to": p[1], "type": typ, "lag": round(lag_h / pc.hpd)})
    return cpm.build_model(acts, rels, case["planStart"], case["dataDate"], cals=cals, default_cal=default, dd_next=False)


def run_case(case):
    m = build(case)
    copt = dict(case["copt"])
    if copt.get("delay"):
        copt["delay"] = {m["byCode"][c]["i"]: v for c, v in copt["delay"].items()}
    return m, cpm.run(m, copt)


def _eq(got, exp):
    if exp is None:
        return got is None or (isinstance(got, float) and math.isnan(got))
    return got == exp


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_matches_original_js(case):
    m, r = run_case(case)
    exp = case["expected"]
    if "error" in exp:
        assert r["error"] == exp["error"]
        assert r["loop"] == exp["loop"]
        return
    assert "error" not in r
    assert cpm.to_iso(r["fin"]) == exp["fin"] and cpm.to_iso(r["start"]) == exp["start"]
    for a in m["acts"]:
        e, i = exp["acts"][a["code"]], a["i"]
        assert cpm.to_iso(r["es"][i]) == e["es"], (a["code"], "es")
        assert cpm.to_iso(r["ef"][i]) == e["ef"], (a["code"], "ef")
        assert cpm.to_iso(r["ls"][i]) == e["ls"], (a["code"], "ls")
        assert cpm.to_iso(r["lf"][i]) == e["lf"], (a["code"], "lf")
        assert _eq(r["tf"][i], e["tf"]), (a["code"], "tf", r["tf"][i], e["tf"])
        assert _eq(r["ff"][i], e["ff"]), (a["code"], "ff", r["ff"][i], e["ff"])
        assert r["crit"][i] == e["crit"], (a["code"], "crit")
        assert (None if r["drv"][i] < 0 else m["acts"][r["drv"][i]]["code"]) == e["drv"], (a["code"], "drv")
    assert [m["acts"][i]["code"] for i in cpm.longest_path(r)] == exp["longest"]


# ---- the original JS assertions of run.js, restated on the same inputs (cases 1-19) -----------------------
def S(name):
    case = next(c for c in CASES if c["name"] == name)
    m, r = run_case(case)
    g = lambda code: m["byCode"][code]["i"]
    return m, r, (lambda c: cpm.to_iso(r["es"][g(c)])), (lambda c: cpm.to_iso(r["ef"][g(c)])), (lambda c: r["tf"][g(c)])


def test_js_fs_weekend_and_holiday():
    _, _, s, f, _ = S("fs_weekend_holiday")
    assert (s("A"), f("A"), s("B"), f("B")) == ("2026-11-02", "2026-11-06", "2026-11-10", "2026-11-11")


def test_js_ss_ff_sf_with_lags():
    _, _, s, f, _ = S("ss_ff_sf_lags")
    assert (s("S"), f("F"), s("F"), f("G")) == ("2026-11-04", "2026-11-09", "2026-11-06", "2026-11-02")


def test_js_negative_lag_overlaps():
    assert S("negative_lag")[2]("B") == "2026-11-05"


def test_js_lag_uses_predecessors_calendar():
    _, _, s, f, _ = S("lag_pred_calendar")
    assert (f("A"), s("B")) == ("2026-11-05", "2026-11-09")


def test_js_per_activity_calendars():
    _, _, s, f, _ = S("per_activity_calendars")
    assert (f("A"), s("B"), f("B"), s("C")) == ("2026-11-04", "2026-11-05", "2026-11-08", "2026-11-09")


def test_js_milestones():
    _, _, s, f, tf = S("start_milestone")
    assert s("M") == f("M") == "2026-11-04"
    _, _, s, f, tf = S("finish_milestone")
    assert (f("M"), s("B"), tf("M")) == ("2026-11-03", "2026-11-04", 0)
    _, _, s, f, tf = S("start_milestone_successor")
    assert (s("M"), s("B"), tf("M")) == ("2026-11-04", "2026-11-04", 0)


def test_js_float_critical_and_threshold():
    m, r, _, _, tf = S("float_critical")
    assert (tf("A"), tf("B"), tf("Z")) == (5, 0, 0)
    m2, r2, *_ = S("float_threshold5")
    assert r2["crit"][m2["byCode"]["A"]["i"]] == 1


def test_js_constraints():
    assert S("cstr_snet")[2]("A") == "2026-11-10"
    _, _, _, _, tf = S("cstr_fnlt")
    assert tf("B") < 0 and tf("A") < 0
    assert S("cstr_mand_start")[2]("A") == "2026-11-16"


def test_js_loop_reports_activities():
    case = next(c for c in CASES if c["name"] == "loop")
    _, r = run_case(case)
    assert r["error"] == "loop_in_logic" and "B" in r["loop"] and "C" in r["loop"] and "A" not in r["loop"]


def test_js_loe_hammock():
    _, _, s, f, tf = S("loe_hammock")
    assert f("L") == f("B") and math.isnan(tf("L"))


def test_js_progress_retained_vs_override():
    m, ret, *_ = S("progress_retained")
    _, ovr, *_ = S("progress_override")
    i = m["byCode"]["B"]["i"]
    assert cpm.to_iso(ovr["ef"][i]) == "2026-11-10"
    assert ret["ef"][i] > ovr["ef"][i] and cpm.to_iso(ret["es"][i]) == "2026-11-03"
    assert cpm.to_iso(ret["es"][m["byCode"]["P"]["i"]]) == "2026-11-02"


def test_js_delay_moves_finish_by_six():
    _, r1, *_ = S("delay")
    _, r0, *_ = S("no_delay")
    assert r1["fin"] - r0["fin"] == 6


def test_northgate_demo_numbers_from_the_original_js():
    exp = next(c for c in CASES if c["name"] == "northgate_qc")["expected"]
    assert exp["fin"] == "2026-07-29"
    # DIFFERENCE worth knowing: the original longestPath() stops at A011 because the finish milestone MS12 sits on
    # A011's finish day (a tie, and ties keep the smaller index). The spec's demo path includes MS12 (the demo
    # calculator took the last tied activity in order). The planner tool adds MS12 itself; see calc.py.
    assert exp["longest"] == ["A001", "A002", "A003", "A004", "A005", "A009", "A010", "A011"]
    assert [exp["acts"][c]["tf"] for c in ("A001", "A006", "A008", "A010", "MS12", "A013", "A014", "A015")] == [-42, -20, -19, -43, -43, 54, 104, 88]


def test_calendar_and_disclaimer():
    c = cpm.make_calendar(WK5, cpm.pd("2026-01-01"), 400)
    assert c.next(cpm.pd("2026-03-07")) == cpm.pd("2026-03-09")      # Saturday -> Monday
    assert c.prev(cpm.pd("2026-03-08")) == cpm.pd("2026-03-06")      # Sunday -> Friday
    assert "not verified against P6" in cpm.DISCLAIMER and "not verified against P6" in cpm.__doc__
    assert "b7b48700b469b243ad09eba49f927ceabbd1e85e" in cpm.__doc__


# ---- regression: a finish milestone that ties the last activity keeps its ES/EF (never None) -----------------
def test_finish_milestone_tying_last_activity_has_dates_like_the_original_js():
    """JS longestPath() stops at A011 (MS12 ties it on the finish day and drops off the path), but MS12 still has
    ES/EF/LS/LF/float. Expected values captured from the original JS by fixtures/gen_tie_milestone.js."""
    import json
    import pathlib
    fx = pathlib.Path(__file__).parent / "fixtures"
    net = json.loads((fx / "tie_milestone_network.json").read_text())
    exp = json.loads((fx / "tie_milestone_expected.json").read_text())
    acts = net["activities"]
    m = cpm.build_model(acts, net["relationships"], net["plan_start"], net["data_date"], dd_next=net["dd_next"])
    r = cpm.run(m)
    assert "error" not in r
    for a in acts:
        e, i = exp["acts"][a["id"]], m["byCode"][a["id"]]["i"]
        got = {"es": cpm.to_iso(r["es"][i]), "ef": cpm.to_iso(r["ef"][i]), "ls": cpm.to_iso(r["ls"][i]),
               "lf": cpm.to_iso(r["lf"][i]), "crit": r["crit"][i]}
        assert got == {k: e[k] for k in got}, a["id"]
        assert _eq(r["tf"][i], e["tf"]), a["id"]
    i12, i11 = m["byCode"]["MS12"]["i"], m["byCode"]["A011"]["i"]
    assert cpm.to_iso(r["es"][i12]) == cpm.to_iso(r["ef"][i12]) == exp["acts"]["MS12"]["ef"] == "2026-06-08"
    assert r["ef"][i12] == r["ef"][i11]                                   # the tie
    assert [m["acts"][i]["code"] for i in cpm.longest_path(r)] == exp["longest"] == ["A005", "A007", "A010", "A011"]
