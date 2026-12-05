"""Section F findings rules for monthly-update-review, computed in code, no model figures.

monthly.finish_movement, monthly.duration_grew, monthly.not_started_late, monthly.missed_tasks.
Demo values are the Northgate (fictional) files. The existing findings and the demo output of the spec are untouched.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
_s = importlib.util.spec_from_file_location("planner_monthly_calc_rules_f", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["planner_monthly_calc_rules_f"] = calc
_s.loader.exec_module(calc)

F = HERE / "fixtures"
ACT, P3, P4 = [(F / n).read_text() for n in ("northgate-rev02-activities.csv", "northgate-rev03-progress.csv", "northgate-rev04-progress.csv")]
DATES = json.loads((F / "run-input.json").read_text())
TID = "planner.monthly-update-review"


def rules(act=ACT, p3=P3, p4=P4, dates=DATES, thresholds=None):
    r = calc.compare(act, p3, p4, dates, 0, "retained", thresholds)
    return {c["id"]: c for c in r["rule_checks"]}, r


# a tiny clean network: A002 is one day behind (the file must have some slip), nothing else is flagged at the defaults
CLEAN_ACT = ("id,name,wbs,dur_wd,predecessors,constraint,constraint_date,crew,material\n"
             "A001,One,1,5,,,,G,-\nA002,Two,1,8,A001FS,,,G,-\nMS,Done,1,0,A002FS,FNLT,2026-04-30,-,-\n")
CLEAN_P3 = "id,status,pct,actual_start,actual_finish,remaining_wd\nA001,cp,100,2026-03-02,2026-03-06,0\n"
CLEAN_P4 = CLEAN_P3 + "A002,ip,37.5,2026-03-09,,4\n"
CLEAN_DATES = {"plan_start": "2026-03-02", "key_date": "2026-04-30", "rev03_data_date": "2026-03-06", "rev04_data_date": "2026-03-13"}


def clean(**kw):
    return rules(CLEAN_ACT, CLEAN_P3, CLEAN_P4, CLEAN_DATES, **kw)


def test_all_four_rules_pass_on_a_clean_network():
    rc, _ = clean()
    assert list(rc) == ["finish_movement", "duration_grew", "not_started_late", "missed_tasks"]
    assert {k: c["status"] for k, c in rc.items()} == dict.fromkeys(rc, "pass")
    assert (rc["finish_movement"]["value"], rc["missed_tasks"]["value"]) == (1, 0)
    assert rc["duration_grew"]["status"] == "pass"       # +1 working day is not MORE than the limit of 1


# ---- finish movement ------------------------------------------------------------------------------------
def test_finish_movement_demo_and_threshold():
    rc, r = rules()
    c = rc["finish_movement"]
    assert (c["status"], c["value"], c["limit"], c["severity"], c["rule"]) == ("fail", 5, 5, "high", "monthly.finish_movement")
    assert r["rev04_vs_rev03"] == {"cal": 7, "wd": 5}                       # same number the existing table shows
    assert "from 2026-06-01 to 2026-06-08" in c["text"] and "7 calendar days" in c["text"]
    assert rules(thresholds={"thr_finish_move_wd": 6})[0]["finish_movement"]["status"] == "pass"
    assert rules(thresholds={"thr_finish_move_wd": 1})[0]["finish_movement"]["status"] == "fail"


def test_finish_movement_negative_when_the_finish_moves_less_than_the_limit():
    assert clean()[0]["finish_movement"]["status"] == "pass"
    # A002 now has 6 days left: the finish moves 3 working days later, below the default 5, above a threshold of 3
    p4 = CLEAN_P3 + "A002,ip,25,2026-03-09,,6\n"
    rc, _ = rules(CLEAN_ACT, CLEAN_P3, p4, CLEAN_DATES)
    assert (rc["finish_movement"]["status"], rc["finish_movement"]["value"]) == ("pass", 3)
    assert rules(CLEAN_ACT, CLEAN_P3, p4, CLEAN_DATES, {"thr_finish_move_wd": 3})[0]["finish_movement"]["status"] == "fail"


# ---- duration grew --------------------------------------------------------------------------------------
def test_duration_grew_demo_values():
    c = rules()[0]["duration_grew"]
    assert (c["status"], c["value"], c["severity"]) == ("fail", 3, "medium")
    assert c["ids"] == ["A003", "A004", "A005"]
    for frag in ("A003 10 to 17 wd (+7)", "A004 6 to 8 wd (+2)", "A005 12 to 14 wd (+2)"):
        assert frag in c["text"]


def test_duration_grew_threshold_and_exact_boundary():
    assert rules(thresholds={"thr_dur_growth_wd": 2})[0]["duration_grew"]["ids"] == ["A003"]       # growth must be MORE than the limit
    assert rules(thresholds={"thr_dur_growth_wd": 7})[0]["duration_grew"]["status"] == "pass"


def test_duration_grew_positive_in_progress_and_negative_on_plan():
    p4 = CLEAN_P3 + "A002,ip,25,2026-03-09,,6\n"                     # 5 worked + 6 left = 11 against 8
    c = rules(CLEAN_ACT, CLEAN_P3, p4, CLEAN_DATES)[0]["duration_grew"]
    assert (c["status"], c["ids"]) == ("fail", ["A002"]) and "A002 8 to 11 wd (+3)" in c["text"]
    assert clean()[0]["duration_grew"]["status"] == "pass"


# ---- missing actual start -------------------------------------------------------------------------------
def test_not_started_late_demo_values():
    c = rules()[0]["not_started_late"]
    assert (c["status"], c["value"], c["severity"]) == ("fail", 3, "medium")
    assert c["ids"] == ["A007", "A008", "A009"]
    assert "A007 (baseline start 2026-04-28)" in c["text"] and "A008 (baseline start 2026-04-22)" in c["text"]


def test_not_started_late_clears_when_an_actual_start_is_given():
    p4 = P4 + "A008,ip,10,2026-04-24,,3\n"
    assert rules(p4=p4)[0]["not_started_late"]["ids"] == ["A007", "A009"]


def test_not_started_late_threshold_moves_the_cut_earlier():
    # only baseline starts at least 4 working days before the data date count: A008 (04-22) yes, A007 and A009 (04-28, 3 wd) no
    assert rules(thresholds={"thr_late_start_wd": 4})[0]["not_started_late"]["ids"] == ["A008"]


def test_not_started_late_negative_milestones_are_ignored_and_clean_passes():
    c = rules()[0]["not_started_late"]
    assert "MS12" not in c["ids"]
    assert clean()[0]["not_started_late"]["status"] == "pass"


# ---- missed tasks ---------------------------------------------------------------------------------------
def test_missed_tasks_demo_values():
    c = rules()[0]["missed_tasks"]
    assert (c["status"], c["value"], c["unit"], c["limit"], c["severity"]) == ("fail", 25.0, "%", 5, "medium")
    assert c["ids"] == ["A005", "A008"] and "2 of 8 activities" in c["text"]


def test_missed_tasks_threshold_and_negative():
    assert rules(thresholds={"thr_missed_pct": 25})[0]["missed_tasks"]["status"] == "pass"      # limit is exceeded only above it
    assert rules(thresholds={"thr_missed_pct": 24})[0]["missed_tasks"]["status"] == "fail"
    assert clean()[0]["missed_tasks"]["status"] == "pass"


def test_missed_tasks_zero_due_does_not_divide_by_zero():
    # data date before anything is due: nothing is due, so nothing is missed (0 %, pass)
    dates = dict(CLEAN_DATES, rev03_data_date="2026-03-02", rev04_data_date="2026-03-03")
    hdr = "id,status,pct,actual_start,actual_finish,remaining_wd\n"
    c = rules(CLEAN_ACT, hdr, hdr + "A001,ip,20,2026-03-02,,5\n", dates)[0]["missed_tasks"]
    assert (c["status"], c["value"]) == ("pass", 0) and "0 of 0" in c["text"]


def test_defaults_and_note():
    assert calc.DEFAULT_RULE_THRESHOLDS == {"thr_finish_move_wd": 5, "thr_dur_growth_wd": 1, "thr_late_start_wd": 0, "thr_missed_pct": 5}
    _, r = rules()
    assert r["rule_thresholds"] == calc.DEFAULT_RULE_THRESHOLDS
    assert "researched summary" in r["rules_note"] and "paid DCMA manual was not bought" in r["rules_note"]


# ---- through the tool ----------------------------------------------------------------------------------
def test_tool_findings_and_signoff_for_the_demo():
    from tools.contracts import run_demo
    status, ctx, at = run_demo.run("monthly-update-review", {}, log=lambda *_: None)
    got = [(f.severity, f.title) for f in ctx.findings if f.title.startswith("Rule failed")]
    assert got == [("high", "Rule failed: Forecast finish movement"), ("medium", "Rule failed: Duration grew"),
                   ("medium", "Rule failed: Missing actual start"), ("medium", "Rule failed: Missed tasks")]
    shows = ctx.results["signoff"]["shows"]
    assert [c["id"] for c in shows["review_rules"]] == ["finish_movement", "duration_grew", "not_started_late", "missed_tasks"]
    assert "researched summary" in shows["review_rules_note"]
