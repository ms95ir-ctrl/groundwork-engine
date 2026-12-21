"""Independent cross-check of site-gate.weekly-progress-report (owner: Site-reporting seat).

Procurement seat. calc.py, fixtures/ and the shared site-gate helpers are an unchanged copy:
  branch seat/site-reporting/engine, tip 0fceb76 (weekly and labour calc.py last changed in ee0550e, 2026-12-03 02:21:55 +0100)
Recomputes every quantity total, variance, percent, headcount, labour/plant/delay total, delay breakdown and photo count of
the spec's demo from the spec's own three input blocks (Decimal, half away from zero), and asserts the spec's printed output
and the copied calc agree. Fictional project (Kronenbach Culvert); synthetic data. Researched-summary label retained.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from _load import load  # noqa: E402  (unchanged copy of the owner's loader)

calc = load("weekly-progress-report", "calc.py", "procurement_xc_wpr_calc")
SPEC = Path(__file__).resolve().parents[3] / "specs" / "site-gate" / "weekly-progress-report.md"
TEXT = SPEC.read_text()
D = Decimal


def block(header):
    i = TEXT.index(header)
    body = re.search(r"```text\nfile: [\w.-]+\n(.*?)```", TEXT[i:], re.S).group(1)
    return list(csv.DictReader(io.StringIO(body)))


PLAN, DAILY, PHOTOS = block("### Input A"), block("### Input B"), block("### Input C")
OUT = TEXT[TEXT.index("### Exact output"):]
OUT = OUT[OUT.index("```text"):OUT.index("```", OUT.index("```text") + 7)]


def r1(x):
    return D(x).quantize(D("0.1"), rounding=ROUND_HALF_UP)


COL = {"Rebar soffit": "rebar_m2", "Pipe jacking": "jacking_m", "Concrete": "concrete_m3"}
ACT = {a["activity"]: (D(a["planned_qty"]), sum(D(r[COL[a["activity"]]]) for r in DAILY)) for a in PLAN}
DAYS = [r["date"] for r in DAILY]
PEOPLE = [int(r["people"]) for r in DAILY]
LAB = [int(r["labour_h"]) for r in DAILY]
OPH = sum(int(r["plant_op_h"]) for r in DAILY)
IDLE = sum(int(r["plant_idle_h"]) for r in DAILY)
DELAY = sum(int(r["delay_h"]) for r in DAILY)


def theirs():
    return calc.run_demo()["week"]


def test_spec_inputs_equal_the_copied_fixtures():
    f = HERE / "fixtures"
    for name, rows in (("week-plan-2027-W24.csv", PLAN), ("signed-dailies-2027-W24.csv", DAILY), ("photo-refs-2027-W24.csv", PHOTOS)):
        assert list(csv.DictReader(open(f / name))) == rows, name
    assert (len(PLAN), len(DAILY), len(PHOTOS)) == (3, 5, 8)
    assert all(date.fromisoformat(d).weekday() < 5 for d in DAYS) and date.fromisoformat(DAYS[0]).weekday() == 0   # Monday 14 June 2027
    assert date.fromisoformat(DAYS[2]) == date(2027, 6, 16) and date(2027, 6, 16).strftime("%A") == "Wednesday"


def test_spec_output_follows_from_its_own_rules():
    # quantity table
    exp = {"Rebar soffit": ("60.4", "+0.4", "100.7"), "Pipe jacking": ("49.2", "\u22120.8", "98.4"), "Concrete": ("80.0", "0.0", "100.0")}
    for a, (plan, actual) in ACT.items():
        e = exp[a]
        assert (str(actual), r1(actual / plan * 100)) == (e[0], D(e[2])), a
        var = actual - plan
        assert ("+" if var > 0 else "\u2212" if var < 0 else "") + str(abs(var)) == e[1], a
    assert "Rebar soffit, S4    60.0 m\u00b2  60.4 m\u00b2   +0.4 m\u00b2    100.7 %" in OUT
    assert "Pipe jacking, D4    50.0 m   49.2 m    \u22120.8 m      98.4 %" in OUT
    assert "Concrete, Col. A1   80.0 m\u00b3  80.0 m\u00b3    0.0 m\u00b3    100.0 %" in OUT
    assert "60.4/60.0 = 100.7 %; 49.2/50.0 = 98.4 %; 80.0/80.0 = 100.0 %" in OUT
    # actuals by day and the three 'Checks:' sums
    for label, day, vals in zip(("Mon 14", "Tue 15", "Wed 16", "Thu 17", "Fri 18"), DAILY, range(5)):
        nums = [day["rebar_m2"], day["jacking_m"], day["concrete_m3"]]
        line = re.search(rf"   {label}\s+(.*)", OUT).group(1).split()
        assert line == nums, label
    for col, total in (("rebar_m2", "60.4"), ("jacking_m", "49.2"), ("concrete_m3", "80.0")):
        s = "+".join(r[col] for r in DAILY)
        assert f"{s} = {total}" in OUT and str(sum(D(r[col]) for r in DAILY)) == total, col
    # labour and plant
    assert sum(LAB) == 1184 and "224+232+240+240+248 = 1,184 h" in OUT
    assert sum(PEOPLE) == 148 and r1(D(148) / 5) == D("29.6") and "148/5 = 29.6" in OUT
    assert max(PEOPLE) == 31 and DAYS[PEOPLE.index(31)] == "2027-06-18" and date(2027, 6, 18).strftime("%A") == "Friday"
    assert r1(D(1184) / 5) == D("236.8") and "1,184/5 = 236.8 h/day" in OUT
    assert (OPH, IDLE, DELAY) == (110, 10, 10) and "23+24+20+21+22 = 110 h" in OUT and "1+0+4+3+2 = 10 h" in OUT and "(10 = 10)" in OUT
    assert [int(r["plant_idle_h"]) for r in DAILY] == [int(r["delay_h"]) for r in DAILY]
    # delays by day: the hours named in each note add up to that day's delay_h
    for r in DAILY:
        named = sum(int(h) for h in re.findall(r"idle (\d+) h", r["delay_notes"]))
        assert named == int(r["delay_h"]), r["date"]
    assert "Recorded delays, 10 h in all" in OUT
    late = sum(int(h) for r in DAILY for h in re.findall(r"pump idle (\d+) h late mixer", r["delay_notes"]))
    wind = sum(int(h) for r in DAILY for h in re.findall(r"idle (\d+) h in wind", r["delay_notes"]))
    assert (late, wind) == (4, 3)
    flat = " ".join(OUT.split())
    assert "Late mixers appear on two days (4 h combined). Wind idle is one day (3 h)." in flat
    assert sum(1 for r in DAILY if "late mixer" in r["delay_notes"]) == 2
    # narrative figures
    jack = {r["date"]: D(r["jacking_m"]) for r in DAILY}
    assert min(jack, key=jack.get) == "2027-06-17" and jack["2027-06-17"] == D("8.2")
    assert "0.8 m short of the 50 m plan" in OUT.replace("\n   ", " ") and "0.4 m\u00b2 over" in OUT.replace("\n   ", " ")
    # wednesday cross-reference to the daily-report demo
    wed = DAILY[2]
    assert (wed["rebar_m2"], wed["jacking_m"], wed["concrete_m3"], wed["people"], wed["labour_h"], wed["plant_op_h"], wed["plant_idle_h"], wed["delay_h"]) == (
        "12.4", "10.4", "14.5", "30", "240", "20", "4", "4")


def test_photo_count_in_spec_heading_is_a_number_mismatch_with_its_own_list():
    listed = len(re.findall(r"^   2027-06-\d\d  PHOTO-\d+", OUT, re.M))
    heading = int(re.search(r"Photo references this week \((\d+) items", OUT).group(1))
    assert (heading, listed, len(PHOTOS)) == (7, 8, 8)           # spec says 7; its own list and Input C have 8


def test_their_calc_produces_the_independent_figures():
    w = theirs()
    assert w["report_id"] == "WPR-2027-W24" and w["period"] == ("2027-06-14", "2027-06-18")
    for p in w["progress"]:
        plan, actual = ACT[p["activity"]]
        assert (p["plan"], p["actual"], p["variance"], p["pct"]) == (plan, actual, actual - plan, r1(actual / plan * 100)), p["activity"]
        assert [str(x) for x in p["by_day"]] == [r[COL[p["activity"]]] for r in DAILY]
    t = w["totals"]
    assert (t["labour_h"], t["people_by_day"], t["people_days"], t["avg_headcount"], t["peak_headcount"], t["peak_dates"], t["avg_labour_h"],
            t["plant_operating_h"], t["plant_idle_h"], t["delay_h"]) == (1184, PEOPLE, 148, D("29.6"), 31, ["2027-06-18"], D("236.8"), 110, 10, 10)
    assert [(d["date"], d["hours"]) for d in w["delays"]] == [("2027-06-14", 1), ("2027-06-16", 4), ("2027-06-17", 3), ("2027-06-18", 2)]
    assert w["unsigned_days"] == [] and w["missing_days"] == [] and w["photo_issues"] == [] and w["unit_mismatches"] == [] and w["unplanned"] == []
    assert len(w["photos"]) == len(PHOTOS) == 8
    assert [p["photo_id"] for p in w["photos"]] == [p["photo_id"] for p in PHOTOS]
    codes = [f["code"] for f in calc.run_demo()["flags"]]
    assert codes == ["behind_plan", "idle_delay_match", "not_a_notice"]
    rep = calc.run_demo()["report"]
    for s in ("60.4", "49.2", "80.0", "100.7 %", "98.4 %", "100.0 %", "1,184 h", "148/5 = 29.6", "1,184/5 = 236.8 h/day", "110 h", "10 h", "Recorded delays, 10 h in all"):
        assert s in rep, s


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = [
    ("spec vs its own list", "specs/site-gate/weekly-progress-report.md:167 heading 'Photo references this week (7 items'",
     "expected 8 (eight rows in Input C and eight lines listed under the heading)", "spec prints 7; calc prints 8"),
]
# Wording drifts listed in the original inventory were fixed by site-reporting
# (Exact-output alignment). Remaining items:
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "…md:80-95 Input C vs calc", "calc has a 'photo not named on a signed daily' check (photo_issues) the spec does not describe; none triggers", "no effect on the demo"),
]


def test_inventory_is_real():
    rep = calc.run_demo()["report"]
    # render now matches the Exact output aside from the photo heading (8 vs the spec's typo 7)
    assert "Rebar soffit, S4" in rep and "\N{MINUS SIGN}0.8 m" in rep
    assert "Checks:" in rep and "Photo references this week (8 items" in rep
    assert "(Friday 18 June)" in rep and "Mon 14:" in rep
    assert len(NUMBER_MISMATCHES) == 1
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
