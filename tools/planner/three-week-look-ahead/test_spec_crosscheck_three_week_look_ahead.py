"""Independent cross-check of planner.three-week-look-ahead (owner: Info-search seat).

Procurement seat. calc.py and fixtures/demo.json are an unchanged copy:
  branch seat/info-search/engine, tip ebab4b2 (calc.py last changed in 0d42553, 02:21:02 +0100; first built in 2c24088)
The look-ahead calc takes CPM dates as INPUT (it does not run a CPM). This file therefore (1) re-derives those input dates
from the monthly-update spec's rev-04 figures and slot arithmetic, (2) recomputes window, weeks, selection, crew-days per week,
crew totals, need-by dates, capacity flags and the draft-note figures from the look-ahead spec's rules, and (3) asserts the
spec output and the copied calc agree with that. Fictional project (Northgate); synthetic dates.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
SPECS = Path(__file__).resolve().parents[3] / "specs" / "planner"
TEXT = (SPECS / "three-week-look-ahead.md").read_text()
MONTHLY = (SPECS / "monthly-update-review.md").read_text()
_s = importlib.util.spec_from_file_location("procurement_xc_twla_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_twla_calc"] = calc
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

DD = date(2026, 5, 1)
END = DD + timedelta(days=21)
WEEKS = {"W1": (date(2026, 5, 1), date(2026, 5, 7)), "W2": (date(2026, 5, 8), date(2026, 5, 14)), "W3": (date(2026, 5, 15), date(2026, 5, 22))}


def wdays(a: date, b: date):
    return [a + timedelta(days=i) for i in range((b - a).days + 1) if (a + timedelta(days=i)).weekday() < 5]


def start_from_finish(ef: date, dur: int) -> date:
    days = []
    d = ef
    while len(days) < dur:
        if d.weekday() < 5:
            days.append(d)
        d -= timedelta(days=1)
    return days[-1]


def monthly_rev04():
    """Rev-04 EF/TF/status per activity from the monthly-update spec's activity table."""
    out = {}
    for m in re.finditer(r"^\| (A\d{3}|MS12) \| (.+?) \| (cp|ip|ns) \| (\S+) \| (\S+) \| (-?\d+) \| (-?\d+) \| (-?\d+) \| (-?\d+) \| (Y?) \| (Y?) \|$", MONTHLY, re.M):
        out[m.group(1)] = {"status": m.group(3), "ef": date.fromisoformat(m.group(5)), "tf": int(m.group(9))}
    return out


def monthly_csv():
    rows = {}
    i = MONTHLY.index("### Input (13 activities")
    blk = re.search(r"```\n(id,name.*?)```", MONTHLY[i:], re.S).group(1)
    import csv, io
    for r in csv.DictReader(io.StringIO(blk)):
        rows[r["id"]] = r
    return rows


def independent_inputs():
    m4, c = monthly_rev04(), monthly_csv()
    rem = {"A005": 7}
    acts = {}
    for k in ("A005", "A007", "A008", "A009", "A010", "A011"):
        dur = rem.get(k, int(c[k]["dur_wd"]))
        ef = m4[k]["ef"]
        es = date(2026, 4, 23) if k == "A005" else start_from_finish(ef, dur)       # A005: actual start from the rev04 progress CSV
        acts[k] = {"es": es, "ef": ef, "tf": m4[k]["tf"], "rem": dur, "crew": c[k]["crew"], "material": c[k]["material"]}
    return acts


INP = independent_inputs()


def select():
    return [k for k, a in INP.items() if a["es"] <= END and a["ef"] >= DD]


def crewdays():
    cd = {}
    for k in select():
        a = INP[k]
        lo, hi = max(a["es"], DD), min(a["ef"], END)
        for w, (s, e) in WEEKS.items():
            n = len(wdays(max(s, lo), min(e, hi))) if max(s, lo) <= min(e, hi) else 0
            if n:
                cd[(k, w)] = n
    return cd


CD = crewdays()
ORDER = sorted(select(), key=lambda k: (INP[k]["es"], k))


def spec_rows():
    rows = {}
    for m in re.finditer(r"^\| (A\d{3}) \| (.+?) \| (ip|ns) \| (\d+) \| (\S+) \| (\S+) \| (-?\d+) \| (Y?) \| (\w+) \| (.+?) \| ((?:W\d(?:, )?)+) \|$", TEXT, re.M):
        rows[m.group(1)] = dict(rem=int(m.group(4)), es=m.group(5), ef=m.group(6), tf=int(m.group(7)), crit=m.group(8) == "Y",
                                crew=m.group(9), mat=m.group(10), weeks=m.group(11).split(", "))
    return rows


def theirs():
    return calc.build_lookahead(DEMO["activities"], DEMO["data_date"], DEMO["lookahead_weeks"], DEMO["capacity_crew_days_per_week"], DEMO["key_date"])


