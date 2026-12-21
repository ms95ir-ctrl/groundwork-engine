"""Reproduces the synthetic demo of spec 'Monthly programme update review' (Northgate, fictional) exactly."""
import json
from pathlib import Path

import pytest

import importlib.util, sys

_p = Path(__file__).parent / "calc.py"
_s = importlib.util.spec_from_file_location("planner_monthly_calc", _p)
calc = importlib.util.module_from_spec(_s)
sys.modules["planner_monthly_calc"] = calc
_s.loader.exec_module(calc)

F = Path(__file__).parent / "fixtures"
ACT, P3, P4 = (F / "northgate-rev02-activities.csv").read_text(), (F / "northgate-rev03-progress.csv").read_text(), (F / "northgate-rev04-progress.csv").read_text()
DATES = json.loads((F / "run-input.json").read_text())


@pytest.fixture(scope="module")
def res():
    return calc.compare(ACT, P3, P4, DATES)


def test_finish_movement_table(res):
    f = res["files"]
    got = {k: (v["forecast_finish"], v["slip_vs_baseline_cal"], v["slip_vs_baseline_wd"], v["margin_to_key_date_cal"]) for k, v in f.items()}
    assert got == {"rev02": ("2026-05-22", 0, 0, 7), "rev03": ("2026-06-01", 10, 6, -3), "rev04": ("2026-06-08", 17, 11, -10)}
    assert res["rev04_vs_rev03"] == {"cal": 7, "wd": 5}
    assert res["newly_critical"] == [] and res["dropped_critical"] == [] and res["only_in_one_file"] == []


SPEC_ROWS = """A001 cp 2026-03-06 2026-03-06 0 0 0 0 - -
A002 cp 2026-03-18 2026-03-18 0 0 0 0 - -
A003 cp 2026-04-09 2026-04-10 1 1 -1 0 Y -
A004 cp 2026-04-17 2026-04-22 5 3 -1 0 Y -
A005 ip 2026-05-05 2026-05-12 7 5 -1 -6 Y Y
A006 cp 2026-04-29 2026-05-01 2 2 4 0 - -
A007 ns 2026-05-13 2026-05-20 7 5 -1 -6 Y Y
A008 ns 2026-05-05 2026-05-07 2 2 5 3 - -
A009 ns 2026-05-12 2026-05-19 7 5 0 -5 Y Y
A010 ns 2026-05-25 2026-06-01 7 5 -1 -6 Y Y
A011 ns 2026-06-01 2026-06-08 7 5 -1 -6 Y Y
A013 cp 2026-03-16 2026-03-16 0 0 0 0 - -
MS12 ns 2026-06-01 2026-06-08 7 5 -1 -6 Y Y""".splitlines()


def test_activity_comparison_all_13_rows(res):
    yn = lambda v: "Y" if v else "-"
    got = [f"{r['id']} {r['status_now']} {r['earlier_ef']} {r['this_ef']} {r['slip_cal']} {r['slip_wd']} {r['earlier_tf']} {r['this_tf']} {yn(r['crit_then'])} {yn(r['crit_now'])}"
           for r in res["activities"]]
    assert got == SPEC_ROWS


def test_wbs_and_driving_path(res):
    assert [(w["wbs"], w["slipped"], w["activities"], w["largest_slip_cal"], w["largest_on"]) for w in res["slip_by_wbs"]] == \
        [("1.2 Civils", 5, 6, 7, "A005"), ("1.3 MEICA", 4, 4, 7, "A007")]
    assert [p["id"] for p in res["driving_path"]] == ["A005", "A007", "A010", "A011", "MS12"]
    assert all(p["slip_cal"] == 7 for p in res["driving_path"])
    assert res["largest_on_path"]["id"] == "A005"


def test_earned_schedule(res):
    e3, e4 = res["earned_schedule"]["rev03"], res["earned_schedule"]["rev04"]
    assert (e3["elapsed_wd"], e3["planned_pct"], e3["earned_pct"], e3["es_wd"], e3["spi_t"], e3["sv_t_wd"]) == (25, "37.3", "30.1", 19, 0.76, -6)
    assert (e4["elapsed_wd"], e4["planned_pct"], e4["earned_pct"], e4["es_wd"], e4["spi_t"], e4["sv_t_wd"]) == (45, "80.7", "57.8", 35.5, 0.79, -9.5)
    assert "not a CPM finish forecast" in e4["note"]


