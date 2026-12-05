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


def sheet_of(eng, name):
    return run(eng, name)[1]


def row(res, quoter):
    return next(r for r in res["rows"] if r["quoter"] == quoter)


def test_there_are_nine_variant_packs():
    assert len(NAMES) == 9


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
    # B-L5: a clear ranking line, no empty trailing line
    sheet = calc.render_sheet(res)
    assert sheet.endswith("Ranking by adjusted total: none (every quote has an unpriced gap, so none is ranked).\n")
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
    # B-L4: the tie raises an info finding naming the tied quoters (it used to raise none; this assertion encoded that)
    assert f == [("medium", "Delta Roofing silent on RF-02"), ("info", "Tie on adjusted total: Aldersgate, Cobalt")]
    assert calc.ties(res) == [{"adjusted": D("38000.00"), "quoters": ["Aldersgate", "Cobalt"]}]
    assert "Tie on adjusted total 38,000.00: Aldersgate, Cobalt." in sheet_of(eng, name)


def test_every_quote_has_a_gap_and_nobody_is_ranked(eng):
    name = "all-quotes-unpriced-gap"
    res = calc.level(pack(name))
    assert res["ranking"] == [] and [r["adjusted"] for r in res["rows"]] == [None, None]
    assert [r["quoter"] for r in res["cover_ranking"]] == ["Brightline", "Aldersgate"]
    assert (row(res, "Aldersgate")["original"], row(res, "Brightline")["original"]) == (D("35500.00"), D("33500.00"))
    d, sheet, f = run(eng, name)
    # (was: "No quote can be ranked" in sheet; B-L5 replaced the empty ranking line and the repeated sentence by one clear line)
    assert "Ranking by adjusted total: none (every quote has an unpriced gap, so none is ranked)." in sheet and "UNPRICED GAP" in sheet
    assert sheet.endswith("so none is ranked).\n") and "\n\n\n" not in sheet and not sheet.endswith("\n\n")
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


def test_no_tie_no_finding_and_a_three_way_tie_names_all_three(eng):
    res = calc.level(pack("provisional-sum-alternative-and-open-clarification"))
    assert calc.ties(res) == []
    data = pack("tie-on-adjusted-total")
    data["quotes"] = [r for r in data["quotes"] if r["quoter"] != "Delta Roofing"]
    for r in data["quotes"]:
        if r["quoter"] == "Brightline":   # bring Brightline up to 38,000.00 as well
            r["amount"], r["rate"] = {"RF-01": ("30400.00", "38.00"), "RF-02": ("4100.00", "4100.00"), "RF-03": ("3500.00", "3500.00")}[r["item"]]
    res = calc.level(data)
    assert calc.ties(res) == [{"adjusted": D("38000.00"), "quoters": ["Aldersgate", "Brightline", "Cobalt"]}]


def test_long_quoter_names_keep_every_column_apart(eng):
    """B-L3: the name column is sized from the data, so a long name never runs into the Original column."""
    name = "long-quoter-names-keep-columns-apart"
    _, sheet, _ = run(eng, name)
    longest = "Aldersgate Roofing & Cladding Test Ltd"
    nw = len(longest) + 1  # name column = longest name + one space
    lines = sheet.splitlines()
    header = next(l for l in lines if l.startswith("Quoter"))
    assert header[:nw] == "Quoter".ljust(nw) and header[nw:].split() == ["Original", "RF-03", "plug", "Adjusted"]
    rows = {l[:nw].rstrip(): l[nw:].split() for l in lines if l[:nw].rstrip() in (longest, "Brightline Roofing")}
    assert rows == {longest: ["38,000.00", "0.00", "38,000.00"], "Brightline Roofing": ["33,300.00", "3,500.00", "36,800.00"]}
    # amounts end in the same columns on every row
    ends = {len(l) for l in lines if l[:nw].rstrip() in rows}
    assert len(ends) == 1
    # a name of 13 characters or fewer keeps the old width, so the original demo sheet is byte-identical
    demo = json.loads((HERE / "fixtures/demo.json").read_text())
    assert calc.render_sheet(calc.level(demo)) == (HERE / "fixtures/expected_output.txt").read_text()


