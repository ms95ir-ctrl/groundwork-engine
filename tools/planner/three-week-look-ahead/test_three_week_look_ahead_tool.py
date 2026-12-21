import json
import pathlib
import importlib.util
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


def test_produce_and_signoff_expose_outside_the_cut_and_check_on_site(eng):
    """Demo: A011 is outside the three-week cut; A005's material need-by is before the data date."""
    rid = full_run(eng)
    d = eng.detail(rid)
    produce = next(s for s in d["steps"] if s["step_id"] == "produce")["result"]
    assert produce["outside_the_cut"] == ["A011"]
    assert produce["check_on_site"] == [{"id": "A005", "material": "Formwork, ready-mix", "need_by": "2026-04-23"}]
    so = d["signoffs"][-1]["shows"]
    assert so["outside_the_cut"] == ["A011"]
    assert so["check_on_site"] == produce["check_on_site"]
    f = [x for x in d["findings"] if x["title"] == "Outside the cut"]
    assert len(f) == 1 and f[0]["severity"] == "info" and f[0]["detail"] == "A011"


_s = importlib.util.spec_from_file_location("pl_lookahead_tool_mod", pathlib.Path(__file__).parent / "tool.py")
_tool_mod = importlib.util.module_from_spec(_s)
_s.loader.exec_module(_tool_mod)


def _demo_input():
    return json.loads((pathlib.Path(__file__).parent / "fixtures" / "demo.json").read_text())


def test_study_data_demo_started_before_is_a005():
    demo = _demo_input()
    data = _tool_mod.study_data(demo["activities"], demo["data_date"], demo["lookahead_weeks"])
    assert data["data_date"] == "2026-05-01"
    assert [a["id"] for a in data["activities"]] == ["A005", "A008", "A007", "A009", "A010"]
    assert data["started_before"] == [
        {"id": "A005", "name": "Inlet chamber walls", "early_start": "2026-04-23",
         "material": "Formwork, ready-mix"}
    ]
    assert data["no_crew"] == []
    assert data["no_material"] == []
    assert data["crew_on_two"] == [
        {"crew": "Concrete",
         "activities": [{"id": "A005", "early_start": "2026-04-23"},
                        {"id": "A009", "early_start": "2026-05-13"}]},
        {"crew": "MEICA",
         "activities": [{"id": "A008", "early_start": "2026-05-04"},
                        {"id": "A007", "early_start": "2026-05-13"}]},
    ]


def test_study_data_flags_empty_crew_and_material():
    demo = _demo_input()
    acts = [dict(a) for a in demo["activities"]]
    for a in acts:
        if a["id"] == "A008":
            a["crew"] = None
        if a["id"] == "A010":
            a["material"] = None
    data = _tool_mod.study_data(acts, demo["data_date"], demo["lookahead_weeks"])
    assert data["no_crew"] == [{"id": "A008", "name": "Install outlet MEICA"}]
    assert data["no_material"] == [{"id": "A010", "name": "Electrical and ICA"}]
    # MEICA now only on A007, so crew_on_two is Concrete only
    assert [c["crew"] for c in data["crew_on_two"]] == ["Concrete"]


def test_study_step_receives_the_code_lists(eng):
    rid = full_run(eng)
    study = next(s for s in eng.detail(rid)["steps"] if s["step_id"] == "study")["result"]
    assert "A005" in study and "2026-04-23" in study and "Formwork, ready-mix" in study
    assert "started_before" in study and "crew_on_two" in study
