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
    # own data used: the project's name or its own activity ids appear in the results (a demo fallback shows neither)
    txt = _text(d)
    marks = [f["project"]["name"]] + [a["id"] for a in f["activities"]] + \
            [a["name"].replace(",", "") for a in f["activities"] if len(a["name"]) > 15] + \
            [q_[0] for q_ in inputs.QUOTES[pid][3]] + [inputs.POS[pid][1]] + \
            [c["title"] for c in f.get("changes", [])] + [c["title"].lower() for c in f.get("changes", [])] + \
            [a["name"] for a in f["activities"] if len(a["name"]) > 15] + [e[1] for e in inputs.EVENTS[pid]]  # own quoters, supplier, changes, events
    assert any(m in txt for m in marks), "project data not used (demo fallback?)"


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


def _titles(d):
    return [f["title"] for f in d["findings"]]


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_valuation_finds_plants(runs, pid):
    t = _titles(_run(runs, pid, "qs-office.monthly-valuation-check"))
    for p in inputs.plants(pid, "qs-office.monthly-valuation-check"):
        assert f"Claimed above measured: {p.get('act') or p['id_']}" in t, p


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_quantity_recon_finds_plants_only(runs, pid):
    d = _run(runs, pid, "qs-office.quantity-reconciliation")
    flagged = {f["title"].split(": ")[1].split()[0] for f in d["findings"] if f["title"].startswith("Surveyor decision needed")}
    assert flagged == {p["act"] for p in inputs.plants(pid, "qs-office.quantity-reconciliation")}


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_budget_finds_plants(runs, pid):
    d = _run(runs, pid, "qs-office.budget-against-forecast")
    desc = {r["package"]: r["description"] for r in json.loads(
        (HERE / pid / "inputs" / "qs-office.budget-against-forecast.json").read_text())["bundle"]["packages"]}
    over = {desc[t.split(": ")[1]] for t in _titles(d) if t.startswith("Commitment-based overrun")}
    div = {desc[t.split(": ")[1]] for t in _titles(d) if t.startswith("Forecast divergence")}
    for p in inputs.plants(pid, "qs-office.budget-against-forecast"):
        assert p["package"] in (over if p["kind"] == "overcommitted" else div), p


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_daily_report_finds_plants(runs, pid):
    t = _titles(_run(runs, pid, "site-gate.daily-site-report"))
    for p in inputs.plants(pid, "site-gate.daily-site-report"):
        assert p["expect"] in t, p


@pytest.mark.parametrize("tid", ["site-gate.labour-and-plant-records", "site-gate.weekly-progress-report"])
@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_weekly_site_tools_find_plants(runs, pid, tid):
    t = _titles(_run(runs, pid, tid))
    for p in inputs.plants(pid, tid):
        assert any(p["expect"] in x for x in t), p


@pytest.mark.parametrize("pid", inputs.PROJECTS)
def test_buyer_tools_find_plants(runs, pid):
    t = _titles(_run(runs, pid, "buyer.po-invoice-matching"))
    for p in inputs.plants(pid, "buyer.po-invoice-matching"):
        assert any(p["expect"] in x for x in t), p
    t = _titles(_run(runs, pid, "buyer.procurement-schedule"))
    for p in inputs.plants(pid, "buyer.procurement-schedule"):
        assert any(x.startswith(p["package"]) and x.endswith(p["expect"].split(": ", 1)[1]) for x in t), p
    t = _titles(_run(runs, pid, "buyer.quote-levelling"))
    for p in inputs.plants(pid, "buyer.quote-levelling"):
        assert any(x.startswith(p["quoter"]) and x.endswith(p["item"]) for x in t), p


@pytest.mark.parametrize("pid", inputs.PROJECTS)
@pytest.mark.parametrize("tid", ["contracts.change-register", "contracts.notice-deadline-tracking", "contracts.delay-claim-build-up"])
def test_contracts_tools_find_plants(runs, pid, tid):
    t = _titles(_run(runs, pid, tid))
    ps = inputs.plants(pid, tid)
    assert ps, "every contracts tool has plants on every project"
    for p in ps:
        assert any(p["expect"] in x for x in t), p


@pytest.mark.parametrize("pid", inputs.PROJECTS)
@pytest.mark.parametrize("tid", ["meeting-room.minutes-action-tracker", "meeting-room.decision-trail", "meeting-room.handover-pack"])
def test_meeting_room_tools_find_plants(runs, pid, tid):
    d = _run(runs, pid, tid)
    t = _titles(d)
    assert not any("canned" in x for x in t), "the demo's canned answer was used on a project"
    ps = inputs.plants(pid, tid)
    assert ps
    for p in ps:
        assert any(p["expect"] in x for x in t), p
