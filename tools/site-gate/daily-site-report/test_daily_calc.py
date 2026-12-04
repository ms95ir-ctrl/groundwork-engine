from decimal import Decimal as D
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("daily-site-report", "calc.py", "sg_daily_calc")


def test_number_folding():
    assert calc.parse_number("12,4") == D("12.4")
    assert calc.parse_number("١٤٫٥") == D("14.5")
    assert calc.parse_number("٣٤") == D(34)
    assert calc.fold_time("١٣:٠٠") == "13:00"
    assert calc.parse_number("1.200") is None      # grouping or decimal? flagged, not guessed
    assert calc.parse_number("1,234.5") is None


def test_headcount_sheet():
    rows = calc.parse_headcount_csv((calc.FIXTURES / "headcount-2027-06-16.csv").read_text())
    t = calc.headcount_totals(rows)
    assert t == {"people": 30, "hours": D(240)}


def test_spec_demo_numbers():
    r = calc.run_demo()
    d = r["day"]
    assert d["report_id"] == "DSR-2027-06-16" and d["weekday"] == "Wednesday"
    assert [x["id"] for x in d["duplicates"]] == ["N-D16-02-DUP"]
    assert d["duplicates"][0]["minutes_later"] == 17
    bn, an = d["parties"]["Bauhof Nord GmbH"], d["parties"]["Al-Nahr Civil LLC"]
    assert (bn["people"], bn["hours"]) == (10, 80)
    assert (an["people"], an["hours"]) == (20, 160)
    assert [x["hours"] for x in bn["labour"]] == [64, 16]
    assert [x["hours"] for x in an["labour"]] == [48, 16, 96]
    assert (d["day_people"], d["day_hours"]) == (30, 240)
    assert (d["plant_operating_h"], d["plant_idle_h"]) == (20, 4)
    assert [w["qty"] for w in d["work"]] == [D("12.4"), D("10.4"), D("14.5")]
    assert d["deliveries"][0]["qty"] == D("4.2") and d["deliveries"][0]["delivery_note"] == "DN-4418"
    assert d["delay_h"] == 4
    assert [w["temp"] for w in d["weather"]] == [28, 34]
    assert d["omitted"] == []


def test_flags_and_report_text():
    r = calc.run_demo()
    codes = [f["code"] for f in r["flags"]]
    for c in ("headcount_match", "duplicate_note", "weather_two_readings", "not_a_notice", "idle_delay_match"):
        assert c in codes
    assert "headcount_mismatch" not in codes
    rep = r["report"]
    assert "DAY TOTAL         30 people        240 h" in rep
    assert "Check: headcount sheet = 30 people, 240 h. Match." in rep
    assert "20 h operating   4 h idle" in rep
    assert "DAY TOTAL  4 h" in rep
    assert "Status: DRAFT — awaiting site manager sign-off" in rep
    assert "from 12,4" in rep and "from ١٤٫٥" in rep
    assert "Languages of sources: German, English, Arabic" in rep
    assert "W1  Two weather readings were not combined" in rep
    assert "I1  Delay present; this report is not a formal notice" in rep
    assert "D1  N-D16-02-DUP dropped as a duplicate of N-D16-02" in rep
    assert "Injuries: 0, stated in all 3 kept notes." in rep
    assert "PHOTO-1601  soffit before pour" in rep
    assert "PHOTO-1602  pipe face" in rep
    assert "Signing accepts the figures as the day's site record." in rep
    assert "value_not_in_note" not in [f["code"] for f in r["flags"]]


def test_mismatch_is_flagged_not_forced():
    ex = calc.load_notes()
    ex["notes"][0]["labour"][0]["people"] = "9"
    rows = calc.parse_headcount_csv((calc.FIXTURES / "headcount-2027-06-16.csv").read_text())
    day = calc.compute_day(ex, rows)
    assert day["day_people"] == 31
    assert "headcount_mismatch" in [f["code"] for f in calc.check_day(day)]


