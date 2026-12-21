"""End to end in demo (mock) mode: each site-gate tool runs, stops at its sign-off, resumes, finishes."""
import json
import pytest
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

IDS = {"site-gate.daily-site-report": "sign", "site-gate.weekly-progress-report": "issue",
       "site-gate.labour-and-plant-records": "confirm"}


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


def test_all_three_discovered(eng):
    assert set(IDS) <= set(eng.tools)
    for t in eng.list_tools():
        if t["id"] in IDS:
            assert [s["kind"] for s in t["steps"]] == ["code", "code", "agent", "code", "code", "agent", "human", "code"]


@pytest.mark.parametrize("tool_id,answer", IDS.items())
def test_runs_stops_at_signoff_and_finishes(eng, tool_id, answer):
    rid = eng.start(tool_id)
    run = eng.execute(rid)
    assert run["status"] == "waiting"
    d = eng.detail(rid)
    assert "finalise" not in [s["step_id"] for s in d["steps"]]
    assert "report" in d["signoffs"][0]["shows"]
    run = eng.resume(rid, answer)
    assert run["status"] == "done"
    d = eng.detail(rid)
    assert d["steps"][-1]["result"]["status"] in ("SIGNED", "ISSUED", "CONFIRMED")
    assert not [f for f in d["findings"] if f["severity"] == "high"]   # no guard hit, no mismatch


def test_daily_findings_and_numbers(eng):
    rid = eng.start("site-gate.daily-site-report")
    eng.execute(rid)
    d = eng.detail(rid)
    titles = [f["title"] for f in d["findings"]]
    assert any("N-D16-02-DUP" in t for t in titles)
    assert any("Two weather readings" in t for t in titles)
    rep = d["signoffs"][0]["shows"]["report"]
    assert "DAY TOTAL         30 people        240 h" in rep and "20 h operating   4 h idle" in rep


def test_send_back_and_correct_row(eng):
    rid = eng.start("site-gate.daily-site-report"); eng.execute(rid)
    # "send back" is an explicit send_back outcome: the run ends rejected and finalise does not run.
    assert eng.resume(rid, "send back")["status"] == "rejected"
    assert "finalise" not in [s["step_id"] for s in eng.detail(rid)["steps"]]
    rid = eng.start("site-gate.daily-site-report"); eng.execute(rid)
    assert eng.resume(rid, "correct row")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["status"] == "RETURNED FOR CORRECTION"


def test_draft_figures_guard(eng):
    from engine.contract import RunContext
    import sys; sys.path.insert(0, "tools/site-gate")
    from sitegate_common import figures_not_in_data
    data = {"day_people": 30, "day_hours": 240, "x": "12.4"}
    assert figures_not_in_data("30 people, 240 h, 12.4 m", data) == []
    assert figures_not_in_data("31 people", data) == ["31"]


def test_no_cost(eng, tmp_path):
    rid = eng.start("site-gate.weekly-progress-report"); eng.execute(rid)
    assert eng.llm.total_cost() == 0.0