def test_window_and_weeks_follow_from_the_spec_rule():
    assert END == date(2026, 5, 22) and "**2026-05-01 to 2026-05-22**" in TEXT
    assert "W1 2026-05-01–2026-05-07, W2 2026-05-08–2026-05-14, W3 2026-05-15–2026-05-22" in TEXT
    t = theirs()
    assert (t["window"]["start"], t["window"]["end"]) == ("2026-05-01", "2026-05-22")
    assert [(w["week"], w["start"], w["end"]) for w in t["window"]["week_spans"]] == [(k, s.isoformat(), e.isoformat()) for k, (s, e) in WEEKS.items()]


def test_fixture_dates_equal_dates_derived_from_the_monthly_update_spec():
    assert set(INP) == {"A005", "A007", "A008", "A009", "A010", "A011"}
    by = {a["id"]: a for a in DEMO["activities"]}
    for k, a in INP.items():
        assert by[k]["early_start"] == a["es"].isoformat(), k
        if k != "A011":
            assert by[k]["material"] == a["material"], k
            assert (by[k]["early_finish"], by[k]["remaining_wd"], by[k]["total_float_wd"], by[k]["crew"]) == (a["ef"].isoformat(), a["rem"], a["tf"], a["crew"]), k
    assert by["A011"]["early_start"] == "2026-06-02" == INP["A011"]["es"].isoformat()


def test_spec_look_ahead_follows_its_own_rules():
    assert sorted(select()) == ["A005", "A007", "A008", "A009", "A010"]
    assert "A011" not in select()                                                  # ES 2026-06-02 is after the window end
    rows = spec_rows()
    assert list(rows) == ORDER == ["A005", "A008", "A007", "A009", "A010"]         # early-start order
    for k, r in rows.items():
        a = INP[k]
        assert (r["rem"], r["es"], r["ef"], r["tf"], r["crit"]) == (a["rem"], a["es"].isoformat(), a["ef"].isoformat(), a["tf"], a["tf"] <= 0), k
        assert r["weeks"] == [w for w in WEEKS if (k, w) in CD], k
        assert (r["crew"], r["mat"]) == (a["crew"], a["material"]), k
    assert sum(1 for k in rows if INP[k]["tf"] <= 0) == 4 and "four of them critical" in TEXT
    # crew loading table
    crew = {}
    for (k, w), n in CD.items():
        c = crew.setdefault(INP[k]["crew"], {"acts": {}, "days": 0})
        c["acts"][k] = c["acts"].get(k, 0) + n
        c["days"] += n
    assert {c: (len(v["acts"]), v["days"], v["acts"]) for c, v in crew.items()} == {
        "Concrete": (2, 13, {"A005": 8, "A009": 5}), "MEICA": (2, 10, {"A008": 4, "A007": 6}), "Electrical": (1, 2, {"A010": 2})}
    assert "| Concrete | 2 | 13 | A005 (8 wd), A009 (5 wd) |" in TEXT and "| MEICA | 2 | 10 | A008 (4 wd), A007 (6 wd) |" in TEXT
    assert "| Electrical | 1 | 2 | A010 (2 wd) |" in TEXT
    # weekly table and flags
    wk = {}
    for (k, w), n in CD.items():
        wk[(w, INP[k]["crew"])] = wk.get((w, INP[k]["crew"]), 0) + n
    assert wk == {("W1", "Concrete"): 5, ("W1", "MEICA"): 4, ("W2", "Concrete"): 5, ("W2", "MEICA"): 2,
                  ("W3", "MEICA"): 4, ("W3", "Concrete"): 3, ("W3", "Electrical"): 2}
    for (w, c), n in wk.items():
        label = {"W1": "W1 2026-05-01–2026-05-07", "W2": "W2 2026-05-08–2026-05-14", "W3": "W3 2026-05-15–2026-05-22"}[w]
        assert f"| {label} | {c} | {n} | 4 | {'OVER' if n > 4 else 'ok'} |" in TEXT, (w, c)
    assert sorted(k for k, n in wk.items() if n > 4) == [("W1", "Concrete"), ("W2", "Concrete")]
    # need-by list and draft note figures
    for k in ORDER:
        assert f"| {k} | {INP[k]['material']} | {INP[k]['es'].isoformat()} |" in TEXT
    assert INP["A005"]["es"] < DD and all(INP[k]["es"] >= DD for k in ORDER if k != "A005")
    note = re.search(r"^> (Five activities.*)$", TEXT, re.M).group(1)
    for s in ("2026-05-01 to 2026-05-22", "**5 crew-days**", "capacity of **4**", "**2026-04-23**", "**2026-05-04**", "**2026-05-13**", "**2026-05-21**", "2026-06-02"):
        assert s in note, s


