"""Edge-case packs for buyer.quote-levelling (section F, fixture variety). Synthetic, fictional names only.

Every pack in fixtures/variants/*.json runs through the Engine in mock mode (no key, no model call).
The recorded sheet next to each pack (<name>.expected.txt) is the code's own output, written by
`GW_REGEN_VARIANTS=1 pytest <this file>`; it is never typed by hand. Figures asserted below come from calc.py.
"""
import importlib.util
import json
import os
from decimal import Decimal as D
from pathlib import Path

import pytest

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
VARIANTS = HERE / "fixtures" / "variants"
TID = "buyer.quote-levelling"
_spec = importlib.util.spec_from_file_location("buyer_ql_calc_variants", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)
NAMES = sorted(p.stem for p in VARIANTS.glob("*.json"))


def pack(name):
    return json.loads((VARIANTS / f"{name}.json").read_text())


@pytest.fixture
def eng(tmp_path):
    tools = {k: v for k, v in discover().items() if k == TID}
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)


def run(eng, name):
    rid = eng.start(TID, pack(name))
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    sheet = next(s for s in d["steps"] if s["step_id"] == "output")["result"]["sheet"]
    return d, sheet, [(f["severity"], f["title"]) for f in d["findings"]]


def row(res, quoter):
    return next(r for r in res["rows"] if r["quoter"] == quoter)


def test_there_are_five_variant_packs():
    assert len(NAMES) == 5


@pytest.mark.parametrize("name", NAMES)
def test_recorded_sheet_matches_code_output(eng, name):
    _, sheet, f = run(eng, name)
    path = VARIANTS / f"{name}.expected.txt"
    if os.environ.get("GW_REGEN_VARIANTS") == "1":
        path.write_text(sheet)
    assert sheet == path.read_text()
    # no draft in these runs quotes a figure the code did not produce
    assert not [t for _, t in f if "did not produce" in t]


def test_single_bidder_uses_allowance_then_stays_unranked_on_the_unpriced_gap(eng):
    name = "single-bidder-allowance-and-unpriced-gap"
    res = calc.level(pack(name))
    r = row(res, "Dachwerk Test")
    assert r["original"] == D("32800.00") and r["adjusted"] is None
    assert [(p["item"], p["amount"], p["source"]) for p in r["plugs"]] == [("RF-02", D("3000.00"), "buyer allowance")]
    assert r["unresolved"] == [{"quoter": "Dachwerk Test", "item": "RF-03", "status": "silent"}]
    assert res["ranking"] == [] and calc.summary_lines(res)[0].startswith("No quote can be ranked")
    _, _, f = run(eng, name)
    assert ("high", "Unpriced gap: Dachwerk Test RF-03") in f
    assert ("medium", "Dachwerk Test excluded on RF-02") in f


def test_tie_keeps_listed_order_for_the_plug_source_and_name_order_for_the_ranking(eng):
    name = "tie-on-adjusted-total"
    res = calc.level(pack(name))
    assert row(res, "Aldersgate")["adjusted"] == row(res, "Cobalt")["adjusted"] == D("38000.00")
    # rank tie: same adjusted and original total, so the quoter name decides (Aldersgate before Cobalt)
    assert [(r["rank"], r["quoter"]) for r in res["ranking"]] == [
        (1, "Brightline"), (2, "Aldersgate"), (3, "Cobalt"), (4, "Delta Roofing")]
    # plug tie: Aldersgate and Cobalt both included RF-02 at 2,500.00; the first-listed quoter is cited
    (plug,) = row(res, "Delta Roofing")["plugs"]
    assert (plug["amount"], plug["source"], plug["kind"]) == (D("2500.00"), "Aldersgate", "silent")
    assert row(res, "Delta Roofing")["adjusted"] == D("41300.00")
    _, _, f = run(eng, name)
    assert f == [("medium", "Delta Roofing silent on RF-02")]  # a tie raises no finding of its own


