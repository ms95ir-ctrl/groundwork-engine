"""Section F fixture variety: each monthly rule firing and not firing, plus the no-slip pair, through the tool path.

Folders under fixtures/section-f/. Threshold boundary cases use the fire fixture with an override. Mock mode only.
"""
import json
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "section-f"
TID = "planner.monthly-update-review"

# folder, rule id, expected status, expected value, expected ids (None to skip), thresholds
CASES = [
    ("finish-movement-fire", "finish_movement", "fail", 5, ["MS1"], None),
    ("finish-movement-pass", "finish_movement", "pass", 4, ["MS1"], None),
    ("finish-movement-fire", "finish_movement", "fail", 5, ["MS1"], {"thr_finish_move_wd": 5}),
    ("finish-movement-fire", "finish_movement", "pass", 5, ["MS1"], {"thr_finish_move_wd": 6}),
    ("duration-grew-fire", "duration_grew", "fail", 1, ["A002"], None),
    ("duration-grew-pass", "duration_grew", "pass", 0, [], None),
    ("duration-grew-fire", "duration_grew", "fail", 1, ["A002"], {"thr_dur_growth_wd": 1}),
    ("duration-grew-fire", "duration_grew", "pass", 0, [], {"thr_dur_growth_wd": 2}),
    ("not-started-late-fire", "not_started_late", "fail", 1, ["A002"], None),
    ("not-started-late-pass", "not_started_late", "pass", 0, [], None),
    ("not-started-late-fire", "not_started_late", "fail", 1, ["A002"], {"thr_late_start_wd": 1}),
    ("not-started-late-fire", "not_started_late", "pass", 0, [], {"thr_late_start_wd": 2}),
    ("missed-tasks-fire", "missed_tasks", "fail", 100.0, ["A001"], None),
    ("missed-tasks-pass", "missed_tasks", "pass", 0.0, [], None),
    ("missed-tasks-fire", "missed_tasks", "fail", 100.0, ["A001"], {"thr_missed_pct": 99}),
    ("missed-tasks-fire", "missed_tasks", "pass", 100.0, ["A001"], {"thr_missed_pct": 100}),
    ("no-slip", "finish_movement", "pass", 0, ["MS1"], None),
]


def load_input(folder, thresholds=None):
    d = FIX / folder
    inp = {
        "activities_csv": (d / "activities.csv").read_text(),
        "rev03_progress_csv": (d / "rev03.csv").read_text(),
        "rev04_progress_csv": (d / "rev04.csv").read_text(),
        "dates": json.loads((d / "dates.json").read_text()),
        "logic_mode": "retained",
        "float_threshold": 0,
        "example_dates": True,
        "project": "Cedar Plot (fictional)",
    }
    if thresholds:
        inp["thresholds"] = thresholds
    return inp


def run_tool(tmp_path, folder, thresholds=None):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, load_input(folder, thresholds))
    assert eng.execute(rid)["status"] == "waiting"   # no out-of-sequence: first stop is planner sign-off
    d = eng.detail(rid)
    assert d["signoffs"][-1]["step_id"] == "signoff"
    calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    return d, calc


@pytest.mark.parametrize("folder,rule,status,value,ids,thresholds", CASES,
                         ids=[f"{fo}-{r}-{st}-{t or 'default'}" for fo, r, st, *_, t in CASES])
def test_monthly_section_f_fixture_through_the_tool(tmp_path, folder, rule, status, value, ids, thresholds):
    d, calc = run_tool(tmp_path, folder, thresholds)
    by = {c["id"]: c for c in calc["rule_checks"]}
    c = by[rule]
    assert (c["status"], c["value"]) == (status, value)
    if ids is not None:
        assert c["ids"] == ids
    titles = [f["title"] for f in d["findings"] if f["title"].startswith("Rule failed")]
    if status == "fail":
        assert f"Rule failed: {c['title']}" in titles
    else:
        assert f"Rule failed: {c['title']}" not in titles


def test_no_slip_pair_does_not_crash_and_has_no_slippage(tmp_path):
    d, calc = run_tool(tmp_path, "no-slip")
    assert calc["rev04_vs_rev03"] == {"cal": 0, "wd": 0}
    assert calc["slip_by_wbs"] == []
    assert calc["largest_on_path"] is None
    assert calc["main_wbs_for_new_slip"] is None
    assert all(row["slip_cal"] == 0 and row["slip_wd"] == 0 for row in calc["activities"])
    assert {c["id"]: c["status"] for c in calc["rule_checks"]} == {
        "finish_movement": "pass", "duration_grew": "pass", "not_started_late": "pass", "missed_tasks": "pass"}
    assert not [f for f in d["findings"] if f["title"].startswith("Rule failed")]
    assert calc["files"]["rev03"]["forecast_finish"] == calc["files"]["rev04"]["forecast_finish"] == "2026-03-18"
