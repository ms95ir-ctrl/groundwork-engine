"""End-to-end in demo (mock) mode through the real engine run loop: pauses at each sign-off."""
import json, pathlib
import pytest
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

CONFIRM, REJECT = "Confirm closure", "Reject match (stays open)"
TID = "meeting-room.minutes-action-tracker"


@pytest.fixture
def eng(tmp_path):
    from engine.registry import discover, prompt_loader_for
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl",
              prompt_loader=prompt_loader_for(pathlib.Path(__file__).parent))
    return Engine(Store(tmp_path / "e.db"), llm)


def run_path(eng, a121, a122, agenda="Confirm agenda"):
    rid = eng.start(TID)
    r = eng.execute(rid)
    assert r["status"] == "waiting"
    eng.resume(rid, a121)
    r = eng.resume(rid, a122)
    assert r["status"] == "waiting"
    r = eng.resume(rid, agenda)
    assert r["status"] == "done"
    return rid, eng.detail(rid)


def res(d, step):
    return next(s for s in d["steps"] if s["step_id"] == step)["result"]


def test_pauses_before_chair_with_spec_numbers(eng):
    rid = eng.start(TID)
    r = eng.execute(rid)
    assert r["status"] == "waiting"
    d = eng.detail(rid)
    assert [s["step_id"] for s in d["steps"]][-1] == "chair_1"
    assert "Action 12.1" in d["signoffs"][0]["question"]  # the step follows the matched action
    c = res(d, "count_overdue")["counts"]
    assert c["extracted"] == 4 and c["candidates"] == 2 and c["open_overdue"] == 2 and c["overdue_days"] == [21, 14]
    so = d["signoffs"][0]
    assert so["options"] == [CONFIRM, REJECT]
    assert so["shows"]["days_vs_due"] == "1 day early" and so["shows"]["if_rejected_overdue_days"] == 35
    assert so["shows"]["evidence"]["doc_id"] == "RCB-EML-0240"


def test_headline_path_confirm_121_reject_122(eng):
    rid, d = run_path(eng, CONFIRM, REJECT)
    rc = res(d, "recalc_after_chair")
    assert rc["counts"]["closed"] == 1 and rc["counts"]["overdue_days"] == [28, 21, 14]
    assert [r["id"] for r in rc["agenda_rows"]] == ["12.2", "12.3", "12.4"]
    assert "2026-06-15" in rc["count_line"]
    sev = sorted(f["severity"] for f in d["findings"] if "overdue" in f["title"])
    assert sev == ["high", "medium", "medium"]
    assert len(d["signoffs"]) == 3 and all(s["answer"] for s in d["signoffs"])


@pytest.mark.parametrize("a,b,overdue", [(CONFIRM, CONFIRM, [21, 14]), (REJECT, CONFIRM, [35, 21, 14]), (REJECT, REJECT, [35, 28, 21, 14])])
def test_other_paths(eng, a, b, overdue):
    _, d = run_path(eng, a, b)
    assert res(d, "recalc_after_chair")["counts"]["overdue_days"] == overdue


def test_agenda_draft_uses_only_code_figures(eng):
    _, d = run_path(eng, CONFIRM, REJECT, "Edit later")
    assert not [f for f in d["findings"] if f["severity"] == "high" and "Agenda draft" in f["title"]]
    assert d["status"] == "done"


def test_agenda_with_foreign_number_is_flagged(tmp_path):
    from engine.registry import discover
    class Bad(Llm):
        def complete(self, name, data, department=None):
            if name == "draft_agenda":
                return "Action 12.3 is overdue by 99 days."
            return super().complete(name, data, department)
    e = Engine(Store(tmp_path / "e.db"), Bad(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e.start(TID); e.execute(rid); e.resume(rid, CONFIRM); e.resume(rid, REJECT)
    assert any(f["severity"] == "high" and "figures not in the code result" in f["title"] for f in e.detail(rid)["findings"])


def test_invented_model_quote_is_dropped(tmp_path):
    class Liar(Llm):
        def complete(self, name, data, department=None):
            if name == "match_replies":
                return json.dumps({"matches": [{"action_id": "12.3", "doc_id": "RCB-EML-0240", "completes": True,
                                                "quote": "Access dates for June are attached."}]})
            return super().complete(name, data, department)
    e = Engine(Store(tmp_path / "e.db"), Liar(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e.start(TID); r = e.execute(rid)
    d = e.detail(rid)
    assert res(d, "check_cited_text")["dropped"][0]["reason"] == "cited text not in RCB-EML-0240"
    # no candidate -> no chair step is asked (skipped); the chair only sees the agenda; nothing is closed
    assert [s["step_id"] for s in d["signoffs"]] == ["chair_agenda"]
    assert {s["step_id"]: s["status"] for s in d["steps"]}["chair_1"] == "skipped"
    rc = res(e.detail(rid), "recalc_after_chair")
    assert rc["counts"]["closed"] == 0 and rc["counts"]["open_overdue"] == 4


def test_agent_never_closes_without_chair(eng):
    rid = eng.start(TID); eng.execute(rid)
    d = eng.detail(rid)
    assert "recalc_after_chair" not in [s["step_id"] for s in d["steps"]]
