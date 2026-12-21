"""Section F fixture variety: start-soon rule firing and not firing, through the tool path, mock mode only.

JSON packs under fixtures/section-f/. The fire pack is also the 14-day threshold boundary (fails at 14, passes at 13).
"""
import importlib.util
import json
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "section-f"
TID = "planner.three-week-look-ahead"

_s = importlib.util.spec_from_file_location("planner_lookahead_calc_section_f", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

# file, expected status, expected value, expected ids, thresholds
CASES = [
    ("start-soon-fire.json", "fail", 1, ["A003"], None),
    ("start-soon-pass.json", "pass", 0, [], None),
    ("start-soon-fire.json", "fail", 1, ["A003"], {"thr_start_soon_days": 14}),
    ("start-soon-fire.json", "pass", 0, [], {"thr_start_soon_days": 13}),
]


def load_input(name, thresholds=None):
    pack = json.loads((FIX / name).read_text())
    net = pack["network"]
    rows = calc.recompute(net)
    inp = {"network": net, "activities": rows, "data_date": pack["data_date"],
           "lookahead_weeks": pack["lookahead_weeks"], "key_date": pack["key_date"],
           "capacity_crew_days_per_week": pack["capacity_crew_days_per_week"]}
    if thresholds:
        inp["thresholds"] = thresholds
    return inp


def run_tool(tmp_path, name, thresholds=None):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, load_input(name, thresholds))
    assert eng.execute(rid)["status"] == "waiting"
    eng.resume(rid, "Confirm assignments")
    d = eng.detail(rid)
    calc_res = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    return d, calc_res


@pytest.mark.parametrize("name,status,value,ids,thresholds", CASES,
                         ids=[f"{n}-{st}-{t or 'default'}" for n, st, *_, t in CASES])
def test_lookahead_section_f_fixture_through_the_tool(tmp_path, name, status, value, ids, thresholds):
    d, L = run_tool(tmp_path, name, thresholds)
    c = L["rule_checks"]["checks"][0]
    assert c["rule"] == "lookahead.start_soon_unstarted_predecessor"
    assert (c["status"], c["value"]) == (status, value)
    if ids is not None:
        assert c["ids"] == ids
    titles = [f["title"] for f in d["findings"] if f["title"].startswith("Rule failed")]
    if status == "fail":
        assert "Rule failed: Starts soon, predecessor not started" in titles
        assert "A003 starts 2026-05-15 after A002" in c["text"]
    else:
        assert "Rule failed: Starts soon, predecessor not started" not in titles