def test_narrative_matches_spec_figures(res):
    t = calc.narrative_text(res)
    for s in ["2026-05-01", "2026-06-08", "7 calendar days / 5 working days", "2026-06-01", "17 calendar days / 11 working days",
              "2026-05-22", "2026-05-29", "-10 calendar days", "A005 → A007 → A010 → A011 → MS12", "A005 Inlet chamber walls",
              "7 calendar days (early finish moves from 2026-05-05 to 2026-05-12; remaining duration 7 working days)",
              "WBS 1.2 Civils", "SPI(t) at this data date is 0.79", "SV(t) is -9.5 working days", "not a determination of entitlement"]:
        assert s in t, s


def test_pack_labels(res):
    out = calc.render_pack(res, calc.narrative_text(res))
    assert "not a P6 F9 reprint" in out and "Example dates" in out and "contractual or legal determination" in out


def test_out_of_sequence_detected():
    acts = calc.parse_activities(ACT)
    prog = calc.parse_progress("id,status,pct,actual_start,actual_finish,remaining_wd\nA001,ip,50,2026-03-02,,3\nA002,ip,10,2026-03-09,,7\n")
    assert calc.out_of_sequence(acts, prog) == ["A002"]


def test_fail_closed_on_unsupported_logic_and_loops():
    with pytest.raises(calc.ModelError, match="only finish-to-start"):
        calc.parse_activities("id,name,wbs,dur_wd,predecessors,constraint,constraint_date\nX,x,1,3,YSS,,\n")
    loop = "id,name,wbs,dur_wd,predecessors,constraint,constraint_date\nX,x,1,3,YFS,,\nY,y,1,3,XFS,,\n"
    with pytest.raises(calc.ModelError, match="logic loop"):
        calc.topo(calc.parse_activities(loop))
    chk = calc.check_inputs(calc.parse_activities(ACT), {"rev04": calc.parse_progress(P4.replace("A013,", "Z999,"))}, {"rev04": "2026-05-01"})
    assert chk["missing_ids"] and chk["logic_loop"] is None


# ---- no slip between identical monthly programmes ----------------------------------------------------------
NO_SLIP_ACT = ("id,name,wbs,dur_wd,predecessors,constraint,constraint_date,crew,material\n"
               "A001,One,1.1 Works,5,,,,G,-\nA002,Two,1.1 Works,8,A001FS,,,G,-\n"
               "MS,Done,1.2 End,0,A002FS,FNLT,2026-04-30,-,-\n")
NO_SLIP_PROG = ("id,status,pct,actual_start,actual_finish,remaining_wd\n"
                "A001,cp,100,2026-03-02,2026-03-06,0\n"
                "A002,cp,100,2026-03-09,2026-03-18,0\n"
                "MS,cp,100,2026-03-18,2026-03-18,0\n")
NO_SLIP_DATES = {"plan_start": "2026-03-02", "key_date": "2026-04-30",
                 "rev03_data_date": "2026-03-20", "rev04_data_date": "2026-04-17"}


def test_identical_programmes_do_not_crash_and_show_no_slip():
    """The same completed programme in both months: compare() used to raise ValueError on max() of an empty WBS list."""
    r = calc.compare(NO_SLIP_ACT, NO_SLIP_PROG, NO_SLIP_PROG, NO_SLIP_DATES, 0, "retained")
    assert r["rev04_vs_rev03"] == {"cal": 0, "wd": 0}
    assert r["files"]["rev03"]["forecast_finish"] == r["files"]["rev04"]["forecast_finish"] == "2026-03-18"
    assert r["files"]["rev04"]["slip_vs_baseline_wd"] == 0
    assert r["slip_by_wbs"] == []
    assert r["largest_on_path"] is None
    assert r["main_wbs_for_new_slip"] is None
    assert r["newly_critical"] == [] and r["dropped_critical"] == []
    assert all(row["slip_cal"] == 0 and row["slip_wd"] == 0 for row in r["activities"])
    assert {c["id"]: c["status"] for c in r["rule_checks"]} == dict.fromkeys(
        ("finish_movement", "duration_grew", "not_started_late", "missed_tasks"), "pass")
    text = calc.narrative_text(r)
    assert "There is no slip on the driving path versus last month" in text
    assert "No WBS has new slip" in text
    pack = calc.render_pack(r, text)
    assert "0 calendar days / 0 working days later than last month" in text
    assert "Rev 04 versus rev 03: +0 calendar days, +0 working days" in pack
