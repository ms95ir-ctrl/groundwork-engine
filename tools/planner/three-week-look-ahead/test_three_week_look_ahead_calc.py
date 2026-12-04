"""Reproduces the synthetic demo numbers of spec PR #69 exactly."""
import importlib.util, json, pathlib

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("pl_lookahead_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s); _s.loader.exec_module(calc)
D = json.loads((HERE / "fixtures" / "demo.json").read_text())
L = calc.build_lookahead(D["activities"], D["data_date"], D["lookahead_weeks"], D["capacity_crew_days_per_week"], D["key_date"])


def test_window_and_weeks():
    assert (L["window"]["start"], L["window"]["end"]) == ("2026-05-01", "2026-05-22")
    assert [(w["week"], w["start"], w["end"]) for w in L["window"]["week_spans"]] == [
        ("W1", "2026-05-01", "2026-05-07"), ("W2", "2026-05-08", "2026-05-14"), ("W3", "2026-05-15", "2026-05-22")]


def test_selection_and_order():
    assert [a["id"] for a in L["activities"]] == ["A005", "A008", "A007", "A009", "A010"]
    assert L["outside_window"] == ["A011"]       # A011 starts 2026-06-02; MS12 is a milestone


def test_activity_table():
    got = {a["id"]: (a["remaining_wd"], a["early_start"], a["early_finish"], a["total_float_wd"], a["critical"],
                     a["crew"], a["material"], a["weeks"]) for a in L["activities"]}
    assert got == {
        "A005": (7, "2026-04-23", "2026-05-12", -6, True, "Concrete", "Formwork, ready-mix", ["W1", "W2"]),
        "A008": (4, "2026-05-04", "2026-05-07", 3, False, "MEICA", "Outlet valves", ["W1"]),
        "A007": (6, "2026-05-13", "2026-05-20", -6, True, "MEICA", "Inlet pumps, valves", ["W2", "W3"]),
        "A009": (5, "2026-05-13", "2026-05-19", -5, True, "Concrete", "Precast roof units", ["W2", "W3"]),
        "A010": (8, "2026-05-21", "2026-06-01", -6, True, "Electrical", "ICA panels", ["W3"])}


def test_counts():
    assert L["counts"]["in_window"] == 5 and L["counts"]["critical"] == 4
    assert L["counts"]["critical_ids"] == ["A005", "A007", "A009", "A010"]


def test_crew_loading():
    assert [(c["crew"], c["activities"], c["crew_days"], c["breakdown"]) for c in L["crew_loading"]] == [
        ("Concrete", 2, 13, "A005 (8 wd), A009 (5 wd)"),
        ("MEICA", 2, 10, "A008 (4 wd), A007 (6 wd)"),
        ("Electrical", 1, 2, "A010 (2 wd)")]


def test_weekly_loading_and_flags():
    assert [(w["week"], w["crew"], w["crew_days"], w["capacity"], w["flag"]) for w in L["weekly_loading"]] == [
        ("W1", "Concrete", 5, 4, "OVER"), ("W1", "MEICA", 4, 4, "ok"),
        ("W2", "Concrete", 5, 4, "OVER"), ("W2", "MEICA", 2, 4, "ok"),
        ("W3", "MEICA", 4, 4, "ok"), ("W3", "Concrete", 3, 4, "ok"), ("W3", "Electrical", 2, 4, "ok")]
    assert L["counts"]["over_flags"] == 2


def test_material_need_by():
    assert [(m["id"], m["material"], m["need_by"], m["weeks"]) for m in L["materials"]] == [
        ("A005", "Formwork, ready-mix", "2026-04-23", ["W1", "W2"]), ("A008", "Outlet valves", "2026-05-04", ["W1"]),
        ("A007", "Inlet pumps, valves", "2026-05-13", ["W2", "W3"]), ("A009", "Precast roof units", "2026-05-13", ["W2", "W3"]),
        ("A010", "ICA panels", "2026-05-21", ["W3"])]
    assert L["flags"]["need_by_past"] == [{"id": "A005", "material": "Formwork, ready-mix", "need_by": "2026-04-23"}]


def test_no_capacity_no_flag():
    l = calc.build_lookahead(D["activities"], D["data_date"], 3, None)
    assert all(w["flag"] == "ok" for w in l["weekly_loading"])


def test_no_crew_flag_and_missing_assignments():
    acts = D["activities"] + [{"id": "X1", "name": "x", "status": "not_started", "milestone": False, "remaining_wd": 2,
                               "early_start": "2026-05-05", "early_finish": "2026-05-06", "total_float_wd": 2, "crew": None, "material": None}]
    l = calc.build_lookahead(acts, D["data_date"], 3, 4)
    assert l["flags"]["no_crew"] == ["X1"]
    assert calc.missing_assignments(acts, D["data_date"]) == [{"id": "X1", "crew": None, "material": None}]


def test_six_week_window_is_a_parameter():
    l = calc.build_lookahead(D["activities"], D["data_date"], 6, 4)
    assert l["window"]["end"] == "2026-06-12" and len(l["window"]["week_spans"]) == 6
    # A011 has no early finish in the spec's demo data, so it cannot be selected even in a wider window
    assert "A011" not in [a["id"] for a in l["activities"]]


def test_disclaimer_present():
    assert L["disclaimer"] == "Dates are recalculated by our own scheduling code; the CPM is not verified against P6."


# ---- lib/cpm.py recompute -----------------------------------------------------------------------------------
ROWS = calc.recompute(D["network"])
R = calc.build_lookahead(ROWS, D["data_date"], D["lookahead_weeks"], D["capacity_crew_days_per_week"], D["key_date"])


def test_recompute_matches_input_schedule_exactly():
    assert calc.compare_with_input(ROWS, D["activities"]) == []


def test_recomputed_lookahead_equals_spec_numbers():
    # same assertions as the input-schedule run: selection, criticality, crew-days, weekly flags, need-by
    assert [a["id"] for a in R["activities"]] == ["A005", "A008", "A007", "A009", "A010"]
    assert R["counts"]["in_window"] == 5 and R["counts"]["critical"] == 4
    assert R["counts"]["critical_ids"] == ["A005", "A007", "A009", "A010"]
    assert [(c["crew"], c["crew_days"]) for c in R["crew_loading"]] == [("Concrete", 13), ("MEICA", 10), ("Electrical", 2)]
    assert [(w["week"], w["crew"], w["crew_days"], w["flag"]) for w in R["weekly_loading"] if w["flag"] == "OVER"] == [
        ("W1", "Concrete", 5, "OVER"), ("W2", "Concrete", 5, "OVER")]
    assert R["flags"]["need_by_past"] == [{"id": "A005", "material": "Formwork, ready-mix", "need_by": "2026-04-23"}]
    assert R["activities"] == L["activities"] and R["weekly_loading"] == L["weekly_loading"]
    assert R["materials"] == L["materials"] and R["crew_loading"] == L["crew_loading"]


def test_recomputed_dates_and_float():
    by = {r["id"]: r for r in ROWS}
    assert (by["A005"]["early_start"], by["A005"]["early_finish"], by["A005"]["total_float_wd"]) == ("2026-04-23", "2026-05-12", -6)
    assert (by["A008"]["early_start"], by["A008"]["early_finish"], by["A008"]["total_float_wd"]) == ("2026-05-04", "2026-05-07", 3)
    assert (by["A009"]["early_finish"], by["A009"]["total_float_wd"]) == ("2026-05-19", -5)
    assert (by["A010"]["early_finish"], by["A010"]["total_float_wd"]) == ("2026-06-01", -6)
    assert by["A011"]["early_start"] == "2026-06-02"


def test_float_is_none_for_completed_and_dates_blank():
    by = {r["id"]: r for r in ROWS}
    for i in ("A001", "A004", "A006", "A013"):
        assert by[i]["status"] == "complete" and by[i]["total_float_wd"] is None and by[i]["early_start"] is None


def test_differences_reported_when_input_disagrees():
    stated = json.loads(json.dumps(D["activities"]))
    next(a for a in stated if a["id"] == "A009")["early_finish"] = "2026-05-20"
    next(a for a in stated if a["id"] == "A007")["total_float_wd"] = -4
    diffs = calc.compare_with_input(ROWS, stated)
    assert diffs == [{"id": "A007", "field": "total_float_wd", "input": -4, "recomputed": -6},
                     {"id": "A009", "field": "early_finish", "input": "2026-05-20", "recomputed": "2026-05-19"}] or \
        sorted(map(str, diffs)) == sorted(map(str, [
            {"id": "A009", "field": "early_finish", "input": "2026-05-20", "recomputed": "2026-05-19"},
            {"id": "A007", "field": "total_float_wd", "input": -4, "recomputed": -6}]))


def test_tie_caveat_longest_path_drops_tied_finish_milestone():
    """lib/cpm.longest_path keeps the lower index on ties: MS12 and A011 both finish 2026-06-08, so the path ends
    at A011. The look-ahead never uses longest_path (milestones are excluded from the list anyway)."""
    acts = [{k: v for k, v in a.items() if k not in ("crew", "material")} for a in D["network"]["activities"]]
    m = calc.cpm.build_model(acts, D["network"]["relationships"], D["network"]["plan_start"], D["network"]["data_date"], dd_next=True)
    res = calc.cpm.run(m)
    ms12, a011 = m["byCode"]["MS12"]["i"], m["byCode"]["A011"]["i"]
    assert res["ef"][ms12] == res["ef"][a011]
    path = [m["acts"][i]["code"] for i in calc.cpm.longest_path(res)]
    assert path == ["A005", "A007", "A010", "A011"] and "MS12" not in path
    assert "MS12" not in [a["id"] for a in R["activities"]]


def test_no_recompute_wording_left():
    src = (HERE / "calc.py").read_text()
    assert "not recomputed" not in src and "input schedule and are not" not in src


# ---- finish-no-later-than constraints (MS12) ----
import copy as _copy
import json as _json
import pathlib as _pl

_NET = _json.loads((_pl.Path(__file__).parent / "fixtures" / "demo.json").read_text())["network"]


def _constraints(net=None, key_date="2026-05-29"):
    rows = calc.recompute(net or _NET)
    return rows, calc.constraint_checks(rows, key_date)


def test_ms12_keeps_stated_constraint_beside_computed_dates():
    rows, _ = _constraints()
    ms = next(r for r in rows if r["id"] == "MS12")
    assert (ms["constraint_type"], ms["stated_constraint_date"]) == ("FNLT", "2026-05-29")
    assert ms["early_start"] == ms["early_finish"] == "2026-06-08" and ms["total_float_wd"] == -6


def test_ms12_breach_days_and_severity_high_via_key_date():
    _, cs = _constraints()
    assert len(cs) == 1
    c = cs[0]
    assert c["id"] == "MS12" and c["breached"]
    assert c["slip_calendar_days"] == 10          # 2026-05-29 -> 2026-06-08
    assert c["slip_working_days"] == 6            # 1-5 June and 8 June (Mon-Fri)
    assert c["slip_working_days"] == -c["total_float_wd"]
    assert c["contractual"] and c["severity"] == "high"


def test_not_contractual_without_flag_or_key_date_is_medium():
    _, cs = _constraints(key_date=None)
    assert cs[0]["breached"] and not cs[0]["contractual"] and cs[0]["severity"] == "medium"


def test_contractual_flag_gives_high_without_key_date():
    net = _copy.deepcopy(_NET)
    next(a for a in net["activities"] if a["id"] == "MS12")["cstr"]["contractual"] = True
    _, cs = _constraints(net, key_date=None)
    assert cs[0]["severity"] == "high" and cs[0]["contractual_basis"] == "flagged contractual in the input"


def test_no_breach_when_computed_not_later_than_constraint():
    net = _copy.deepcopy(_NET)
    next(a for a in net["activities"] if a["id"] == "MS12")["cstr"]["d"] = "2026-06-08"
    _, cs = _constraints(net)
    assert not cs[0]["breached"] and cs[0]["slip_calendar_days"] == 0 and cs[0]["slip_working_days"] == 0
    net["activities"][-1]["cstr"]["d"] = "2026-07-01"
    _, cs = _constraints(net)
    assert not cs[0]["breached"]
