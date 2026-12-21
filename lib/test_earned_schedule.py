"""Pytest port of the earned-schedule cases in 02-tools/test.js (groundwork main).

Official JS (test.js):

    let base=G.schedule([act("A",10)],[]);
    ok(Math.abs(G.earnedSchedule([act("A",10)],base,{A:50},5).spit-1)<1e-9,"SPI(t)=1");
    ok(Math.abs(G.earnedSchedule([act("A",10)],base,{A:25},5).es-2.5)<1e-9,"ES=2.5");

Further cases below were computed with the same JS function (node, official core.js)
and asserted so the Python port stays locked to those figures.
"""
from lib.earned_schedule import schedule, earned_schedule, earnedSchedule


def act(id, d, **x):
    return {"id": id, "code": id, "d": d, **x}


def rel(frm, to, typ="FS", lag=0):
    return {"from": frm, "to": to, "type": typ, "lag": lag}


# --- official 02-tools/test.js cases ---------------------------------------

def test_official_spi_t_is_1_when_half_done_after_half_the_duration():
    # "10-day activity, half done after 5 days is on plan"
    base = schedule([act("A", 10)], [])
    out = earnedSchedule([act("A", 10)], base, {"A": 50}, 5)
    assert abs(out.spit - 1) < 1e-9


def test_official_es_is_2_5_when_a_quarter_done_at_day_5():
    # "a quarter done is 2.5 days of progress"
    base = schedule([act("A", 10)], [])
    out = earnedSchedule([act("A", 10)], base, {"A": 25}, 5)
    assert abs(out.es - 2.5) < 1e-9


# --- same-inputs-same-figures, locked against node running official core.js

def test_full_object_on_plan_at_day_5():
    base = schedule([act("A", 10)], [])
    out = earned_schedule([act("A", 10)], base, {"A": 50}, 5)
    assert out == {
        "ev": 5, "total": 10, "weighting": "duration",
        "plannedPct": 50, "actualPct": 50, "es": 5, "at": 5, "spit": 1, "svt": 0,
    }


def test_quarter_done_full_object():
    base = schedule([act("A", 10)], [])
    out = earned_schedule([act("A", 10)], base, {"A": 25}, 5)
    assert out["ev"] == 2.5 and out["total"] == 10 and out["weighting"] == "duration"
    assert out["plannedPct"] == 50 and out["actualPct"] == 25
    assert out["es"] == 2.5 and out["at"] == 5 and out["spit"] == 0.5 and out["svt"] == -2.5


def test_d_zero_spit_is_1_and_nothing_earned():
    # JS: spit = D>0 ? es/D : 1
    base = schedule([act("A", 10)], [])
    out = earned_schedule([act("A", 10)], base, {"A": 0}, 0)
    assert out == {
        "ev": 0, "total": 10, "weighting": "duration",
        "plannedPct": 0, "actualPct": 0, "es": 0, "at": 0, "spit": 1, "svt": 0,
    }


def test_complete_at_the_finish():
    base = schedule([act("A", 10)], [])
    out = earned_schedule([act("A", 10)], base, {"A": 100}, 10)
    assert out == {
        "ev": 10, "total": 10, "weighting": "duration",
        "plannedPct": 100, "actualPct": 100, "es": 10, "at": 10, "spit": 1, "svt": 0,
    }


def test_ahead_of_plan_at_day_5():
    # ev already at the finish, so es = fin even though D is 5
    base = schedule([act("A", 10)], [])
    out = earned_schedule([act("A", 10)], base, {"A": 100}, 5)
    assert out["es"] == 10 and out["spit"] == 2 and out["svt"] == 5
    assert out["plannedPct"] == 50 and out["actualPct"] == 100


def test_cost_weighting_when_any_activity_has_cost():
    # A=10d w=0, B=10d w=100, C=5d w=50; FS chain, fin=25, es 0/10/20
    # At D=15 with A 100%, B 50%, C 0%: ev=50, total=150, on plan, es=15, spit=1
    base = schedule([act("A", 10), act("B", 10), act("C", 5)], [rel("A", "B"), rel("B", "C")])
    assert base.fin == 25 and base.R["A"].es == 0 and base.R["B"].es == 10 and base.R["C"].es == 20
    out = earned_schedule(
        [act("A", 10, w=0), act("B", 10, w=100), act("C", 5, w=50)],
        base, {"A": 100, "B": 50, "C": 0}, 15,
    )
    assert out["weighting"] == "cost" and out["ev"] == 50 and out["total"] == 150
    assert abs(out["plannedPct"] - 100 / 3) < 1e-9
    assert abs(out["actualPct"] - 100 / 3) < 1e-9
    assert out["es"] == 15 and out["spit"] == 1 and out["svt"] == 0


def test_two_activity_duration_weighting_on_plan():
    base = schedule([act("A", 4), act("B", 6)], [rel("A", "B")])
    out = earned_schedule([act("A", 4), act("B", 6)], base, {"A": 100, "B": 50}, 7)
    assert out == {
        "ev": 7, "total": 10, "weighting": "duration",
        "plannedPct": 70, "actualPct": 70, "es": 7, "at": 7, "spit": 1, "svt": 0,
    }


def test_zero_duration_activity_does_not_add_to_pv():
    # JS: k is duration (0), total falls back to 1; ev = 0*1 = 0 even at 100%
    base = schedule([act("M", 0)], [])
    out = earned_schedule([act("M", 0)], base, {"M": 100}, 0)
    assert out["ev"] == 0 and out["total"] == 1 and out["es"] == 0 and out["spit"] == 1
