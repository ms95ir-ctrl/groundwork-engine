import pathlib
import pytest
from engine.registry import prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

TID = "meeting-room.decision-trail"


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl",
                                                 prompt_loader=prompt_loader_for(pathlib.Path(__file__).parent)))


def test_demo_run_stops_at_director(eng):
    rid = eng.start(TID)
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    so = d["signoffs"][0]
    assert so["options"] == ["Confirm trail", "Mark row out of scope", "Note missing document"]
    assert [r["age_days"] for r in so["shows"]["trail"]] == [104, 97, 95, 87, 82]
    assert so["shows"]["not_found"][0]["label"] == "Written instruction"
    assert "Site email" in so["shows"]["contradiction"]
    assert eng.resume(rid, "Confirm trail")["status"] == "done"
    d = eng.detail(rid)
    assert any(f["severity"] == "high" and "Written instruction" in f["title"] for f in d["findings"])
    assert not [f for f in d["findings"] if "figures not in" in f["title"]]


def test_missing_source_findings(eng):
    rid = eng.start(TID); eng.execute(rid)
    titles = [f["title"] for f in eng.detail(rid)["findings"]]
    assert any(t.startswith("Missing class the director would expect: Written instruction") for t in titles)
    assert "No instruction in the set (flag)" in titles
    assert not any("No minutes" in t or "No mail" in t for t in titles)
