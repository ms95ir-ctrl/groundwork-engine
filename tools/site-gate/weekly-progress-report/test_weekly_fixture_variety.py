"""New synthetic weekly-progress-report fixture cases (brief 4 Dec, spare queue F). Totals come from calc.py."""
from decimal import Decimal as D
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("weekly-progress-report", "calc.py", "sg_weekly_calc")


def _week(iso_week: str):
    plan = calc.rows((calc.FIXTURES / f"week-plan-{iso_week}.csv").read_text())
    daily = calc.rows((calc.FIXTURES / f"signed-dailies-{iso_week}.csv").read_text())
    photos = calc.rows((calc.FIXTURES / f"photo-refs-{iso_week}.csv").read_text())
    w = calc.compute_week(plan, daily, photos)
    return plan, daily, photos, w, calc.check_week(w)


def _sum_signed(daily, field):
    return sum(int(r[field]) for r in daily if r["signed"].lower() == "yes")


def test_short_week_public_holiday_outside_plan_window():
    """Mon–Thu plan window: Friday 2027-07-02 is an employer-declared public holiday, not in the period."""
    plan, daily, photos, w, flags = _week("2027-W26")
    assert w["period"] == ("2027-06-28", "2027-07-01")
    assert w["report_id"] == "WPR-2027-W26"
    assert w["missing_days"] == [] and w["unsigned_days"] == []
    signed = [r for r in daily if r["signed"].lower() == "yes"]
    assert [r["date"] for r in signed] == w["totals"]["days"] == [
        "2027-06-28", "2027-06-29", "2027-06-30", "2027-07-01"]
    assert "2027-07-02" not in w["totals"]["days"]
    assert w["totals"]["labour_h"] == _sum_signed(daily, "labour_h")
    assert w["totals"]["people_days"] == _sum_signed(daily, "people")
    assert w["totals"]["plant_operating_h"] == _sum_signed(daily, "plant_op_h")
    assert w["totals"]["delay_h"] == _sum_signed(daily, "delay_h") == 0
    assert w["photo_issues"] == []
    # plan comparison: each actual is the sum of the signed daily columns
    rebar = sum(D(r["rebar_m2"]) for r in signed)
    jack = sum(D(r["jacking_m"]) for r in signed)
    conc = sum(D(r["concrete_m3"]) for r in signed)
    got = {p["activity"]: p["actual"] for p in w["progress"]}
    assert got == {"Rebar soffit": rebar, "Pipe jacking": jack, "Concrete": conc}
    assert "day_missing_or_unsigned" not in [f["code"] for f in flags]


def test_week_with_a_missing_daily_report():
    """Wednesday 2027-07-07 is absent from the daily file (not merely unsigned)."""
    plan, daily, photos, w, flags = _week("2027-W27")
    assert w["period"] == ("2027-07-05", "2027-07-09")
    assert w["report_id"] == "WPR-2027-W27"
    assert w["unsigned_days"] == []
    assert w["missing_days"] == ["2027-07-07"]
    assert "2027-07-07" not in w["totals"]["days"]
    assert w["totals"]["labour_h"] == _sum_signed(daily, "labour_h")
    assert w["totals"]["people_days"] == _sum_signed(daily, "people")
    signed = [r for r in daily if r["signed"].lower() == "yes"]
    assert len(signed) == 4
    rebar = next(p for p in w["progress"] if p["activity"] == "Rebar soffit")
    assert rebar["actual"] == sum(D(r["rebar_m2"]) for r in signed)
    assert "day_missing_or_unsigned" in [f["code"] for f in flags]
    assert w["photo_issues"] == []


def test_behind_plan_and_photos_with_gaps():
    """Activities finish behind plan; Wednesday has no photo; one photo is not named on a signed daily."""
    plan, daily, photos, w, flags = _week("2027-W28")
    assert w["report_id"] == "WPR-2027-W28"
    signed = [r for r in daily if r["signed"].lower() == "yes"]
    by_plan = {p["activity"]: D(p["planned_qty"]) for p in plan}
    actuals = {
        "Rebar soffit": sum(D(r["rebar_m2"]) for r in signed),
        "Pipe jacking": sum(D(r["jacking_m"]) for r in signed),
        "Concrete": sum(D(r["concrete_m3"]) for r in signed),
    }
    for p in w["progress"]:
        assert p["actual"] == actuals[p["activity"]]
        assert p["plan"] == by_plan[p["activity"]]
        assert p["variance"] == p["actual"] - p["plan"]
    behind = [p for p in w["progress"] if p["variance"] < 0]
    assert {p["activity"] for p in behind} == {"Rebar soffit", "Pipe jacking"}
    on_plan = next(p for p in w["progress"] if p["activity"] == "Concrete")
    assert on_plan["variance"] == 0
    codes = [f["code"] for f in flags]
    assert codes.count("behind_plan") == 2
    signed_days = set(w["totals"]["days"])
    photo_days = {p["date"] for p in w["photos"] if p["photo_id"] not in w["photo_issues"]}
    assert signed_days - photo_days == {"2027-07-14"}  # Wednesday gap
    assert w["photo_issues"] == ["PHOTO-1499"]
    assert "photo_not_on_daily" in codes
    assert w["totals"]["labour_h"] == _sum_signed(daily, "labour_h")
