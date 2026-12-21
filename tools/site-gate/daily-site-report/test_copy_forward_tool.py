"""Daily site report in demo (mock) mode: the copy-forward flags reach the run's findings."""
import copy
import sys
from pathlib import Path

import pytest
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load  # noqa: E402

calc = load("daily-site-report", "calc.py", "sg_daily_calc")
TID = "site-gate.daily-site-report"


@pytest.fixture
def eng(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


def _titles(eng, **inp):
    rid = eng.start(TID, inp)
    eng.execute(rid)
    return eng.detail(rid)["findings"]


def test_demo_run_has_no_copy_forward_finding(eng):
    assert not [f for f in _titles(eng) if "copied forward" in f["detail"] or "identical to yesterday" in f["title"]]


def test_stale_note_and_previous_report_become_findings(eng):
    ex = copy.deepcopy(calc.load_notes())
    ex["notes"][0]["sent"] = "2027-06-15 16:40"
    prev = {"work_date": "2027-06-15", "labour": [{"party": "Al-Nahr Civil LLC", "trade": "Miners", "people": 6, "hours_each": "8"}]}
    f = _titles(eng, extracted=ex, previous_report=prev)
    stale = next(x for x in f if x["title"].startswith("N-D16-01: crews taken from a note sent on"))
    assert stale["severity"] == "high" and "yesterday's crews are not copied forward" in stale["detail"]
    same = next(x for x in f if "crews identical to yesterday's report" in x["title"])
    assert same["severity"] == "medium" and "Miners" in same["title"]
