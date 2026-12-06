"""R2: every tool runs on every project's own data (no demo fallback) and reports the planted problems.

Inputs come from projects/_build/inputs.py; the plants are declared there (PLANTS) and listed in PLANTED.md.
A plant a tool misses is a test failure, never a deleted line: mark it xfail with the reason instead.
"""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "_build"))
import inputs  # noqa: E402
import try_tool  # noqa: E402

CASES = [(p, t) for p in inputs.PROJECTS for t in inputs.BUILDERS]


@pytest.fixture(scope="module")
def runs():
    inputs.write_all()
    return {}


def _run(runs, pid, tid):
    if (pid, tid) not in runs:
        runs[(pid, tid)] = try_tool.run(pid, tid)
    return runs[(pid, tid)]


def _text(d) -> str:
    return json.dumps({"steps": [s.get("result") for s in d["steps"]], "findings": d["findings"]}, default=str)


@pytest.mark.parametrize("pid,tid", CASES)
def test_runs_on_project_data(runs, pid, tid):
    d = _run(runs, pid, tid)
    assert d["status"] == "done", d["status"]
    f = inputs.facts(pid)
    # own data used: the project's own activity ids appear in the results, the demo's do not
    assert any(a["id"] in _text(d) for a in f["activities"]), "project data not used (demo fallback?)"


def _check(d, check_id):
    for s in d["steps"]:
        r = s.get("result")
        if isinstance(r, dict) and "checks" in r:
            return next(c for c in r["checks"] if c["id"] == check_id)
    raise AssertionError("no checks in the result")


QC_CHECK = {"open_end": "open_ends", "no_pred": "logic_missing", "hard_constraint": "hard_constraints",
            "duration": "high_duration"}


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_programme_qc_finds_plants(runs, pid):
    d = _run(runs, pid, "planner.programme-quality-check")
    for p in inputs.plants(pid, "planner.programme-quality-check"):
        assert p["act"] in _check(d, QC_CHECK[p["kind"]])["ids"], p


MU_FINDING = {"out_of_sequence": "Out-of-sequence progress", "key_date_slip": "after the key date",
              "late_start": "Missing actual start"}


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_monthly_update_finds_plants(runs, pid):
    d = _run(runs, pid, "planner.monthly-update-review")
    for p in inputs.plants(pid, "planner.monthly-update-review"):
        hits = [f for f in d["findings"] if MU_FINDING[p["kind"]] in f["title"]]
        assert hits, p
        if p["kind"] != "key_date_slip":
            assert any(p["act"] in (f["title"] + f["detail"]) for f in hits), p


LA_FINDING = {"missing_material": "crew or material missing", "stale_date": "differs from the input schedule"}


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_look_ahead_finds_plants_and_no_false_alarms(runs, pid):
    d = _run(runs, pid, "planner.three-week-look-ahead")
    for p in inputs.plants(pid, "planner.three-week-look-ahead"):
        assert any(f["title"].startswith(p["act"]) and LA_FINDING[p["kind"]] in f["title"] for f in d["findings"]), p
    # the crews run at their planned level and started work has its material: no capacity or need-by alarms
    assert not [f for f in d["findings"] if "over capacity" in f["title"] or "need-by" in f["title"]]