def test_combined_lump_that_leaves_a_silent_item_is_plugged_and_loses_the_ranking(eng):
    """A combined lump that is said to include edge protection still leaves RF-02 silent, so rule 3 plugs it."""
    name = "combined-lump-leaves-a-silent-item"
    res = calc.level(pack(name))
    assert (row(res, "Linden Roofing")["original"], row(res, "Moor Fit")["original"]) == (D("37300.00"), D("37800.00"))
    (plug,) = row(res, "Linden Roofing")["plugs"]
    assert (plug["item"], plug["kind"], plug["amount"], plug["source"]) == ("RF-02", "silent", D("2500.00"), "Moor Fit")
    assert row(res, "Linden Roofing")["adjusted"] == D("39800.00")
    assert [(r["quoter"], r["adjusted"]) for r in res["ranking"]] == [
        ("Moor Fit", D("37800.00")), ("Linden Roofing", D("39800.00"))]
    # cheaper on the cover prices, dearer after the silent item is filled
    assert res["cover_ranking"][0]["quoter"] == "Linden Roofing"
    _, _, f = run(eng, name)
    assert ("medium", "Linden Roofing silent on RF-02") in f
    assert ("medium", "Ranking changes after levelling") in f


# ---- lump-sum rows and revised quote rows (CEO 07:24) --------------------------------------------------------------

LUMP = "lump-sum-rows-and-a-genuine-shortfall"
REVISED = "revised-quote-rows-keep-both-and-say-which-is-used"


def test_qty_one_lump_against_800_m2_levels_at_the_quoted_amount_not_25_million(eng):
    res = calc.level(pack(LUMP))
    k = row(res, "Kiefer")
    assert k["original"] == D("38100.00") and k["adjusted"] == D("38100.00") and k["plugs"] == []
    assert [(l["quoter"], l["item"], l["amount"]) for l in res["lumps"]] == [
        ("Kiefer", "RF-01", D("32000.00")), ("Larch", "RF-01", D("33500.00"))]
    d, sheet, f = run(eng, LUMP)
    assert "25,568,000.00" not in sheet and "25,602,500.00" not in sheet
    assert ("medium", "Kiefer lump sum on RF-01") in f and ("medium", "Larch lump sum on RF-01") in f
    detail = next(x["detail"] for x in d["findings"] if x["title"] == "Kiefer lump sum on RF-01")
    assert "Kiefer" in detail and "32,000.00" in detail and "Flat roof membrane" in detail
    assert "must confirm the lump covers the full scope quantity" in detail
    assert not [t for _, t in f if "short" in t.lower() and "Kiefer" in t]


def test_a_genuine_shortfall_still_plugs_next_to_lumps():
    res = calc.level(pack(LUMP))
    (plug,) = row(res, "Mallow")["plugs"]
    assert (plug["item"], plug["kind"], plug["qty_gap"], plug["amount"]) == ("RF-03", "shortfall", D("10"), D("900.00"))
    assert row(res, "Mallow")["adjusted"] == D("39000.00")
    assert [r["quoter"] for r in res["ranking"]] == ["Kiefer", "Mallow", "Larch"]


@pytest.mark.parametrize("unit", ["LS", "ls", " Lump ", "lump sum", "LUMP   SUM", "Pauschal", "PAUSCHAL "])
def test_every_lump_unit_spelling_is_a_lump_even_when_qty_is_not_one(unit):
    data = pack("tie-on-adjusted-total")
    for r in data["quotes"]:
        if r["quoter"] == "Aldersgate" and r["item"] == "RF-01":
            r.update(unit=unit, qty="750")   # would be a shortfall of 50 if it were read as a quantity
    res = calc.level(data)
    assert row(res, "Aldersgate")["plugs"] == []
    assert ("Aldersgate", "RF-01", D("32000.00")) in [(l["quoter"], l["item"], l["amount"]) for l in res["lumps"]]


def test_a_unit_that_is_not_a_lump_with_a_short_quantity_is_still_a_shortfall():
    data = pack("tie-on-adjusted-total")
    for r in data["quotes"]:
        if r["quoter"] == "Aldersgate" and r["item"] == "RF-01":
            r.update(unit="m2", qty="700", amount="28000.00")
    res = calc.level(data)
    assert res["lumps"] == []
    (plug,) = row(res, "Aldersgate")["plugs"]
    assert (plug["kind"], plug["amount"]) == ("shortfall", D("4000.00"))


def test_a_lump_with_no_amount_levels_at_qty_times_rate_and_the_checks_agree():
    data = pack(LUMP)
    for r in data["quotes"]:
        if r["quoter"] == "Kiefer" and r["item"] == "RF-01":
            del r["amount"]
    res = calc.level(data)
    assert row(res, "Kiefer")["original"] == D("38100.00") and row(res, "Kiefer")["adjusted"] == D("38100.00")
    c = calc.check_levelling(res, data)
    assert c["ok"] is True and c["alternatives_inside"] == []


def test_scope_items_measured_in_ls_are_not_lumps_unless_the_row_says_so():
    res = calc.level(pack("tie-on-adjusted-total"))
    assert res["lumps"] == []


