import pathlib
import pytest
from engine.registry import prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

TID = "meeting-room.handover-pack"


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl",
                                                 prompt_loader=prompt_loader_for(pathlib.Path(__file__).parent)))


def test_demo_run_stops_at_outgoing_manager(eng):
    rid = eng.start(TID)
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    so = d["signoffs"][0]
    assert [r["overdue_days"] for r in so["shows"]["open_overdue"]] == [26, 14, 10]
    assert all(r["verified_quote"] != "not found" for r in so["shows"]["open_overdue"])
    assert so["shows"]["not_found"][0]["item"].startswith("As-built sketch")
    assert "5 open items, of which 3 overdue" in so["shows"]["cover_line"]
    assert eng.resume(rid, "Confirm pack")["status"] == "done"
    d = eng.detail(rid)
    assert sorted(f["severity"] for f in d["findings"] if "overdue" in f["title"]) == ["high", "medium", "medium"]
    assert not [f for f in d["findings"] if "figures not in" in f["title"]]


def test_unsupported_closure_finding(tmp_path):
    bad = {"RFI": [{"id": "R-1", "title": "t", "status": "closed", "issued": "2026-04-01", "due": "2026-04-10",
                    "closed_on": None, "owner": "o", "package": "TW-P2"}]}
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e.start(TID, {"registers": bad, "documents": [{"id": "R-1", "text": "x"}], "quotes": {"R-1": "x"}})
    e.execute(rid)
    assert any(f["severity"] == "high" and "stays closed only if the register date supports it" in f["title"]
               for f in e.detail(rid)["findings"])