def test_their_calc_produces_the_independent_figures():
    t = theirs()
    assert [r["id"] for r in t["activities"]] == ORDER
    for r in t["activities"]:
        a = INP[r["id"]]
        assert (r["remaining_wd"], r["early_start"], r["early_finish"], r["total_float_wd"], r["critical"]) == (a["rem"], a["es"].isoformat(), a["ef"].isoformat(), a["tf"], a["tf"] <= 0)
        assert r["weeks"] == [w for w in WEEKS if (r["id"], w) in CD]
        assert r["crew_days_by_week"] == {w: CD[(r["id"], w)] for w in WEEKS if (r["id"], w) in CD}
        assert r["crew_days_in_window"] == sum(n for (k, _), n in CD.items() if k == r["id"])
        assert r["need_by"] == a["es"].isoformat()
    assert t["counts"] == {"in_window": 5, "critical": 4, "critical_ids": ["A005", "A007", "A009", "A010"], "over_flags": 2, "need_by_past": 1, "no_crew": 0}
    assert [(c["crew"], c["activities"], c["crew_days"], c["breakdown"]) for c in t["crew_loading"]] == [
        ("Concrete", 2, 13, "A005 (8 wd), A009 (5 wd)"), ("MEICA", 2, 10, "A008 (4 wd), A007 (6 wd)"), ("Electrical", 1, 2, "A010 (2 wd)")]
    assert [(w["week"], w["crew"], w["crew_days"], w["capacity"], w["flag"]) for w in t["weekly_loading"]] == [
        ("W1", "Concrete", 5, 4, "OVER"), ("W1", "MEICA", 4, 4, "ok"), ("W2", "Concrete", 5, 4, "OVER"), ("W2", "MEICA", 2, 4, "ok"),
        ("W3", "MEICA", 4, 4, "ok"), ("W3", "Concrete", 3, 4, "ok"), ("W3", "Electrical", 2, 4, "ok")]
    assert t["flags"]["need_by_past"] == [{"id": "A005", "material": "Formwork, ready-mix", "need_by": "2026-04-23"}]
    assert t["outside_window"] == ["A011"]                                         # MS12 is a milestone, excluded from the list
    assert [(m["id"], m["need_by"], m["weeks"]) for m in t["materials"]] == [(k, INP[k]["es"].isoformat(), [w for w in WEEKS if (k, w) in CD]) for k in ORDER]
    assert t["window"]["end"] == "2026-05-22"
    rows = spec_rows()
    for r in t["activities"]:
        s = rows[r["id"]]
        assert (r["remaining_wd"], r["early_start"], r["early_finish"], r["total_float_wd"], r["critical"], r["crew"], r["material"], r["weeks"]) == (
            s["rem"], s["es"], s["ef"], s["tf"], s["crit"], s["crew"], s["mat"], s["weeks"])


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "specs/planner/three-week-look-ahead.md:72 vs 82",
     "A005 shows Rem 7 wd but 8 crew-days in the window: the window counts the data-date day 2026-05-01 (W1 = 5 days) although the 7 remaining days start on 2026-05-04",
     "calc counts working days from the data date inclusive (calc.py build_lookahead: lo = max(es, dd)); the spec gives no rule for whether the data-date day is counted; the OVER flag in W1 (5 vs 4) depends on this"),
    ("ambiguity", "…md:58-64 (Input list) vs fixture demo.json MS12",
     "fixture gives MS12 early_start/early_finish 2026-05-29 (the key date); the monthly-update spec forecasts MS12 on 2026-06-08",
     "no effect on output (milestones are excluded), but the fixture is not the rev-04 CPM result for that row; A011 early_finish and float are null in the fixture although the monthly spec has EF 2026-06-08, TF -6"),
    ("ambiguity", "…md:98-106 (weekly crew table order)",
     "row order is week, then crew-days descending, then crew name; crew table descending by crew-days; neither rule is stated",
     "calc sorts the same way (calc.py: key (week, -crew_days, crew))"),
    ("wording", "…md:110 draft note vs calc",
     "the draft note is agent text; calc produces no narrative, only the fields it is bound to",
     "every figure in the note (5, 4, 2026-04-23, 05-04, 05-13, 05-21, 06-02) equals a calc field"),
]


def test_inventory_is_real():
    assert NUMBER_MISMATCHES == []
    assert CD[("A005", "W1")] == 5 and CD[("A005", "W2")] == 3 and INP["A005"]["rem"] == 7
    assert wdays(date(2026, 5, 4), date(2026, 5, 12)) and len(wdays(date(2026, 5, 4), date(2026, 5, 12))) == 7
    assert theirs()["activities"][0]["crew_days_in_window"] == 8
    by = {a["id"]: a for a in DEMO["activities"]}
    # MS12 early_finish is None since engine 8c23403 (Planner CPM rework); it was 2026-05-29
    assert by["MS12"]["early_finish"] is None and by["A011"]["early_finish"] is None and by["A011"]["total_float_wd"] is None
    assert monthly_rev04()["MS12"]["ef"] == date(2026, 6, 8)