def test_the_demo_has_no_lump_and_no_revision_so_its_sheet_is_unchanged():
    demo = json.loads((HERE / "fixtures/demo.json").read_text())
    res = calc.level(demo)
    assert res["lumps"] == [] and res["revisions"] == []
    assert calc.render_sheet(res) == (HERE / "fixtures/expected_output.txt").read_text()


def test_revised_rows_use_highest_revision_even_when_it_is_listed_first(eng):
    res = calc.level(pack(REVISED))
    v = next(x for x in res["revisions"] if (x["quoter"], x["item"]) == ("Oakley", "RF-01"))
    assert v["rule"] == "highest revision"
    assert (v["used"]["position"], v["used"]["amount"]) == (1, D("32000.00"))
    assert [(x["position"], x["amount"]) for x in v["superseded"]] == [(2, D("35200.00"))]
    assert row(res, "Oakley")["original"] == D("38100.00")   # 32,000.00 + 2,500.00 + 3,600.00, not 70,000-odd


def test_revised_rows_without_revision_use_the_latest_date_else_the_last_row_in_file_order():
    res = calc.level(pack(REVISED))
    by = {(x["quoter"], x["item"]): x for x in res["revisions"]}
    assert by[("Pine", "RF-03")]["rule"] == "latest date"
    assert (by[("Pine", "RF-03")]["used"]["position"], by[("Pine", "RF-03")]["used"]["amount"]) == (8, D("3400.00"))
    assert by[("Pine", "RF-02")]["rule"] == "last row in file order"
    assert (by[("Pine", "RF-02")]["used"]["position"], by[("Pine", "RF-02")]["used"]["amount"]) == (7, D("2300.00"))
    assert row(res, "Pine")["original"] == D("38500.00")


def test_revised_rows_stay_visible_in_the_sheet_and_raise_a_finding_saying_which_row_is_used(eng):
    d, sheet, f = run(eng, REVISED)
    assert "Revised quote rows (every row is kept; one is used)" in sheet
    assert "35,200.00" in sheet and "32,000.00" in sheet and "3,680.00" in sheet
    for t in ("Oakley revised row on RF-01", "Pine revised row on RF-02", "Pine revised row on RF-03"):
        assert ("medium", t) in f
    detail = next(x["detail"] for x in d["findings"] if x["title"] == "Oakley revised row on RF-01")
    assert "row 1" in detail and "32,000.00" in detail and "highest revision" in detail and "row 2" in detail
    assert not [t for _, t in f if "does not foot" in t or "alternative" in t.lower()]


def test_a_revision_that_excludes_the_item_is_the_row_used_and_gets_plugged():
    data = pack(REVISED)
    data["quotes"].insert(0, {"quoter": "Oakley", "item": "RF-02", "status": "included", "qty": "1", "rate": "2500.00",
                              "amount": "2500.00", "revision": "1"})
    data["quotes"] = [r for r in data["quotes"] if not (r["quoter"] == "Oakley" and r["item"] == "RF-02" and "revision" not in r)]
    data["quotes"].append({"quoter": "Oakley", "item": "RF-02", "status": "excluded", "revision": "2"})
    res = calc.level(data)
    (plug,) = row(res, "Oakley")["plugs"]
    assert (plug["item"], plug["kind"], plug["source"]) == ("RF-02", "excluded", "Pine")
    assert row(res, "Oakley")["original"] == D("35600.00")


# ---- Change-claims review of f9aace6 -------------------------------------------------------------------------------

def _two_rows(a, b, item="RF-02"):
    """Pine has two rows for `item`; a and b are the extra fields of row 1 and row 2 (amounts 10,000.00 and 20,000.00 as rate x 1)."""
    data = pack(REVISED)
    data["quotes"] = [r for r in data["quotes"] if not (r["quoter"] == "Pine" and r["item"] == item)]
    for amt, extra in (("10000.00", a), ("20000.00", b)):
        data["quotes"].append({"quoter": "Pine", "item": item, "status": "included", "qty": "1", "rate": amt, "amount": amt, **extra})
    return data


def _used(data):
    res = calc.level(data)
    v = next(x for x in res["revisions"] if (x["quoter"], x["item"]) == ("Pine", "RF-02"))
    return v["used"]["amount"], v["rule"]


