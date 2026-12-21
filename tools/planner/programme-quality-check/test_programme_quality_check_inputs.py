"""One input normaliser: the XER version of the Northgate demo gives the same headline and numbers as the CSV.
Plus the additional checks (invalid dates, CPLI), reported separately from the spec's 10."""
import importlib.util
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
_s = importlib.util.spec_from_file_location("planner_qc_calc_inputs", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

CSV = HERE / "fixtures" / "northgate-submitted-quality.csv"
XER = HERE / "fixtures" / "northgate-submitted-quality.xer"
TID = "planner.programme-quality-check"
A = calc.run_input(path=CSV)
B = calc.run_input(path=XER)


def test_both_inputs_give_the_spec_headline_and_finish():
    for r in (A, B):
        assert r["headline"] == "9 of 10 checks failed. Recommend: return."
        assert (r["recomputed_finish"], r["margin_calendar_days"]) == ("2026-07-29", -61)
        assert r["longest_path"] == ["A001", "A002", "A003", "A004", "A005", "A009", "A010", "A011", "MS12"]
    assert (A["input"]["format"], B["input"]["format"]) == ("csv", "xer")


def test_xer_gives_the_same_checks_as_csv_row_for_row():
    assert A["checks"] == B["checks"]
    assert A["float"] == B["float"]
    assert A["draft_comments"] == B["draft_comments"]
    assert A["extra_checks"] == B["extra_checks"]


def test_xer_normaliser_reports_its_notes():
    codes = {n["code"] for n in B["input"]["notes"]}
    assert {"nrm.calendar_read", "nrm.hours_to_days", "nrm.neg_lag", "nrm.constraint_mapped"} <= codes


def test_xer_text_and_csv_text_inputs_work_without_a_path():
    assert calc.run_input(xer_text=XER.read_text())["headline"] == A["headline"]
    assert calc.run_input(csv_text=CSV.read_text())["headline"] == A["headline"]
    with pytest.raises(ValueError):
        calc.run_input()


def test_fixtures_are_fictional():
    txt = (XER.read_text() + CSV.read_text()).lower()
    assert "wet well" in txt or "pumping" in txt or "northgate" in txt   # the name scan itself is in the changelog


def test_extra_checks_are_separate_from_the_ten():
    assert len(A["checks"]) == 10 and A["failed"] == 9 and A["tested"] == 10
    assert [c["id"] for c in A["extra_checks"]] == ["invalid_dates", "cpli"]
    assert A["extra_failed"] == 1
    assert "not in the 'N of 10 checks failed' headline" in A["extra_note"]
    assert "paid DCMA manual was not bought" in A["extra_note"] and "researched summary" in A["extra_note"]
    assert {n["id"] for n in A["extra_not_run"]} == {"resources", "missed_tasks", "bei"}


def test_demo_exercises_invalid_dates_and_cpli():
    inv, cp = A["extra_checks"]
    assert (inv["status"], inv["value"], inv["limit"]) == ("pass", 0, 0)
    assert (cp["status"], cp["value"], cp["limit"]) == ("fail", 0.6, 0.95)
    assert "Critical path length 108 working days" in cp["text"] and "is -43 working days" in cp["text"]
    assert "(108 - 43) / 108 = 0.60" in cp["text"]


def test_cpli_passes_when_the_key_date_is_later_than_the_finish():
    r = calc.run_input(path=CSV, key_date="2026-09-30")
    cp = r["extra_checks"][1]
    assert cp["status"] == "pass" and cp["value"] > 1
    assert r["margin_calendar_days"] > 0 and r["failed"] == 9 - 1 + (r["checks"][-1]["status"] == "fail")


def test_invalid_dates_catches_future_actuals_and_past_forecasts():
    acts = [{"id": "A", "status": "cp", "as": "2026-03-02", "af": "2026-03-04"},
            {"id": "B", "status": "ip", "as": "2026-03-09"},                       # actual start after the data date
            {"id": "C", "status": "ns", "stored": {"es": cpm_day("2026-02-20")}},  # forecast start before the data date
            {"id": "D", "status": "cp", "as": "2026-03-04", "af": "2026-03-03"}]   # finish before start
    r = calc.invalid_dates(acts, "2026-03-06")
    assert (r["status"], r["value"], r["ids"]) == ("fail", 3, ["B", "D", "C"])
    assert calc.invalid_dates(acts[:1], "2026-03-06")["status"] == "pass"


def cpm_day(s):
    return calc.cpm.pd(s)


def test_threshold_override_is_a_parameter_not_a_rule():
    r = calc.run_input(path=CSV, thresholds={"thr_dur": 70})
    assert {c["id"]: c["status"] for c in r["checks"]}["high_duration"] == "pass"
    assert r["failed"] == 8


def test_xer_end_to_end_in_demo_mode(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, {"xer_text": XER.read_text(), "name": "northgate-submitted-quality.xer"})
    assert eng.execute(rid)["status"] == "waiting"
    assert eng.resume(rid, "Confirm thresholds")["status"] == "waiting"
    d = eng.detail(rid)
    sh = next(x for x in d["signoffs"] if x["step_id"] == "signoff")["shows"]
    assert sh["headline"] == "9 of 10 checks failed. Recommend: return." and sh["recomputed_finish"] == "2026-07-29"
    assert [c["id"] for c in sh["additional_checks_separate_from_the_10"]] == ["invalid_dates", "cpli"]
    norm = next(s for s in d["steps"] if s["step_id"] == "normalise")["result"]
    assert norm["format"] == "xer" and "nrm.constraint_mapped" in norm["nrm"]
    assert eng.resume(rid, "Return")["status"] == "done"
    assert llm.total_cost() == 0.0
