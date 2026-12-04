"""End to end in demo mode (mock model, no key): two sign-off stops, figures from code, disclaimers kept."""
import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm
from pathlib import Path

HERE = Path(__file__).parent
TID = "planner.programme-quality-check"


def make(tmp_path, llm_cls=Llm):
    llm = llm_cls(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    return Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID}), llm


@pytest.fixture
def eng(tmp_path):
    return make(tmp_path)[0]


def so(eng, rid, step):
    return next(x for x in eng.detail(rid)["signoffs"] if x["step_id"] == step)


def test_step_kinds_follow_the_spec(eng):
    t = eng.list_tools()[0]
    assert t["signoff_by"] == "Planner" and t["starred"]
    assert [s["kind"] for s in t["steps"]] == ["agent", "code", "agent", "human", "code", "agent", "code", "code", "human", "code"]


def test_stops_before_calculation_for_threshold_confirmation(eng):
    rid = eng.start(TID, {})
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    assert {s["step_id"] for s in d["steps"]} == {"get-data", "normalise", "study", "thresholds"}
    assert "not bought" in so(eng, rid, "thresholds")["shows"]["source"]


def test_full_demo_run_shows_spec_figures_and_stops_for_reviewer(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "Confirm thresholds")["status"] == "waiting"
    s = so(eng, rid, "signoff")
    sh = s["shows"]
    assert s["options"] == ["Return", "Accept with comments", "Accept"]
    assert sh["headline"] == "9 of 10 checks failed. Recommend: return."
    assert (sh["recomputed_finish"], sh["margin_calendar_days"]) == ("2026-07-29", -61)
    assert "pins the remaining dates" in sh["critical_path_test_why"]
    assert len(sh["failed_checks"]) == 9 and len(sh["draft_comment_list"]) == 9
    assert "not verified against P6" in sh["disclaimer"]
    run = eng.resume(rid, "Return")
    assert run["status"] == "done"
    rec = next(x for x in eng.detail(rid)["steps"] if x["step_id"] == "record")["result"]
    assert rec["decision"] == "Return" and "not verified against P6" in rec["disclaimer"]


def test_findings_have_severities(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "Confirm thresholds")
    f = eng.detail(rid)["findings"]
    assert sum(1 for x in f if x["severity"] == "high") == 2   # critical path test, negative float
    assert sum(1 for x in f if x["severity"] == "medium") == 8   # 7 of the spec's 10 + the additional CPLI check
    assert sum(1 for x in f if x["severity"] == "info") == 1
    assert not any("did not produce" in x["title"] for x in f)  # mock draft quotes only code figures


def test_send_back_at_thresholds_ends_the_run(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "Send back")["status"] == "rejected"


def test_agent_draft_with_an_invented_figure_is_caught(tmp_path):
    class Liar(Llm):
        def complete(self, prompt_name, data, department=""):
            if prompt_name.endswith("check"):
                return "A005 is 77 working days long."
            return super().complete(prompt_name, data, department)
    eng, _ = make(tmp_path, Liar)
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "Confirm thresholds")
    high = [f for f in eng.detail(rid)["findings"] if "did not produce" in f["title"]]
    assert high and high[0]["severity"] == "high" and "77" in high[0]["detail"]


def test_demo_costs_nothing(tmp_path):
    eng, llm = make(tmp_path)
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "Confirm thresholds")
    assert llm.total_cost() == 0.0 and llm.mode == "mock"
