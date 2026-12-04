"""lib/checks.py against the JS engine: same inputs (exported from checks.js + cpm.js on main), same outputs."""
import pytest

from lib import checks
from lib._golden import encode, load, real_cpm_run, real_longest_path, revive_model, same

CASES = load()["checks"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"][:60] for c in CASES])
def test_propose_compute_build_match_js(case):
    m, res = revive_model(case["model"], case.get("cal")), case["res"]
    ctx, p = case["ctx"], case["params"]
    assert real_longest_path(res) == case["longest"]
    assert same(encode(checks.propose(m, res, ctx)), case["expected"]["propose"]) is None
    M = checks.compute(m, res, p, ctx)
    if "cpt" in case:
        # critical path test: real lib.cpm.run, compared to the JS-recorded delay run and check output
        got = checks.critical_path_test(m, res, p, {})
        M.append(got)
        assert same(encode(got), case["cpt"]["expected"]) is None
        r2 = case["cpt"]["delay_run"]
        if r2 is not None:
            live = real_cpm_run(m, {"delay": {real_longest_path(res)[0]: p.get("cpt_days") or 200}})
            assert live.get("error") == r2.get("error") and live["fin"] == r2["fin"]
    assert same(encode(M), case["expected"]["compute"]) is None
    assert same(encode(checks.build(m, res, M, p, ctx)), case["expected"]["build"]) is None


def test_js_test_assertions_from_run_js():
    """The assertions of test/run.js 'checks: ...' cases, on the same synthetic model."""
    case = CASES[0]
    m, res = revive_model(case["model"]), case["res"]
    M = checks.compute(m, res, {}, {"keyDates": []})
    g = lambda i: next(x for x in M if x["id"] == i)
    assert g("leads")["count"] == 1 and g("lags")["count"] == 1
    assert g("rel_types")["value"] < 90
    assert g("hard_constraints")["count"] == 1 and g("high_duration")["count"] == 1
    assert "D" in g("logic_missing")["detail"]["noSucc"] or "E" in g("logic_missing")["detail"]["noSucc"]
    M.append({"id": "critical_path_test", "code": "x", "status": "pass", "value": 1, "unit": "wd", "params": {}, "text": ""})
    out = checks.build(m, res, M, {}, {})
    assert len(out["kpis"]) > 10 and len(out["tables"]) > 3
    assert all(k["labelCode"] == "kpi." + k["id"] for k in out["kpis"])


def test_critical_path_test_passes_on_connected_path():
    case = CASES[1]
    m, res = revive_model(case["model"], case.get("cal")), case["res"]
    assert checks.critical_path_test(m, res, {"cpt_days": 50}, {})["status"] == "pass"


def test_critical_path_test_reports_a_run_error():
    """A loop in the model: real lib.cpm.run returns loop_in_logic, and the check reports it."""
    case = CASES[1]
    m = revive_model(case["model"], case.get("cal"))
    # A <-> B
    a, b = m["acts"][0], m["acts"][1]
    m["rels"] = [{"from": 0, "to": 1, "type": "FS", "lag": 0}, {"from": 1, "to": 0, "type": "FS", "lag": 0}]
    a["preds"], a["succs"] = [{"from": 1, "to": 0, "type": "FS", "lag": 0}], [{"from": 0, "to": 1, "type": "FS", "lag": 0}]
    b["preds"], b["succs"] = [{"from": 0, "to": 1, "type": "FS", "lag": 0}], [{"from": 1, "to": 0, "type": "FS", "lag": 0}]
    res = real_cpm_run(m, {})
    # if run itself already errors, the check should still surface it; otherwise feed the looped model through the check
    if res.get("error"):
        # critical_path_test calls run again with a delay; the loop is still there
        out = checks.critical_path_test(m, {**res, "n": 2, "n0": 2, "off": [0, 0], "loe": [0, 0], "ef": [0, 0], "drv": [-1, -1], "start": 0, "fin": 0}, {"cpt_days": 50}, {})
        # run with delay will also error; if longest_path can't run on an error dict, construct a dummy res
    # Use a successful-shape res so the check reaches run(), which then hits the loop
    dummy = {"n": 2, "n0": 2, "off": [0, 0], "loe": [0, 0], "ef": [m["dataDate"] + 3, m["dataDate"] + 6], "drv": [-1, 0], "start": m["dataDate"], "fin": m["dataDate"] + 6}
    out = checks.critical_path_test(m, dummy, {"cpt_days": 50}, {})
    assert out["status"] == "fail" and out["text"] == "The test could not run: loop_in_logic"
