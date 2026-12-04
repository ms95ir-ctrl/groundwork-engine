"""End to end in demo mode (mock model, no key): stops at the Procurement lead's sign-off."""
from pathlib import Path

import pytest

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
TID = "buyer.procurement-schedule"


@pytest.fixture
def eng(tmp_path):
    tools = {k: v for k, v in discover().items() if k == TID}
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)


def test_step_kinds_follow_the_spec(eng):
    assert [s["kind"] for s in eng.list_tools()[0]["steps"]] == ["agent", "agent", "agent", "code", "agent", "code", "code", "human", "code"]


def test_demo_run_report_and_findings(eng):
    rid = eng.start(TID, {})
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    assert next(s for s in d["steps"] if s["step_id"] == "output")["result"]["report"] == (HERE / "fixtures/expected_output.txt").read_text()
    so = d["signoffs"][0]
    assert so["shows"]["overdue_for_the_planner"] == ["PKG-FC-01"]
    titles = [(f["severity"], f["title"]) for f in d["findings"]]
    assert ("high", "PKG-FC-01 Facade panels: order-by date passed") in titles
    assert ("medium", "PKG-DR-01 Timber door sets: lead times assumed") in titles
    assert not [f for f in d["findings"] if "did not produce" in f["title"]]
    assert eng.resume(rid, "confirm")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["confirmed"] is True


def test_send_back_and_reject(eng):
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "send-back")["status"] == "done"
    assert eng.detail(rid)["steps"][-1]["result"]["confirmed"] is False
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert eng.resume(rid, "reject")["status"] == "rejected"


def test_invented_date_is_caught(tmp_path):
    class Liar(Llm):
        def complete(self, prompt_name, data, department=""):
            return "order by 2026-12-01" if prompt_name.endswith("check") else super().complete(prompt_name, data, department)
    tools = {k: v for k, v in discover().items() if k == TID}
    eng = Engine(Store(tmp_path / "e.db"), Liar(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)
    rid = eng.start(TID, {})
    eng.execute(rid)
    assert any(f["severity"] == "high" and "date the code did not produce" in f["title"] for f in eng.detail(rid)["findings"])


def test_hand_edited_date_and_unlabelled_leads_become_findings(eng):
    import json as _j
    d = _j.loads((HERE / "fixtures/demo.json").read_text())
    d["packages"][0]["stated_design_release_by"] = "2026-01-01"
    rid = eng.start(TID, d)
    eng.execute(rid)
    f = eng.detail(rid)["findings"]
    hit = [x for x in f if "programme change edited by hand, not re-run" in x["title"]]
    assert len(hit) == 1 and hit[0]["severity"] == "high" and "rather than edited by hand" in hit[0]["detail"]
    assert not [x for x in f if "not labelled assumed" in x["title"]]      # the demo labels its unconfirmed package
