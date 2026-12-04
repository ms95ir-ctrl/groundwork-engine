"""Independent cross-check of site-gate.labour-and-plant-records (owner: Site-reporting seat).

Procurement seat. calc.py and fixtures/ are an unchanged copy:
  branch seat/site-reporting/engine, tip 0fceb76 (calc.py last changed in ee0550e, 2026-12-03 02:21:55 +0100)
  (calc.run_demo also reads weekly-progress-report/fixtures/signed-dailies-2027-W24.csv for the delay total; that unchanged
   copy is committed with the weekly cross-check.)
Recomputes trade/activity/party/day hours, people-days, headcounts, plant operating/idle totals, idle reasons, the
idle-versus-delay check and the hours-per-unit rates from the spec's own three input blocks, and asserts the spec's printed
register and the copied calc agree. Fictional project (Kronenbach Culvert); synthetic data.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from collections import OrderedDict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from _load import load  # noqa: E402

calc = load("labour-and-plant-records", "calc.py", "procurement_xc_lpr_calc")
SPEC = Path(__file__).resolve().parents[3] / "specs" / "site-gate" / "labour-and-plant-records.md"
TEXT = SPEC.read_text()
D = Decimal


def block(header):
    i = TEXT.index(header)
    body = re.search(r"```text\nfile: [\w.-]+\n(.*?)```", TEXT[i:], re.S).group(1)
    return list(csv.DictReader(io.StringIO(body)))


LAB, PLANT, QTY = block("### Input A"), block("### Input B"), block("### Input C")
OUT = TEXT[TEXT.index("### Exact output"):]
OUT = OUT[OUT.index("```text"):OUT.index("```", OUT.index("```text") + 7)]
FLAT = " ".join(OUT.split())
DAYS = sorted({r["date"] for r in LAB})
SHORT = lambda p: p.replace(" GmbH", "").replace(" LLC", "")


def comma(n):
    return f"{int(n):,}"


# ---- independent aggregation ----
TR = OrderedDict()
for r in LAB:
    k = (r["trade"], SHORT(r["party"]))
    t = TR.setdefault(k, {"pd": 0, "h": 0, "act": r["activity"]})
    t["pd"] += int(r["people"])
    t["h"] += int(r["people"]) * int(r["hours_each"])
ACT = OrderedDict()
for r in LAB:
    ACT[r["activity"]] = ACT.get(r["activity"], 0) + int(r["people"]) * int(r["hours_each"])
PARTY_DAY = {}
PEOPLE = {d: 0 for d in DAYS}
for r in LAB:
    PARTY_DAY.setdefault(SHORT(r["party"]), {d: 0 for d in DAYS})[r["date"]] += int(r["people"]) * int(r["hours_each"])
    PEOPLE[r["date"]] += int(r["people"])
PL = OrderedDict()
for r in PLANT:
    k = (r["plant"], SHORT(r["party"]), r["activity"])
    p = PL.setdefault(k, {"op": 0, "idle": 0, "why": []})
    p["op"] += int(r["operating_h"])
    p["idle"] += int(r["idle_h"])
    if int(r["idle_h"]):
        p["why"].append((r["date"], int(r["idle_h"]), r["idle_reason"]))
WEEK_H = sum(t["h"] for t in TR.values())
OP, IDLE = sum(p["op"] for p in PL.values()), sum(p["idle"] for p in PL.values())
RATE = {q["activity"]: (ACT[q["activity"]], D(q["actual_qty"]), (D(ACT[q["activity"]]) / D(q["actual_qty"])).quantize(D("0.01"), rounding=ROUND_HALF_UP)) for q in QTY}


def theirs():
    return calc.run_demo()


def test_spec_inputs_equal_the_copied_fixtures():
    f = HERE / "fixtures"
    for name, rows in (("labour-rows-2027-W24.csv", LAB), ("plant-rows-2027-W24.csv", PLANT), ("week-quantities-2027-W24.csv", QTY)):
        assert list(csv.DictReader(open(f / name))) == rows, name
    assert (len(LAB), len(PLANT), len(QTY)) == (25, 15, 3)
    assert all(r["hours_each"] == "8" for r in LAB)                         # the spec says every source row stated 8 h each


def test_spec_output_follows_from_its_own_rules():
    assert [(k, v["pd"], v["h"]) for k, v in TR.items()] == [
        (("Steel fixers", "Bauhof Nord"), 40, 320), (("Carpenters", "Bauhof Nord"), 10, 80), (("Miners", "Al-Nahr Civil"), 30, 240),
        (("Fitters", "Al-Nahr Civil"), 10, 80), (("Carpenters", "Al-Nahr Civil"), 58, 464)]
    for (trade, party), v in TR.items():
        line = re.search(rf"{trade} \({party}\)\s+(\d+)\s+(\d[\d,]*)", OUT)
        assert (int(line.group(1)), int(line.group(2).replace(",", ""))) == (v["pd"], v["h"]), (trade, party)
    assert sum(v["pd"] for v in TR.values()) == 148 and WEEK_H == 1184 and re.search(r"WEEK LABOUR\s+148\s+1,184", OUT)
    assert "(10+11+12+12+13) people-days \u00d7 8 h = 58\u00d78 = 464" in OUT and 10 + 11 + 12 + 12 + 13 == 58
    # by activity
    assert list(ACT.values()) == [400, 320, 464] and sum(ACT.values()) == 1184 and "400+320+464 = 1,184" in OUT
    assert TR[("Steel fixers", "Bauhof Nord")]["h"] + TR[("Carpenters", "Bauhof Nord")]["h"] == 400 and 240 + 80 == 320
    # party by day
    for party, days in PARTY_DAY.items():
        line = re.search(rf"   {party.split()[0]}\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", OUT)
        assert [int(x) for x in line.groups()] == [days[d] for d in DAYS] + [sum(days.values())], party
    day_tot = [sum(PARTY_DAY[p][d] for p in PARTY_DAY) for d in DAYS]
    assert day_tot == [224, 232, 240, 240, 248] and re.search(r"DAY TOTAL\s+224\s+232\s+240\s+240\s+248\s+1,184", OUT)
    assert [PEOPLE[d] for d in DAYS] == [28, 29, 30, 30, 31] and sum(PEOPLE.values()) == 148
    assert all(day_tot[i] == 8 * PEOPLE[d] for i, d in enumerate(DAYS)) and "(28\u00d78=224, 29\u00d78=232, 30\u00d78=240, 30\u00d78=240, 31\u00d78=248)" in FLAT
    assert D(148) / 5 == D("29.6") and max(PEOPLE.values()) == 31 and "peak 31 (Friday)" in OUT and "Average headcount 148/5 = 29.6" in OUT
    # plant
    got = {k: (v["op"], v["idle"], v["op"] + v["idle"]) for k, v in PL.items()}
    assert got == {("Mobile crane", "Bauhof Nord", "Rebar soffit Shaft 4"): (39, 1, 40), ("MTBM", "Al-Nahr Civil", "Pipe jacking Drive 4"): (35, 5, 40),
                   ("Concrete pump", "Al-Nahr Civil", "Concrete Column A1"): (36, 4, 40)}
    for want in ("Bauhof, rebar Shaft 4            39      1      40", "Al-Nahr, jacking Drive 4         35      5      40", "Al-Nahr, concrete Col. A1        36      4      40"):
        assert want in OUT
    assert (OP, IDLE, OP + IDLE) == (110, 10, 120) and re.search(r"WEEK PLANT\s+110\s+10\s+120", OUT)
    for s in ("7+8+8+8+8 = 39", "8+8+6+5+8 = 35", "8+8+6+8+6 = 36", "39+35+36 = 110 operating; 1+5+4 = 10 idle; 110+10 = 120", "2+3 = 5 idle", "2+2 = 4 idle"):
        assert s in FLAT, s
    assert [(len(p["why"]), sum(h for _, h, _ in p["why"])) for p in PL.values()] == [(1, 1), (2, 5), (2, 4)]
    # delays on dailies: read from the weekly demo input
    daily = list(csv.DictReader(open(HERE.parent / "weekly-progress-report" / "fixtures" / "signed-dailies-2027-W24.csv")))
    assert sum(int(r["delay_h"]) for r in daily) == 10 == IDLE and "1+0+4+3+2 = 10" in OUT
    # day-level cross-tie to the weekly sheet: labour hours and people per day
    assert [int(r["labour_h"]) for r in daily] == day_tot and [int(r["people"]) for r in daily] == [PEOPLE[d] for d in DAYS]
    assert [int(r["plant_op_h"]) for r in daily] == [sum(int(x["operating_h"]) for x in PLANT if x["date"] == d) for d in DAYS]
    assert [int(r["plant_idle_h"]) for r in daily] == [sum(int(x["idle_h"]) for x in PLANT if x["date"] == d) for d in DAYS]
    # rates
    assert {k: (v[0], str(v[1]), str(v[2])) for k, v in RATE.items()} == {"Rebar soffit Shaft 4": (400, "60.4", "6.62"), "Pipe jacking Drive 4": (320, "49.2", "6.50"),
                                                                           "Concrete Column A1": (464, "80.0", "5.80")}
    for s in ("400 labour h / 60.4 m\u00b2  = 6.62 h/m\u00b2", "320 labour h / 49.2 m   = 6.50 h/m", "464 labour h / 80.0 m\u00b3  = 5.80 h/m\u00b3"):
        assert s in OUT, s
    assert "labour 320+80+240+80+464 = 1,184; party 400+784 = 1,184" in TEXT and 320 + 80 + 240 + 80 + 464 == 1184 and 400 + 784 == 1184


def test_their_calc_produces_the_independent_figures():
    reg = theirs()["register"]
    assert [(t["trade"], SHORT(t["party"]), t["people_days"], int(t["hours"])) for t in reg["by_trade"]] == [(k[0], k[1], v["pd"], v["h"]) for k, v in TR.items()]
    assert {a: int(h) for a, h in reg["by_activity"].items()} == dict(ACT)
    assert {SHORT(p): {d: int(h) for d, h in v.items()} for p, v in reg["by_party_day"].items()} == PARTY_DAY
    assert (reg["people_by_day"], reg["people_days"], reg["avg_headcount"], reg["peak_headcount"], reg["peak_day"], int(reg["week_hours"])) == (
        PEOPLE, 148, D("29.6"), 31, "2027-06-18", 1184)
    assert {d: int(h) for d, h in reg["day_hours"].items()} == dict(zip(DAYS, [224, 232, 240, 240, 248]))
    assert {p: int(h) for p, h in reg["party_hours"].items()} == {"Bauhof Nord GmbH": 400, "Al-Nahr Civil LLC": 784}
    assert [(p["plant"], SHORT(p["party"]), p["activity"], int(p["operating"]), int(p["idle"])) for p in reg["by_plant"]] == [(k[0], k[1], k[2], v["op"], v["idle"]) for k, v in PL.items()]
    assert [[(r["date"], int(r["hours"]), r["reason"]) for r in p["reasons"]] for p in reg["by_plant"]] == [v["why"] for v in PL.values()]
    assert {a: (int(v["operating"]), int(v["idle"])) for a, v in reg["by_plant_activity"].items()} == {"Rebar soffit Shaft 4": (39, 1), "Pipe jacking Drive 4": (35, 5), "Concrete Column A1": (36, 4)}
    assert (int(reg["plant_operating"]), int(reg["plant_idle"]), reg["delay_hours"]) == (110, 10, 10)
    assert [(r["activity"], int(r["hours"]), r["qty"], r["rate"]) for r in reg["rates"]] == [(a, v[0], v[1], v[2]) for a, v in RATE.items()]
    assert reg["register_id"] == "LPR-2027-W24" and reg["period"] == ("2027-06-14", "2027-06-18")
    assert reg["missing_hours_rows"] == [] and reg["unknown_trades"] == [] and reg["unknown_plants"] == []
    rep = theirs()["report"]
    for s in ("1,184", "148", "29.6", "6.62 h/m\u00b2", "6.50 h/m", "5.80 h/m\u00b3", "39+35+36 = 110 operating; 1+5+4 = 10 idle; 110+10 = 120"):
        assert s in rep, s


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
# Wording drifts in the original inventory (C2 missing, no Share/Sources, ISO dates,
# no Checks lines) were fixed by site-reporting (Exact-output alignment + C2). Remaining:
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "calc.py run_demo vs …md:200-204", "the delay total (10) is read from the WEEKLY tool's fixture file by relative path; the spec says only 'delay hours on the signed dailies'", "if the weekly fixture is absent calc prints no section 6 (delay_hours None)"),
]


def test_inventory_is_real():
    out = theirs()
    rep, flags = out["report"], [f["code"] for f in out["flags"]]
    assert NUMBER_MISMATCHES == []
    assert "idle_delay_match" in flags and "agrees_with_weekly" in flags
    assert "C2  Register labour 1,184 h and plant 110 + 10 h agree with" in rep
    assert "Share of 1,184" in rep and "Sources:" in rep
    assert "Mon14" in rep and "Mon 14: 1 h waiting on rebar" in rep
    # register id is derived from the period start (still LPR-2027-W24 for the demo week)
    assert calc.compute_register(calc.rows((HERE / "fixtures" / "labour-rows-2027-W24.csv").read_text()), [], [])["register_id"] == "LPR-2027-W24"
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
