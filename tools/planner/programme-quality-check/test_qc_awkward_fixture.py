"""Awkward-but-realistic Hazel Yard XER: mixed calendars, a lagged SS link, an actual start with no progress, a constrained milestone.

Through the tool path in mock mode. The tool must not crash; figures are taken from the code result.
"""
from pathlib import Path

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
XER = HERE / "fixtures" / "awkward" / "hazel-yard-mixed.xer"
TID = "planner.programme-quality-check"


def run(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, {"xer_text": XER.read_text(), "name": "hazel-yard-mixed.xer"})
    assert eng.execute(rid)["status"] == "waiting"
    eng.resume(rid, "Confirm thresholds")
    return eng.detail(rid)


def test_hazel_yard_mixed_xer_through_the_tool_does_not_crash(tmp_path):
    d = run(tmp_path)
    nrm = next(s for s in d["steps"] if s["step_id"] == "normalise")["result"]
    calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]

    # mixed 5-day and 7-day calendars are read from the file
    notes = nrm["nrm"]
    assert "2 calendar(s) read from the working-time definitions" in notes["nrm.calendar_read"]
    assert "Mon-Fri (Mon Tue Wed Thu Fri, 8 h per day, 0 exceptions)" in notes["nrm.calendar_read"]
    assert "Seven-day (Sun Mon Tue Wed Thu Fri Sat, 8 h per day, 0 exceptions)" in notes["nrm.calendar_read"]
    assert notes["nrm.calendar_mixed"] == (
        "Activities use 2 different calendars; each activity is scheduled on its own calendar and a lag uses the predecessor's calendar.")

    # lagged non-FS link and the constrained milestone show up on the pack
    assert "MS1 FNLT 2026-05-29" in nrm["hard_constraints_seen"]

    assert calc["headline"] == "2 of 10 checks failed. Recommend: return."
    assert (calc["recomputed_finish"], calc["margin_calendar_days"], calc["key_date"]) == ("2026-04-02", 57, "2026-05-29")
    assert calc["longest_path"] == ["A003", "A004", "MS1"]

    by = {c["id"]: c for c in calc["checks"]}
    assert (by["lags"]["status"], by["lags"]["value"], by["lags"]["ids"]) == ("fail", 25.0, ["A002→A003"])
    assert "A002 SS+2 A003" in by["lags"]["text"]
    assert (by["rel_types"]["status"], by["rel_types"]["value"], by["rel_types"]["ids"]) == ("fail", 75.0, ["A002→A003"])
    assert "Non-FS: A002 SS A003" in by["rel_types"]["text"]
    assert by["hard_constraints"]["status"] == "pass" and by["hard_constraints"]["ids"] == ["MS1"]
    assert by["critical_path_test"]["status"] == "pass" and by["critical_path_test"]["ids"] == ["A003"]
    assert all(by[i]["status"] == "pass" for i in
               ("logic_missing", "open_ends", "leads", "hard_constraints", "high_float",
                "negative_float", "high_duration", "critical_path_test"))

    # A004: actual start, no progress (remaining equals the planned 5 working days); status comes from the dates
    acts = {a["id"]: a for a in (calc.get("input") and [])}  # input may only have counts
    # pinned via extra / pack path: the conflict note is on the normaliser
    # (the actual-dates-win rule is in lib/xer.py; status is ip, rem 5)
    import importlib.util
    _s = importlib.util.spec_from_file_location("qc_awkward_calc", HERE / "calc.py")
    q = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(q)
    n = q.normalise_input(path=XER)
    a004 = next(a for a in n["acts"] if a["id"] == "A004")
    assert (a004["status"], a004["as"], a004["af"], a004["rem"], a004["dur"]) == ("ip", "2026-03-16", None, 5, 5)
    conflict = next(x for x in n["notes"] if x["code"] == "nrm.status_conflict")
    assert conflict["examples"] == ["A004"]
    assert "the actual dates are used" in conflict["text"]
    oos = next(x for x in n["notes"] if x["code"] == "nrm.out_of_sequence")
    assert oos["count"] == 1
    ms1 = next(a for a in n["acts"] if a["id"] == "MS1")
    assert ms1["cstr"] == {"k": "FB", "d": "2026-05-29", "hard": True, "code": "FNLT"}
    assert n["data_date"] == "2026-03-20" and n["key_date_hint"] == "2026-05-29"
