"""Section F findings rule for three-week-look-ahead, computed in code, no model figures.

lookahead.start_soon_unstarted_predecessor: a window activity starts within thr_start_soon_days (default 14) of the data date
while a finish-to-start predecessor has not started. The demo (Northgate, fictional) has none; the positive cases mutate it.
"""
import copy
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).parent
_s = importlib.util.spec_from_file_location("planner_lookahead_calc_rules_f", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())


def run(net=None, thresholds=None):
    net = net or DEMO["network"]
    rows = calc.recompute(net)
    L = calc.build_lookahead(rows, DEMO["data_date"], 3, 4, DEMO["key_date"])
    out = calc.rule_checks(L["activities"], rows, net["relationships"], DEMO["data_date"], thresholds)
    return out, out["checks"][0], L


def a006_not_started():
    n = copy.deepcopy(DEMO["network"])
    for a in n["activities"]:
        if a["id"] == "A006":
            a.update(status="ns", rem=a["dur"])
            a.pop("as", None), a.pop("af", None)
    return n


def test_demo_has_no_hit_at_the_default():
    out, c, L = run()
    assert (c["status"], c["value"], c["ids"], c["limit"], c["severity"], c["rule"]) == \
        ("pass", 0, [], 14, "medium", "lookahead.start_soon_unstarted_predecessor")
    assert out["thresholds"] == {"thr_start_soon_days": 14}
    assert [r["id"] for r in L["activities"]] == ["A005", "A008", "A007", "A009", "A010"]     # the existing demo selection is unchanged


def test_demo_boundary_with_the_threshold():
    # A010 starts 2026-05-21, 20 calendar days after the data date, after A007, A008 and A009 which have not started
    _, c, _ = run(thresholds={"thr_start_soon_days": 20})
    assert (c["status"], c["ids"]) == ("fail", ["A010"])
    assert [(h["predecessor"], h["predecessor_remaining_wd"]) for h in c["hits"]] == [("A007", 6), ("A008", 4), ("A009", 5)]
    assert run(thresholds={"thr_start_soon_days": 19})[1]["status"] == "pass"


def test_positive_when_a_predecessor_has_not_started():
    _, c, _ = run(a006_not_started())
    assert (c["status"], c["value"], c["ids"]) == ("fail", 2, ["A008", "A009"])
    assert "A008 starts 2026-05-14 after A006 (8 wd to do)" in c["text"]
    assert "A009 starts 2026-05-14 after A006 (8 wd to do)" in c["text"]


def test_negative_when_the_predecessor_is_in_progress_or_complete():
    n = a006_not_started()
    for a in n["activities"]:
        if a["id"] == "A006":
            a.update(status="ip", rem=3, **{"as": "2026-04-30"})
    assert run(n)[1]["status"] == "pass"
    assert run()[1]["status"] == "pass"            # complete in the demo


def test_negative_when_the_successor_starts_later_than_the_limit_and_for_non_fs_links():
    assert run(a006_not_started(), {"thr_start_soon_days": 12})[1]["status"] == "pass"       # A008 starts 13 days out
    n = a006_not_started()
    for r in n["relationships"]:
        if r["from"] == "A006" and r["to"] == "A008":
            r["type"] = "SS"
    assert run(n)[1]["ids"] == ["A009"]                                                       # an SS link is not this rule


def test_text_and_note_are_labelled():
    out, c, _ = run(a006_not_started())
    assert "2 activities start within 14 calendar days" in c["text"]
    assert "researched summary" in out["note"] and "paid DCMA manual was not bought" in out["note"]


def make(tmp_path):
    import pathlib
    from engine.registry import prompt_loader_for
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE)))


def test_engine_demo_raises_no_rule_finding_and_shows_the_rule(tmp_path):
    eng = make(tmp_path)
    rid = eng.start("planner.three-week-look-ahead")
    eng.execute(rid)
    eng.resume(rid, "Confirm assignments")
    d = eng.detail(rid)
    assert not [f for f in d["findings"] if f["title"].startswith("Rule failed")]
    shows = d["signoffs"][-1]["shows"]
    assert [c["id"] for c in shows["review_rules"]] == ["start_soon_unstarted_predecessor"] and shows["review_rules"][0]["status"] == "pass"
    assert "researched summary" in shows["review_rules_note"]


def test_engine_raises_a_medium_finding_when_the_rule_fails(tmp_path):
    eng = make(tmp_path)
    rid = eng.start("planner.three-week-look-ahead", {"thresholds": {"thr_start_soon_days": 20}})
    eng.execute(rid)
    eng.resume(rid, "Confirm assignments")
    f = [x for x in eng.detail(rid)["findings"] if x["title"].startswith("Rule failed")]
    assert [(x["severity"], x["title"]) for x in f] == [("medium", "Rule failed: Starts soon, predecessor not started")]
    assert "A010 starts 2026-05-21" in f[0]["detail"]
