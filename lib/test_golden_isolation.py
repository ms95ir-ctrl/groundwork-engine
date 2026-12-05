"""revive_model must not hand out the shared golden fixture itself.

Found by the T1 random-order runs (pytest-randomly): lib/test_checks.py::test_critical_path_test_reports_a_run_error
rewrites m["rels"] and the preds/succs of the revived model in place. revive_model returned the module-level CASES
dict, so whichever test ran later on the same case saw a looped model (critical_path_test -> loop_in_logic) and
failed, depending on test order. These tests check the contract directly, in a fixed order."""
from lib import checks
from lib._golden import load, revive_model


def test_revive_model_returns_a_copy_that_can_be_mutated_without_touching_the_fixture():
    case = load()["checks"][1]
    before_rels = [dict(r) for r in case["model"]["rels"]]
    m = revive_model(case["model"], case.get("cal"))
    assert m is not case["model"] and m["acts"][0] is not case["model"]["acts"][0]
    m["rels"] = [{"from": 0, "to": 1, "type": "FS", "lag": 0}, {"from": 1, "to": 0, "type": "FS", "lag": 0}]
    m["acts"][0]["preds"] = [{"from": 1, "to": 0, "type": "FS", "lag": 0}]
    assert case["model"]["rels"] == before_rels
    assert case["model"]["acts"][0].get("preds") != m["acts"][0]["preds"]


def test_a_looped_model_in_one_test_does_not_break_the_next_revive_of_the_same_case():
    """The failing order, made deterministic: loop the model first, then run the check on a fresh revive."""
    cases = load()["checks"]
    case = cases[1]
    m = revive_model(case["model"], case.get("cal"))
    m["rels"] = [{"from": 0, "to": 1, "type": "FS", "lag": 0}, {"from": 1, "to": 0, "type": "FS", "lag": 0}]
    m["acts"][0]["preds"], m["acts"][0]["succs"] = [{"from": 1, "to": 0, "type": "FS", "lag": 0}], [{"from": 0, "to": 1, "type": "FS", "lag": 0}]
    m["acts"][1]["preds"], m["acts"][1]["succs"] = [{"from": 0, "to": 1, "type": "FS", "lag": 0}], [{"from": 1, "to": 0, "type": "FS", "lag": 0}]
    fresh = revive_model(case["model"], case.get("cal"))
    assert checks.critical_path_test(fresh, case["res"], {"cpt_days": 50}, {})["status"] == "pass"