def test_ambiguous_number_omitted():
    ex = calc.load_notes()
    ex["notes"][0]["work"][0]["qty_raw"] = "1.240"
    rows = calc.parse_headcount_csv((calc.FIXTURES / "headcount-2027-06-16.csv").read_text())
    day = calc.compute_day(ex, rows)
    assert day["work"][0]["qty"] is None and day["omitted"]


def test_value_not_in_note():
    ex = calc.load_notes()
    # invent a quantity that the note does not contain
    ex["notes"][1]["work"][0]["qty_raw"] = "99.9"
    rows = calc.parse_headcount_csv((calc.FIXTURES / "headcount-2027-06-16.csv").read_text())
    day = calc.compute_day(ex, rows)
    assert day["work"][1]["qty"] == __import__("decimal").Decimal("99.9")
    assert "value_not_in_note" in [f["code"] for f in calc.check_day(day)]


# --- yesterday's crews are not copied forward ---------------------------------------------
import copy
import json as _json

EX = calc.load_notes()
HC_TEXT = (calc.FIXTURES / "headcount-2027-06-16.csv").read_text()
HC = calc.parse_headcount_csv(HC_TEXT)


def test_demo_has_no_copy_forward_flags_and_figures_unchanged():
    assert calc.check_copy_forward(EX, HC) == []
    d = calc.run_demo()["day"]
    assert d["day_people"] == 30 and d["day_hours"] == D(240)


def test_crews_from_a_note_sent_on_another_day_are_flagged():
    ex = copy.deepcopy(EX)
    ex["notes"][0]["sent"] = "2027-06-15 16:40"
    f = calc.check_copy_forward(ex, HC)
    assert [(x["code"], x["severity"]) for x in f] == [("crew_not_from_today", "high")]
    assert "N-D16-01" in f[0]["title"] and "2027-06-15" in f[0]["title"]


def test_headcount_sheet_rows_for_another_day_are_flagged():
    rows = [dict(r) for r in HC]
    rows[0]["date"] = "2027-06-15"
    f = calc.check_copy_forward(EX, rows)
    assert [x["code"] for x in f] == ["headcount_sheet_other_day"] and "2027-06-15" in f[0]["detail"]


def test_crew_line_equal_to_yesterday_is_a_question_not_a_block():
    prev = {"work_date": "2027-06-15", "labour": [
        {"party": "Bauhof Nord GmbH", "trade": "Steel fixers", "people": 8, "hours_each": "8"},
        {"party": "Bauhof Nord GmbH", "trade": "Carpenters", "people": 3, "hours_each": "8"}]}   # 3, not 2: differs
    f = calc.check_copy_forward(EX, HC, prev)
    assert [x["code"] for x in f] == ["crew_same_as_yesterday"] and f[0]["severity"] == "medium"
    assert "Steel fixers" in f[0]["title"] and "2027-06-15" in f[0]["detail"]
    assert calc.check_copy_forward(EX, HC, {"work_date": "2027-06-15", "labour": []}) == []


def test_late_note_sent_the_day_after_the_work_date_is_medium():
    """A note sent just after midnight on the next calendar day is a late filing, not a copy-forward."""
    ex = copy.deepcopy(EX)
    ex["notes"][0]["sent"] = "2027-06-17 00:15"
    f = calc.check_copy_forward(ex, HC)
    assert [(x["code"], x["severity"]) for x in f] == [("crew_not_from_today", "medium")]
    assert "N-D16-01" in f[0]["title"] and "2027-06-17" in f[0]["title"]


def test_note_sent_two_days_after_the_work_date_stays_high():
    ex = copy.deepcopy(EX)
    ex["notes"][0]["sent"] = "2027-06-18 09:00"
    f = calc.check_copy_forward(ex, HC)
    assert [(x["code"], x["severity"]) for x in f] == [("crew_not_from_today", "high")]
