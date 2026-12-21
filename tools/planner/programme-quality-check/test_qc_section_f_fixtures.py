"""Section F fixture variety: each QC rule firing and not firing, through the tool path, mock mode only.

CSV and XER pairs under fixtures/section-f/. Threshold boundary cases use the fire fixture with an override.
"""
from pathlib import Path

import pytest

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "section-f"
TID = "planner.programme-quality-check"

# stem, format, rule id, expected status, expected value, expected ids (None to skip), thresholds
CASES = [
    ("merge-hotspot-fire", "csv", "merge_hotspot", "fail", 1, ["A004"], None),
    ("merge-hotspot-fire", "xer", "merge_hotspot", "fail", 1, ["A004"], None),
    ("merge-hotspot-pass", "csv", "merge_hotspot", "pass", 0, [], None),
    ("merge-hotspot-pass", "xer", "merge_hotspot", "pass", 0, [], None),
    ("merge-hotspot-fire", "csv", "merge_hotspot", "fail", 1, ["A004"], {"thr_merge_preds": 3}),
    ("merge-hotspot-fire", "csv", "merge_hotspot", "pass", 0, [], {"thr_merge_preds": 4}),
    ("sf-links-fire", "csv", "sf_links", "fail", 1, ["A001→A002"], None),
    ("sf-links-fire", "xer", "sf_links", "fail", 1, ["A001→A002"], None),
    ("sf-links-pass", "csv", "sf_links", "pass", 0, [], None),
    ("sf-links-pass", "xer", "sf_links", "pass", 0, [], None),
    ("sf-links-fire", "csv", "sf_links", "fail", 1, ["A001→A002"], {"thr_sf": 0}),
    ("sf-links-fire", "csv", "sf_links", "pass", 1, ["A001→A002"], {"thr_sf": 1}),
    ("redundant-links-fire", "csv", "redundant_links", "fail", 1, ["A001→A003"], None),
    ("redundant-links-fire", "xer", "redundant_links", "fail", 1, ["A001→A003"], None),
    ("redundant-links-pass", "csv", "redundant_links", "pass", 0, [], None),
    ("redundant-links-pass", "xer", "redundant_links", "pass", 0, [], None),
    ("redundant-links-fire", "csv", "redundant_links", "fail", 1, ["A001→A003"], {"thr_redundant": 0}),
    ("redundant-links-fire", "csv", "redundant_links", "pass", 1, ["A001→A003"], {"thr_redundant": 1}),
]


def run_tool(tmp_path, stem, fmt, thresholds=None):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    key = "csv_text" if fmt == "csv" else "xer_text"
    inp = {key: (FIX / f"{stem}.{fmt}").read_text(), "key_date": "2026-06-30"}
    if thresholds:
        inp["thresholds"] = thresholds
    rid = eng.start(TID, inp)
    assert eng.execute(rid)["status"] == "waiting"
    eng.resume(rid, "Confirm thresholds")
    d = eng.detail(rid)
    calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    return d, calc


@pytest.mark.parametrize("stem,fmt,rule,status,value,ids,thresholds", CASES,
                         ids=[f"{s}-{f}-{r}-{st}-{t or 'default'}" for s, f, r, st, *_, t in CASES])
def test_qc_section_f_fixture_through_the_tool(tmp_path, stem, fmt, rule, status, value, ids, thresholds):
    d, calc = run_tool(tmp_path, stem, fmt, thresholds)
    by = {c["id"]: c for c in calc["rule_checks"]}
    c = by[rule]
    assert (c["status"], c["value"]) == (status, value)
    if ids is not None:
        assert c["ids"] == ids
    titles = [f["title"] for f in d["findings"] if f["title"].startswith("Rule failed")]
    if status == "fail":
        assert any(t.endswith(c["title"]) for t in titles)
    else:
        assert not any(t.endswith(c["title"]) for t in titles)