def test_a_silent_item_is_plugged_from_a_rate_only_lump_at_qty_times_rate():
    """Repro from the review: Kiefer's RF-01 lump has no amount; Mallow silent on RF-01 was plugged 0.00."""
    data = pack(LUMP)
    for r in data["quotes"]:
        if r["quoter"] == "Kiefer" and r["item"] == "RF-01":
            del r["amount"]
    data["quotes"] = [r for r in data["quotes"] if not (r["quoter"] == "Mallow" and r["item"] == "RF-01")]
    data["quotes"] = [r for r in data["quotes"] if r["quoter"] != "Larch"]   # Kiefer is then the only included RF-01
    res = calc.level(data)
    plug = next(p for p in row(res, "Mallow")["plugs"] if p["item"] == "RF-01")
    assert (plug["kind"], plug["amount"], plug["source"]) == ("silent", D("32000.00"), "Kiefer")
    assert row(res, "Mallow")["adjusted"] == D("2600.00") + D("2700.00") + D("900.00") + D("32000.00")
    assert row(res, "Kiefer")["original"] == D("38100.00")


def test_a_revised_row_description_shows_a_rate_only_lump_amount():
    data = pack(REVISED)
    data["quotes"].append({"quoter": "Oakley", "item": "RF-01", "status": "included", "qty": "1", "rate": "31000.00", "revision": "3"})
    res = calc.level(data)
    v = next(x for x in res["revisions"] if (x["quoter"], x["item"]) == ("Oakley", "RF-01"))
    assert v["used"]["amount"] == D("31000.00") and row(res, "Oakley")["original"] == D("37100.00")


def test_revision_rev_b_never_outranks_a_number():
    amt, rule = _used(_two_rows({"revision": "Rev B"}, {"revision": "10"}))
    assert (amt, rule) == (D("20000.00"), "highest revision")
    amt, _ = _used(_two_rows({"revision": "10"}, {"revision": "Rev B"}))   # the number wins whichever is listed last
    assert amt == D("10000.00")


def test_revision_rev_10_beats_rev_9_as_numbers_not_as_text():
    assert _used(_two_rows({"revision": "Rev 10"}, {"revision": "Rev 9"}))[0] == D("10000.00")
    assert _used(_two_rows({"revision": "9"}, {"revision": "Rev 10"}))[0] == D("20000.00")


def test_letter_revisions_rank_among_themselves_by_letter():
    assert _used(_two_rows({"revision": "Rev B"}, {"revision": "Rev A"}))[0] == D("10000.00")
    assert _used(_two_rows({"revision": "Rev Z"}, {"revision": "Rev AA"}))[0] == D("20000.00")


def test_german_dates_compare_as_dates_so_01_11_2026_beats_31_10_2026():
    amt, rule = _used(_two_rows({"date": "01.11.2026"}, {"date": "31.10.2026"}))
    assert (amt, rule) == (D("10000.00"), "latest date")      # the later date wins although it is listed first
    amt, _ = _used(_two_rows({"date": "31.10.2026"}, {"date": "01.11.2026"}))
    assert amt == D("20000.00")
    assert _used(_two_rows({"date": "2026-11-01"}, {"date": "9.10.2026"}))[0] == D("10000.00")   # ISO and D.M.YYYY mix


def test_an_unreadable_date_falls_back_to_file_order_without_a_crash():
    amt, rule = _used(_two_rows({"date": "01.11.2026"}, {"date": "next Tuesday"}))
    assert amt == D("20000.00") and rule == "last row in file order (a date could not be read)"
    assert _used(_two_rows({"date": "31.02.2026"}, {"date": "05.01.2026"}))[0] == D("20000.00")   # 31 February does not exist


def test_parse_date_and_revision_key_edges():
    assert calc.parse_date("1.2.2027") == calc.parse_date("01.02.2027") == calc.parse_date("2027-02-01")
    assert calc.parse_date("") is None and calc.parse_date(None) is None and calc.parse_date("2027/02/01") is None
    assert calc.revision_key("Rev 10") == calc.revision_key("10") == calc.revision_key(10)
    assert calc.revision_key(None) < calc.revision_key("A") < calc.revision_key("Z") < calc.revision_key("AA") < calc.revision_key("0")


@pytest.mark.parametrize("unit", ["l.s.", "L.S.", "l/s", "lump-sum", "Lump-Sum", "pauschale", "Pauschale", "psch", "Psch."])
def test_more_lump_unit_spellings_are_lumps(unit):
    data = pack("tie-on-adjusted-total")
    for r in data["quotes"]:
        if r["quoter"] == "Aldersgate" and r["item"] == "RF-01":
            r.update(unit=unit, qty="750")
    res = calc.level(data)
    assert row(res, "Aldersgate")["plugs"] == [] and [l["quoter"] for l in res["lumps"]] == ["Aldersgate"]


def test_a_unit_that_only_looks_like_a_lump_is_not_one():
    for unit in ("m/s", "lumps of clay", "ps", "m2"):
        assert calc._unit_key(unit) not in calc.LUMP_UNITS
