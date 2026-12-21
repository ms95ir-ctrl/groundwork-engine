"""Awkward-but-realistic Hazel Yard look-ahead: Saturday data date, window-edge straddles, crew labels that differ only in case or space.

Through the tool path in mock mode. The tool must not crash; figures are taken from the code result.

Documented behaviour (not changed here): crew names are grouped as written, so 'Civil', 'civil' and ' Civil'
are three crews. The look-ahead calendar is Monday–Friday with no holidays, so a weekend data date is used
in place of a holiday; Saturday and Sunday simply contribute no crew-days.
"""
import importlib.util
import json
from pathlib import Path

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "awkward" / "hazel-yard-weekend.json"
TID = "planner.three-week-look-ahead"

_s = importlib.util.spec_from_file_location("planner_lookahead_calc_awkward", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)


def load_input():
    pack = json.loads(FIX.read_text())
    rows = calc.recompute(pack["network"])
    return {"network": pack["network"], "activities": rows, "data_date": pack["data_date"],
            "lookahead_weeks": pack["lookahead_weeks"], "key_date": pack["key_date"],
            "capacity_crew_days_per_week": pack["capacity_crew_days_per_week"]}


def run(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, load_input())
    assert eng.execute(rid)["status"] == "waiting"
    eng.resume(rid, "Confirm assignments")
    d = eng.detail(rid)
    L = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    return d, L


def test_hazel_yard_weekend_straddle_and_crew_labels_through_the_tool(tmp_path):
    d, L = run(tmp_path)

    assert L["window"] == {
        "start": "2026-05-02", "end": "2026-05-23", "weeks": 3,
        "week_spans": [
            {"week": "W1", "start": "2026-05-02", "end": "2026-05-08"},
            {"week": "W2", "start": "2026-05-09", "end": "2026-05-15"},
            {"week": "W3", "start": "2026-05-16", "end": "2026-05-23"},
        ],
    }
    # A002 started before the Saturday data date and finishes in W1; A003 starts in W2 and finishes after the cut
    by = {r["id"]: r for r in L["activities"]}
    assert list(by) == ["A002", "A004", "A003"]
    assert (by["A002"]["early_start"], by["A002"]["early_finish"], by["A002"]["crew_days_by_week"], by["A002"]["critical"]) == (
        "2026-04-27", "2026-05-08", {"W1": 5}, True)
    assert by["A002"]["crew"] == "Civil" and by["A002"]["crew_days_in_window"] == 5
    assert (by["A003"]["early_start"], by["A003"]["early_finish"], by["A003"]["crew_days_by_week"], by["A003"]["critical"]) == (
        "2026-05-11", "2026-05-29", {"W2": 5, "W3": 5}, True)
    assert by["A003"]["crew"] == "civil" and by["A003"]["crew_days_in_window"] == 10   # 5 of 15 remaining days sit after the cut
    assert (by["A004"]["early_start"], by["A004"]["early_finish"], by["A004"]["crew"], by["A004"]["crew_days_by_week"]) == (
        "2026-05-04", "2026-05-06", " Civil", {"W1": 3})
    assert L["outside_window"] == []

    # three crew labels, not merged
    assert [(c["crew"], c["activities"], c["crew_days"], c["breakdown"]) for c in L["crew_loading"]] == [
        ("civil", 1, 10, "A003 (10 wd)"),
        ("Civil", 1, 5, "A002 (5 wd)"),
        (" Civil", 1, 3, "A004 (3 wd)"),
    ]
    assert [(w["week"], w["crew"], w["crew_days"], w["flag"]) for w in L["weekly_loading"]] == [
        ("W1", "Civil", 5, "ok"),
        ("W1", " Civil", 3, "ok"),
        ("W2", "civil", 5, "ok"),
        ("W3", "civil", 5, "ok"),
    ]
    assert L["weekly_loading"][0]["span"] == "2026-05-02–2026-05-08"

    assert L["flags"]["need_by_past"] == [{"id": "A002", "material": "Shoring", "need_by": "2026-04-27"}]
    assert L["flags"]["capacity_over"] == [] and L["flags"]["no_crew"] == []
    assert L["counts"] == {"in_window": 3, "critical": 2, "critical_ids": ["A002", "A003"],
                           "over_flags": 0, "need_by_past": 1, "no_crew": 0}

    c0 = L["constraints"][0]
    assert (c0["id"], c0["stated_constraint_date"], c0["computed_early_finish"], c0["breached"], c0["contractual"]) == (
        "MS1", "2026-06-30", "2026-06-01", False, True)
    titles = [f["title"] for f in d["findings"]]
    assert "A002: material need-by 2026-04-27 is before the data date" in titles
    assert not any("over capacity" in t for t in titles)
