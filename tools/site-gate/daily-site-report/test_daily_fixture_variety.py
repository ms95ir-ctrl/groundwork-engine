"""New synthetic daily-site-report fixture cases (brief 4 Dec, spare queue F). Totals come from calc.py."""
from decimal import Decimal as D
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("daily-site-report", "calc.py", "sg_daily_calc")


def _day(work_date: str):
    ex = json.loads((calc.FIXTURES / f"extracted-{work_date}.json").read_text(encoding="utf8"))
    hc = calc.parse_headcount_csv((calc.FIXTURES / f"headcount-{work_date}.csv").read_text(encoding="utf8"))
    day = calc.compute_day(ex, hc)
    return ex, hc, day, calc.check_day(day)


def _hours_from_notes(ex) -> tuple[int, D]:
    people, hours = 0, D(0)
    for n in ex["notes"]:
        for row in n["labour"]:
            p, h = calc.parse_number(row["people"]), calc.parse_number(row["hours_each"])
            if p is None or h is None:
                continue
            people += int(p)
            hours += p * h
    return people, hours


def test_rain_day_totals_come_from_calc():
    """Weather stoppage / rain day with German-language notes."""
    ex, hc, day, flags = _day("2027-06-21")
    assert ex["work_date"] == "2027-06-21" and day["weekday"] == calc.weekday("2027-06-21")
    assert day["report_id"] == "DSR-2027-06-21"
    people, hours = _hours_from_notes(ex)
    sheet = calc.headcount_totals(hc)
    assert (day["day_people"], day["day_hours"]) == (people, hours) == (sheet["people"], sheet["hours"])
    idle = sum((r["idle_h"] or 0 for r in day["plant"]), D(0))
    delay = sum((d["hours"] or 0 for d in day["delays"]), D(0))
    assert day["plant_idle_h"] == idle == delay == day["delay_h"]
    assert day["weather"] and day["weather"][0]["sky"] == "rain"
    assert day["weather"][0]["temp"] == calc.parse_number("16,5")
    codes = [f["code"] for f in flags]
    assert "headcount_match" in codes and "not_a_notice" in codes and "idle_delay_match" in codes
    assert "value_not_in_note" not in codes
    calc.render_report(day)  # must not raise


def test_holiday_day_is_zero_headcount():
    """Employer-declared rest day: no crews, empty headcount sheet."""
    ex, hc, day, flags = _day("2027-06-24")
    assert day["report_id"] == "DSR-2027-06-24" and day["weekday"] == "Thursday"
    sheet = calc.headcount_totals(hc)
    assert sheet == {"people": 0, "hours": 0}
    assert (day["day_people"], day["day_hours"]) == (0, 0)
    assert day["plant"] == [] and day["work"] == [] and day["delays"] == []
    assert day["delay_h"] == day["plant_operating_h"] == day["plant_idle_h"] == 0
    assert "headcount_match" in [f["code"] for f in flags]
    assert "value_not_in_note" not in [f["code"] for f in flags]
    calc.render_report(day)


def test_subcontractor_only_arabic_notes_and_missing_weather():
    """Al-Nahr only; Arabic-Indic digits in the notes; no weather field on any note."""
    ex, hc, day, flags = _day("2027-06-22")
    assert list(day["parties"]) == ["Al-Nahr Civil LLC"]
    people, hours = _hours_from_notes(ex)
    sheet = calc.headcount_totals(hc)
    assert (day["day_people"], day["day_hours"]) == (people, hours) == (sheet["people"], sheet["hours"])
    jack = next(w for w in day["work"] if "Pipe jacking" in w["activity"])
    assert jack["qty"] == calc.parse_number("٢٠٫٠") == D("20.0")
    assert jack["as_written"] == "٢٠٫٠"
    assert day["weather"] == []
    assert "weather_two_readings" not in [f["code"] for f in flags]
    assert "weather_unlabelled" not in [f["code"] for f in flags]
    assert "headcount_match" in [f["code"] for f in flags]
    assert "value_not_in_note" not in [f["code"] for f in flags]
    calc.render_report(day)


def test_two_foremen_conflicting_headcounts_are_flagged():
    """Two Bauhof notes give 6 vs 7 steel fixers; the check flags it and does not pick one."""
    ex, hc, day, flags = _day("2027-06-23")
    assert day["report_id"] == "DSR-2027-06-23"
    steel = [r for p in day["parties"].values() for r in p["labour"] if r["trade"] == "Steel fixers"]
    by_src = {r["source"]: r for r in steel}
    assert set(by_src) == {"N-D23-01", "N-D23-02"}
    p1, h1 = calc.parse_number("6"), calc.parse_number("8")
    p2, h2 = calc.parse_number("7"), calc.parse_number("8")
    assert (by_src["N-D23-01"]["people"], by_src["N-D23-01"]["hours_each"]) == (int(p1), h1)
    assert (by_src["N-D23-02"]["people"], by_src["N-D23-02"]["hours_each"]) == (int(p2), h2)
    # totals are the sum of the stated rows, not a chosen 6 or 7
    people, hours = _hours_from_notes(ex)
    assert (day["day_people"], day["day_hours"]) == (people, hours) == (int(p1 + p2), p1 * h1 + p2 * h2)
    sheet = calc.headcount_totals(hc)
    assert (sheet["people"], sheet["hours"]) == (int(p2), p2 * h2)
    codes = [f["code"] for f in flags]
    assert "conflicting_headcount" in codes
    assert "headcount_mismatch" in codes
    assert "value_not_in_note" not in codes
    calc.render_report(day)