def test_every_quote_has_a_gap_and_nobody_is_ranked(eng):
    name = "all-quotes-unpriced-gap"
    res = calc.level(pack(name))
    assert res["ranking"] == [] and [r["adjusted"] for r in res["rows"]] == [None, None]
    assert [r["quoter"] for r in res["cover_ranking"]] == ["Brightline", "Aldersgate"]
    assert (row(res, "Aldersgate")["original"], row(res, "Brightline")["original"]) == (D("35500.00"), D("33500.00"))
    d, sheet, f = run(eng, name)
    assert "No quote can be ranked" in sheet and "UNPRICED GAP" in sheet
    assert sorted(f) == [("high", "Unpriced gap: Aldersgate RF-02"), ("high", "Unpriced gap: Brightline RF-02")]
    assert d["signoffs"][0]["shows"]["provisional_ranking"] == []


def test_alternative_and_provisional_sum_stay_outside_and_only_open_clarifications_count(eng):
    name = "provisional-sum-alternative-and-open-clarification"
    data = pack(name)
    res = calc.level(data)
    assert [(a["quoter"], a["item"], a["status"], a["amount"]) for a in res["alternatives"]] == [
        ("Aldersgate", "RF-01", "alternative", D("29200.00")), ("Brightline", "RF-02", "provisional", D("1500.00"))]
    for r in res["rows"]:
        assert r["adjusted"] == r["original"] and r["plugs"] == []
    assert (row(res, "Aldersgate")["adjusted"], row(res, "Brightline")["adjusted"]) == (D("38000.00"), D("36400.00"))
    chk = calc.check_levelling(res, data)
    assert chk["ok"] and chk["alternatives_inside"] == []
    assert [p["quoter"] for p in chk["provisional"]] == ["Brightline"]  # the closed clarification is ignored
    _, sheet, f = run(eng, name)
    assert "29,200.00 (alternative)" in sheet and "1,500.00 (provisional)" in sheet
    assert ("info", "Alternatives are still outside the comparison") in f
    assert ("medium", "Brightline: open clarification, ranking provisional") in f
    assert not [t for _, t in f if t.startswith("Aldersgate:")]
    assert not [x for x in f if x[0] == "high"]


def test_missing_rows_footing_error_shortfall_comma_amounts_and_oversupply(eng):
    name = "missing-rows-footing-error-and-thousands-commas"
    res = calc.level(pack(name))
    assert res["issues"] == ["Brightline RF-01: quoted amount 29,000.00 does not foot to qty x rate 28,880.00"]
    # amounts with thousands commas are read; the quoted (not recomputed) amount is kept in the original total
    assert row(res, "Aldersgate")["original"] == D("34500.00") and row(res, "Brightline")["original"] == D("35000.00")
    # Aldersgate has no RF-03 row at all: a missing row is a silence, plugged at the lowest included amount
    (p,) = row(res, "Aldersgate")["plugs"]
    assert (p["item"], p["kind"], p["amount"], p["source"]) == ("RF-03", "silent", D("3100.00"), "Brightline")
    # Brightline quoted 760 of 800 m2: 40 m2 at its own rate 38.00
    (s,) = row(res, "Brightline")["plugs"]
    assert (s["kind"], s["qty_gap"], s["amount"]) == ("shortfall", D("40"), D("1520.00"))
    # Cobalt quoted 900 of 800 m2: more than scope is not a gap, no plug for RF-01
    assert [x["item"] for x in row(res, "Cobalt")["plugs"]] == ["RF-03"]
    assert [(r["quoter"], r["adjusted"]) for r in res["ranking"]] == [
        ("Brightline", D("36520.00")), ("Aldersgate", D("37600.00")), ("Cobalt", D("41200.00"))]
    _, _, f = run(eng, name)
    assert ("low", "Quoted amount does not foot") in f
    assert ("low", "Brightline quoted short on RF-01") in f
    assert ("medium", "Ranking changes after levelling") in f
    assert not [t for _, t in f if t.startswith("Cobalt quoted short")]
