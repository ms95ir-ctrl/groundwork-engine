"""Section F findings rules for programme-quality-check: merge hotspots, start-to-finish links, redundant links.

Each rule is computed in code from the activities and relationships; no model figure is used. They are reported
separately from the spec's 10 checks and never change the 'N of 10' headline. Demo values: the Northgate network.
"""
import importlib.util
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
_s = importlib.util.spec_from_file_location("planner_qc_calc_rules_f", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

CSV = HERE / "fixtures" / "northgate-submitted-quality.csv"
XER = HERE / "fixtures" / "northgate-submitted-quality.xer"
TID = "planner.programme-quality-check"


def fs(a, b, lag=0, typ="FS"):
    return {"from": a, "to": b, "type": typ, "lag": lag}


def acts(*ids, **status):
    return [{"id": i, "name": i, "dur": 1, "status": status.get(i, "ns")} for i in ids]


def by_id(res):
    return {c["id"]: c for c in res["rule_checks"]}


# ---- merge hotspots -------------------------------------------------------------------------------------
def test_merge_hotspot_positive_counts_distinct_predecessors():
    r = calc.merge_hotspots(acts("A", "B", "C", "D"), [fs("A", "D"), fs("B", "D"), fs("C", "D")], 3)
    assert (r["status"], r["value"], r["ids"], r["severity"], r["rule"]) == ("fail", 1, ["D"], "low", "qc.merge_hotspot")
    assert "D (3)" in r["text"]


def test_merge_hotspot_negative_two_predecessors_and_duplicate_links():
    r = calc.merge_hotspots(acts("A", "B", "D"), [fs("A", "D"), fs("B", "D"), fs("B", "D", 0, "SS")], 3)
    assert (r["status"], r["value"], r["ids"]) == ("pass", 0, [])      # B counts once: two distinct predecessors


def test_merge_hotspot_ignores_completed_activities_and_follows_the_threshold():
    rels = [fs("A", "D"), fs("B", "D"), fs("C", "D")]
    assert calc.merge_hotspots(acts("A", "B", "C", "D", D="cp"), rels, 3)["status"] == "pass"
    assert calc.merge_hotspots(acts("A", "B", "C", "D"), rels, 4)["status"] == "pass"
    assert calc.merge_hotspots(acts("A", "B", "C", "D"), rels, 2)["ids"] == ["D"]


# ---- start-to-finish links ------------------------------------------------------------------------------
def test_sf_links_positive():
    r = calc.sf_links([fs("A", "B"), fs("A", "C", 2, "SF")], 0)
    assert (r["status"], r["value"], r["ids"], r["severity"]) == ("fail", 1, ["A→C"], "medium")
    assert "A SF+2 C" in r["text"]


def test_sf_links_negative_and_threshold():
    assert calc.sf_links([fs("A", "B"), fs("A", "C", 0, "SS")], 0)["status"] == "pass"
    assert calc.sf_links([fs("A", "C", 0, "SF")], 1)["status"] == "pass"       # one allowed by the limit


# ---- redundant links ------------------------------------------------------------------------------------
A4 = acts("A", "B", "C", "D")


def test_redundant_link_positive_via_intermediate_activity():
    r = calc.redundant_links(A4, [fs("A", "B"), fs("B", "C"), fs("A", "C")], 0)
    assert (r["status"], r["value"], r["ids"], r["severity"]) == ("fail", 1, ["A→C"], "low")


def test_redundant_link_with_lag_needs_the_chain_to_carry_at_least_that_lag():
    assert calc.redundant_links(A4, [fs("A", "B"), fs("B", "C"), fs("A", "C", 2)], 0)["status"] == "pass"   # direct lag 2 is not implied
    assert calc.redundant_links(A4, [fs("A", "B", 3), fs("B", "C"), fs("A", "C", 2)], 0)["status"] == "fail"


def test_redundant_link_negative_other_types_and_parallel_links():
    assert calc.redundant_links(A4, [fs("A", "B"), fs("B", "C", 0, "SS"), fs("A", "C")], 0)["status"] == "pass"
    assert calc.redundant_links(A4, [fs("A", "C"), fs("A", "C", 0, "SS")], 0)["status"] == "pass"
    assert calc.redundant_links(A4, [fs("A", "B"), fs("C", "D")], 0)["status"] == "pass"


def test_redundant_link_threshold():
    rels = [fs("A", "B"), fs("B", "C"), fs("A", "C")]
    assert calc.redundant_links(A4, rels, 1)["status"] == "pass"


# ---- demo values, headline unchanged --------------------------------------------------------------------
@pytest.mark.parametrize("path", [CSV, XER], ids=["csv", "xer"])
def test_demo_values_and_headline_unchanged(path):
    r = calc.run_input(path=path)
    assert r["headline"] == "9 of 10 checks failed. Recommend: return."
    assert (r["recomputed_finish"], r["margin_calendar_days"]) == ("2026-07-29", -61)
    assert len(r["checks"]) == 10 and r["failed"] == 9
    rc = by_id(r)
    assert list(rc) == ["merge_hotspot", "sf_links", "redundant_links"]
    assert (rc["merge_hotspot"]["status"], rc["merge_hotspot"]["ids"]) == ("fail", ["A010"])
    assert "A010 (3)" in rc["merge_hotspot"]["text"]
    assert (rc["sf_links"]["status"], rc["sf_links"]["value"]) == ("pass", 0)
    assert (rc["redundant_links"]["status"], rc["redundant_links"]["value"]) == ("pass", 0)
    assert r["rule_failed"] == 1
    assert [c["id"] for c in r["extra_checks"]] == ["invalid_dates", "cpli"]         # earlier extras untouched


def test_rules_note_labels_the_sources():
    n = calc.run_input(path=CSV)["rules_note"]
    assert "researched summary" in n and "paid DCMA manual was not bought" in n and "not part of the DCMA 14-point list" in n


def test_thresholds_are_inputs_with_defaults():
    assert {k: calc.DEFAULT_THRESHOLDS[k] for k in ("thr_merge_preds", "thr_sf", "thr_redundant")} == \
        {"thr_merge_preds": 3, "thr_sf": 0, "thr_redundant": 0}
    r = calc.run_input(path=CSV, thresholds={"thr_merge_preds": 4})
    assert by_id(r)["merge_hotspot"]["status"] == "pass" and r["thresholds"]["thr_merge_preds"] == 4
    assert r["headline"] == "9 of 10 checks failed. Recommend: return."


def test_no_rule_reads_a_model_figure():
    import inspect
    src = inspect.getsource(calc.merge_hotspots) + inspect.getsource(calc.sf_links) + inspect.getsource(calc.redundant_links)
    assert "llm" not in src.lower()


# ---- through the engine ---------------------------------------------------------------------------------
def test_engine_raises_low_finding_for_the_demo_hotspot(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, {})
    eng.execute(rid)
    eng.resume(rid, "Confirm thresholds")
    f = [x for x in eng.detail(rid)["findings"] if x["title"].startswith("Rule failed")]
    assert [(x["severity"], x["title"]) for x in f] == [("low", "Rule failed: Merge hotspots")]
    assert "A010 (3)" in f[0]["detail"] and "not counted in the headline" in f[0]["detail"]
    so = next(x for x in eng.detail(rid)["signoffs"] if x["step_id"] == "signoff")["shows"]
    assert [c["id"] for c in so["findings_rules_separate_from_the_10"]] == ["merge_hotspot", "sf_links", "redundant_links"]
    assert so["headline"] == "9 of 10 checks failed. Recommend: return."
