import pathlib
import pytest
from engine.registry import prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

TID = "planner.three-week-look-ahead"
DISCLAIMER = "Dates are recalculated by our own scheduling code; the CPM is not verified against P6."


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl",
                                                 prompt_loader=prompt_loader_for(pathlib.Path(__file__).parent)))


def full_run(eng):
    rid = eng.start(TID)
    assert eng.execute(rid)["status"] == "waiting"
    assert eng.resume(rid, "Confirm assignments")["status"] == "waiting"
    return rid


def test_stops_at_both_signoffs_and_keeps_disclaimer(eng):
    rid = full_run(eng)
    d = eng.detail(rid)
    so = d["signoffs"][-1]
    assert so["step_id"] == "site_manager_signs" and so["options"][0].startswith("Sign look-ahead")
    assert DISCLAIMER in so["shows"]["disclaimer"]
    assert "assumption" in so["shows"]["capacity_note"]
    assert [a["id"] for a in so["shows"]["activities"]] == ["A005", "A008", "A007", "A009", "A010"]
    assert eng.resume(rid, so["options"][0])["status"] == "done"
    d = eng.detail(rid)
    produce = next(s for s in d["steps"] if s["step_id"] == "produce")["result"]
    assert DISCLAIMER in produce["disclaimer"]
    titles = [f["title"] for f in d["findings"]]
    assert "Concrete over capacity in W1" in titles and "Concrete over capacity in W2" in titles
    assert not [t for t in titles if "figures not in" in t]


def test_pauses_first_at_planner_confirmation(eng):
    rid = eng.start(TID); eng.execute(rid)
    so = eng.detail(rid)["signoffs"][0]
    assert so["step_id"] == "confirm_assignments" and so["shows"]["all_assigned"] is True


def test_cpm_agrees_with_input_in_demo_no_difference_findings(eng):
    rid = full_run(eng)
    d = eng.detail(rid)
    assert not [f for f in d["findings"] if "differs from the input schedule" in f["title"]]
    so = d["signoffs"][-1]
    assert so["shows"]["cpm_differences_from_input"] == []


def test_difference_becomes_a_finding(eng):
    import json
    demo = json.loads((pathlib.Path(__file__).parent / "fixtures" / "demo.json").read_text())
    for a in demo["activities"]:
        if a["id"] == "A009":
            a["early_finish"] = "2026-05-20"
    rid = eng.start(TID, {"activities": demo["activities"]})
    eng.execute(rid); eng.resume(rid, "Confirm assignments")
    d = eng.detail(rid)
    f = [f for f in d["findings"] if "differs from the input schedule" in f["title"]]
    assert len(f) == 1 and f[0]["title"].startswith("A009: recomputed early_finish") and f[0]["severity"] == "medium"


def test_ms12_finding_is_raised_high_with_days(eng):
    rid = full_run(eng)
    eng.resume(rid, eng.detail(rid)["signoffs"][-1]["options"][0])
    d = eng.detail(rid)
    f = [x for x in d["findings"] if "MS12" in x["title"]]
    assert len(f) == 1 and f[0]["severity"] == "high"
    assert f[0]["title"] == ("MS12 Sectional completion: computed finish 2026-06-08 is 10 calendar days "
                             "(6 working days) after the FNLT constraint 2026-05-29")
    assert "Contractual: yes (constraint date equals the key date)" in f[0]["detail"]
    produce = next(s for s in d["steps"] if s["step_id"] == "produce")["result"]
    assert produce["constraints"][0]["stated_constraint_date"] == "2026-05-29"
    assert produce["constraints"][0]["computed_early_finish"] == "2026-06-08"
