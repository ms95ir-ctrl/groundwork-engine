from decimal import Decimal as D
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("weekly-progress-report", "calc.py", "sg_weekly_calc")


def test_spec_demo_numbers():
    r = calc.run_demo()
    w = r["week"]
    assert w["report_id"] == "WPR-2027-W24"
    assert [p["actual"] for p in w["progress"]] == [D("60.4"), D("49.2"), D("80.0")]
    assert [p["variance"] for p in w["progress"]] == [D("0.4"), D("-0.8"), D("0.0")]
    assert [str(p["pct"]) for p in w["progress"]] == ["100.7", "98.4", "100.0"]
    t = w["totals"]
    assert t["labour_h"] == 1184
    assert t["people_by_day"] == [28, 29, 30, 30, 31]
    assert t["avg_headcount"] == D("29.6") and t["peak_headcount"] == 31
    assert t["peak_dates"] == ["2027-06-18"]
    assert t["avg_labour_h"] == D("236.8")
    assert (t["plant_operating_h"], t["plant_idle_h"], t["delay_h"]) == (110, 10, 10)
    assert len(w["photos"]) == 8  # spec heading says 7, its list and csv have 8 (ASSUMPTION in YAML)
    assert w["unsigned_days"] == [] and w["missing_days"] == []
    assert [d["hours"] for d in w["delays"]] == [1, 4, 3, 2]


def test_flags():
    codes = [f["code"] for f in calc.run_demo()["flags"]]
    assert "idle_delay_match" in codes and "not_a_notice" in codes
    assert "day_missing_or_unsigned" not in codes


def test_unsigned_day_excluded():
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    daily[3]["signed"] = "no"
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    w = calc.compute_week(plan, daily, photos)
    assert w["unsigned_days"] == ["2027-06-17"]
    assert w["totals"]["labour_h"] == 1184 - 240
    assert "day_missing_or_unsigned" in [f["code"] for f in calc.check_week(w)]
    assert "PHOTO-1701" in w["photo_issues"]


def test_report_text():
    rep = calc.run_demo()["report"]
    for s in ("100.7 %", "98.4 %", "100.0 %", "1,184 h", "29.6", "WPR-2027-W24"):
        assert s in rep


def test_unit_mismatch_excludes_the_line():
    """A daily quantity in m against a plan in m² is flagged and not added to the comparison."""
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    # Wednesday rebar was 12.4 m²; file it as m instead.
    daily[2]["rebar_unit"] = "m"
    w = calc.compute_week(plan, daily, photos)
    rebar = w["progress"][0]
    assert rebar["actual"] == D("60.4") - D("12.4") == D("48.0")
    assert rebar["by_day"][2] is None
    assert rebar["pct"] == D("80.0")          # 48.0 / 60.0
    assert len(w["unit_mismatches"]) == 1
    assert w["unit_mismatches"][0]["date"] == "2027-06-16"
    assert w["unit_mismatches"][0]["unit"] == "m"
    codes = [f["code"] for f in calc.check_week(w)]
    assert "unit_mismatch" in codes
    # jacking and concrete are untouched
    assert w["progress"][1]["actual"] == D("49.2")
    assert w["progress"][2]["actual"] == D("80.0")


def test_equivalent_unit_spellings_are_not_mismatches():
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    daily[0]["rebar_unit"] = "m²"
    daily[1]["rebar_unit"] = "m2"
    daily[2]["jacking_unit"] = "m"
    daily[3]["concrete_unit"] = "m³"
    w = calc.compute_week(plan, daily, photos)
    assert w["unit_mismatches"] == []
    assert [p["actual"] for p in w["progress"]] == [D("60.4"), D("49.2"), D("80.0")]


def test_actual_with_no_plan_line():
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    extra = [{"date": "2027-06-16", "activity": "Site clearance", "qty": "8.0", "unit": "m2"}]
    w = calc.compute_week(plan, daily, photos, extra_quantities=extra)
    assert len(w["unplanned"]) == 1
    assert "actual_no_plan_line" in [f["code"] for f in calc.check_week(w)]
    # plan comparisons unchanged
    assert [p["actual"] for p in w["progress"]] == [D("60.4"), D("49.2"), D("80.0")]


def test_demo_has_no_arithmetic_mismatch():
    codes = [f["code"] for f in calc.run_demo()["flags"]]
    assert "arithmetic_mismatch" not in codes


def test_stated_totals_that_match_recomputed_are_silent():
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    w = calc.compute_week(plan, daily, photos, stated_totals={
        "labour_h": 1184, "plant_operating_h": 110, "plant_idle_h": 10, "delay_h": 10, "people_days": 148,
        "actuals": {"Rebar soffit": "60.4", "Pipe jacking": "49.2", "Concrete": "80.0"},
    })
    assert "arithmetic_mismatch" not in [f["code"] for f in calc.check_week(w)]
    assert w["totals"]["labour_h"] == 1184


def test_stale_cached_totals_flag_arithmetic_mismatch_and_keep_recomputed():
    """A carried/cached pack total that disagrees with a re-total of the source rows is flagged."""
    plan = calc.rows((calc.FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = calc.rows((calc.FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = calc.rows((calc.FIXTURES / "photo-refs-2027-W24.csv").read_text())
    w = calc.compute_week(plan, daily, photos, stated_totals={
        "labour_h": 1200,  # stale: the source rows still total 1,184
        "actuals": {"Pipe jacking": "50.0"},  # stale: source rows total 49.2
    })
    flags = calc.check_week(w)
    mm = [f for f in flags if f["code"] == "arithmetic_mismatch"]
    assert len(mm) == 1 and mm[0]["severity"] == "high"
    assert "stale cache" in mm[0]["title"] or "stale cache" in mm[0]["detail"]
    assert "arithmetic mismatch" in mm[0]["title"].lower()
    assert "labour_h: cached 1200 vs recomputed 1184" in mm[0]["detail"]
    assert "Pipe jacking: cached 50.0 vs recomputed 49.2" in mm[0]["detail"]
    # recomputed figures are unchanged
    assert w["totals"]["labour_h"] == 1184
    jack = next(p for p in w["progress"] if p["activity"] == "Pipe jacking")
    assert jack["actual"] == D("49.2")
