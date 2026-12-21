"""Edge-case packs for buyer.po-invoice-matching (section F, fixture variety). Synthetic, fictional names only.

Every pack in fixtures/variants/*.json runs through the Engine in mock mode (no key, no model call).
The recorded report next to each pack (<name>.expected.txt) is the code's own output, written by
`GW_REGEN_VARIANTS=1 pytest <this file>`; never typed by hand. Figures asserted below come from calc.py.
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
TID = "buyer.po-invoice-matching"
_spec = importlib.util.spec_from_file_location("buyer_po_calc_variants", HERE / "calc.py")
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
    report = next(s for s in d["steps"] if s["step_id"] == "output")["result"]["report"]
    return d, report, [(f["severity"], f["title"]) for f in d["findings"]]


def inv(res, number, date=None):
    return next(i for i in res["invoices"] if i["invoice"] == number and (date is None or i["date"] == date))


def test_there_are_ten_variant_packs():
    assert len(NAMES) == 10


@pytest.mark.parametrize("name", NAMES)
def test_recorded_report_matches_code_output(eng, name):
    _, report, f = run(eng, name)
    path = VARIANTS / f"{name}.expected.txt"
    if os.environ.get("GW_REGEN_VARIANTS") == "1":
        path.write_text(report)
    assert report == path.read_text()
    assert not [t for _, t in f if "did not produce" in t]


def test_partial_delivery_pays_only_what_was_received_in_stages(eng):
    name = "partial-delivery-and-staged-invoices"
    res = calc.match(pack(name))
    a, b, c = inv(res, "RE-501"), inv(res, "RE-502"), inv(res, "RE-503")
    assert (a["flags"], a["recommend"]) == ([], D("920.00"))
    # RE-502 bills 600 pcs with 700 received and 400 claimed: 300 payable at the PO rate
    assert (b["billed"], b["matched"], b["recommend"], b["flags"]) == (D("360.00"), D("180.00"), D("180.00"), ["quantity", "missing-delivery"])
    assert b["lines"][0]["payable_qty"] == D("300")
    # nothing delivered on L3: nothing matched
    assert (c["matched"], c["recommend"], c["flags"]) == (D("0.00"), D("0.00"), ["quantity", "missing-delivery"])
    assert res["total_recommended"] == D("1100.00") and res["po_total"] == D("2420.00")
    resid = {r["line"]: r for r in res["residual"]}
    assert (resid["L1"]["ordered"], resid["L1"]["received"], resid["L1"]["claimed"]) == (D("1000"), D("700"), D("1000"))
    _, _, f = run(eng, name)
    assert ("high", "RE-502 (2027-01-26): invoiced quantity above remaining on L1") in f
    assert ("high", "RE-503 (2027-01-30): no delivery record for L3") in f


def test_price_variance_at_inside_and_outside_tolerance_and_underbilling(eng):
    name = "price-variance-inside-and-outside-tolerance"
    res = calc.match(pack(name))
    assert res["tolerance"] == D("0.05")
    ok, over, under = inv(res, "RE-601"), inv(res, "RE-602"), inv(res, "RE-603")
    # +0.05 on L1 (exactly the tolerance) and +0.04 on L2 (inside it): no flag, matched at PO rates
    assert (ok["flags"], ok["billed"], ok["matched"], ok["recommend"]) == ([], D("1585.80"), D("1580.00"), D("1580.00"))
    # +0.06 is outside: price flag, held at 0.00; the matched amount at PO rates is still shown
    assert (over["flags"], over["matched"], over["recommend"]) == (["price"], D("2100.00"), D("0.00"))
    assert over["lines"][0]["price_variance"] == D("0.06")
    # -0.10 (under-billing) is flagged the same way
    assert (under["flags"], under["lines"][0]["price_variance"], under["recommend"]) == (["price"], D("-0.10"), D("0.00"))
    assert res["total_recommended"] == D("1580.00")
    _, _, f = run(eng, name)
    assert ("medium", "RE-602 (2027-01-27): price differs from PO on L1") in f
    assert ("medium", "RE-603 (2027-01-28): price differs from PO on L2") in f
    assert not [t for _, t in f if t.startswith("RE-601") and "price differs" in t]


def test_duplicate_invoice_number_is_held_and_the_same_number_from_another_supplier_is_off_po(eng):
    name = "duplicate-invoice-and-same-number-other-supplier"
    res = calc.match(pack(name))
    first, dup, other = (inv(res, "RE-700", d) for d in ("2027-01-20", "2027-01-22", "2027-01-23"))
    assert (first["flags"], first["recommend"]) == ([], D("7000.00"))
    assert (dup["flags"], dup["duplicate"], dup["matched"], dup["recommend"], dup["lines"]) == (["duplicate-invoice"], True, D("0.00"), D("0.00"), [])
    # the same number from another supplier is not a duplicate (numbers belong to a supplier). B-L1: it is off the PO.
    # (This assertion used to expect flags [] and a recommendation of 450.00, which encoded the missing-flag bug.)
    assert (other["supplier"], other["duplicate"], other["flags"], other["recommend"]) == ("Befestigung Test KG", False, ["supplier"], D("0.00"))
    assert other["matched"] == D("450.00") and other["po_supplier"] == "Daemmstoff Test GmbH"
    assert res["total_recommended"] == D("7000.00")
    # neither a duplicate nor an off-PO invoice uses up quantity on the PO: nothing is claimed for L2, nothing over-claimed
    assert [(r["line"], r["claimed"], r["notes"]) for r in res["residual"]] == [("L1", D("500"), []), ("L2", D("50") * 0, [])]
    _, report, f = run(eng, name)
    assert ("high", "RE-700 (2027-01-22): duplicate invoice") in f
    assert ("high", "RE-700 (2027-01-23): invoice supplier is not the PO supplier") in f
    assert "the invoice is from Befestigung Test KG, but Daemmstoff Test GmbH is the supplier on the PO" in report


def test_off_po_supplier_is_matched_by_normalised_name_and_never_uses_up_po_room():
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    l1, l2 = data["invoices"][0], data["invoices"][2]   # l2 carries the other supplier
    data["invoices"] = [dict(l1, supplier="  daemmstoff TEST gmbh "),   # same supplier, other spelling: not flagged
                        dict(l2, invoice="RE-710", date="2027-01-24")]  # other supplier
    res = calc.match(data)
    a, b = res["invoices"]
    assert (a["flags"], a["off_po_supplier"], a["recommend"]) == ([], False, D("7000.00"))
    assert (b["flags"], b["off_po_supplier"], b["recommend"]) == (["supplier"], True, D("0.00"))
    assert res["held_claims"] == []   # an off-PO invoice is not 'held, still occupying' PO quantity
    # an off-PO invoice for the whole delivery leaves the room to the PO supplier's own invoice
    off = {k: v for k, v in dict(l1, supplier="Befestigung Test KG").items()}
    own = {k: v for k, v in dict(l1, invoice="RE-711", date="2027-01-25").items() if k != "supplier"}
    data["invoices"] = [dict(off, invoice="RE-710", date="2027-01-24"), own]
    first, second = calc.match(data)["invoices"]
    assert first["off_po_supplier"] and first["recommend"] == D("0.00")
    assert (second["recommend"], second["flags"]) == (D("7000.00"), [])


def test_lines_not_on_the_po_footing_error_and_over_delivery(eng):
    name = "lines-not-on-po-footing-error-and-over-delivery"
    res = calc.match(pack(name))
    assert res["issues"] == ["DN-A2: delivery line L9 is not on PO-2213",
                             "RE-801 L2: stated amount 460.00 does not foot to qty x rate 450.00",
                             "RE-802: line L7 is not on PO-2213"]
    a, b = inv(res, "RE-801"), inv(res, "RE-802")
    # 520 delivered and invoiced against 500 ordered: 500 payable; the stated 460.00 is replaced by qty x rate
    assert (a["billed"], a["matched"], a["recommend"], a["flags"]) == (D("7730.00"), D("7450.00"), D("7450.00"), ["quantity"])
    assert (b["billed"], b["matched"], b["recommend"], b["flags"]) == (D("150.00"), D("0.00"), D("0.00"), ["quantity"])
    # B-L2: the 20 delivered above the 500 ordered is noted on its own (it was only an over-claim note before)
    assert [r["notes"] for r in res["residual"]] == [["over-delivered by 20", "over-claimed by 20 on RE-801"], []]
    assert [r["over_delivered"] for r in res["residual"]] == [D("20"), D("0")]
    _, _, f = run(eng, name)
    assert ("medium", "L1 over-delivered against the PO") in f
    assert f.count(("low", "Document issue")) == 3
    assert ("medium", "L1 over-claimed against the PO") in f


def test_invoices_are_read_in_date_order_and_share_one_delivery(eng):
    name = "invoices-out-of-date-order-share-one-delivery"
    res = calc.match(pack(name))
    assert [i["invoice"] for i in res["invoices"]] == ["RE-901", "RE-902", "RE-903"]  # the file lists RE-903 first
    assert [i["recommend"] for i in res["invoices"]] == [D("2800.00"), D("1400.00"), D("0.00")]
    assert [i["lines"][0]["payable_qty"] for i in res["invoices"]] == [D("200"), D("100"), D("0")]
    assert res["total_recommended"] == D("4200.00")
    # 300 received in total: only 300 of the 450 invoiced can ever be paid on this pack
    assert sum(i["lines"][0]["payable_qty"] for i in res["invoices"]) == D("300")
    _, _, f = run(eng, name)
    assert ("high", "RE-903 (2027-01-30): no delivery record for L1") in f


def test_no_delivery_notes_at_all_pays_nothing(eng):
    name = "no-delivery-notes-at-all"
    res = calc.match(pack(name))
    (i,) = res["invoices"]
    assert (i["billed"], i["matched"], i["recommend"], i["flags"]) == (D("1490.00"), D("0.00"), D("0.00"), ["quantity", "missing-delivery"])
    assert res["total_recommended"] == D("0.00")
    assert all(r["received"] == 0 for r in res["residual"])
    _, _, f = run(eng, name)
    assert ("high", "RE-950 (2027-01-18): no delivery record for L2") in f


def test_a_pack_without_a_po_fails_at_the_first_step_and_recommends_nothing(eng):
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    del data["po"]
    rid = eng.start(TID, data)
    assert eng.execute(rid)["status"] == "failed"
    d = eng.detail(rid)
    assert [s["step_id"] for s in d["steps"]] == ["get-data"] and d["steps"][0]["status"] == "failed"
    assert not d["signoffs"]
    # B-L6: the error names the missing input (it was the bare KeyError text 'po')
    assert d["steps"][0]["result"]["error"] == "po-invoice-matching input is missing: po (the purchase order: po, supplier, lines)"


def test_same_number_same_date_identical_repeat_is_held_not_paid_twice(eng):
    # Was a strict xfail (defect: the repeat was merged into the first document and paid twice, 14,000.00).
    name = "same-date-identical-repeat-is-held"
    res = calc.match(pack(name))
    first, repeat = (i for i in res["invoices"] if i["invoice"] == "RE-700" and i["date"] == "2027-01-20")
    assert (first["flags"], first["billed"], first["recommend"]) == ([], D("7000.00"), D("7000.00"))
    assert (repeat["duplicate"], repeat["flags"], repeat["billed"], repeat["matched"], repeat["recommend"], repeat["lines"]) == (
        True, ["duplicate-invoice"], D("7000.00"), D("0.00"), D("0.00"), [])
    assert res["total_recommended"] == D("7000.00")  # not 14,000.00
    assert [(r["line"], r["claimed"], r["notes"]) for r in res["residual"]] == [("L1", D("500"), []), ("L2", D("0"), [])]
    d, report, f = run(eng, name)
    assert ("high", "RE-700 (2027-01-20): duplicate invoice") in f
    assert ("medium", "L1 over-claimed against the PO") not in f
    assert "Action: hold — duplicate invoice number for this supplier" in report
    assert "Total recommended payable: 7,000.00" in report


def test_identical_repeat_of_a_multi_line_invoice_holds_only_the_repeated_rows():
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    a, b = dict(data["invoices"][0]), dict(data["invoices"][0], line="L2", qty="50", rate="9.00", amount="450.00")
    data["invoices"] = [a, b, dict(a), dict(b)]   # rows A, B, A, B on one number and one date
    res = calc.match(data)
    first, repeat = res["invoices"]
    assert (first["recommend"], first["flags"], len(first["lines"])) == (D("7450.00"), [], 2)
    assert (repeat["recommend"], repeat["flags"], repeat["billed"]) == (D("0.00"), ["duplicate-invoice"], D("7450.00"))
    assert res["total_recommended"] == D("7450.00") and all(not r["notes"] for r in res["residual"])


def test_the_same_line_twice_on_one_invoice_cannot_use_the_received_quantity_twice():
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    # 500 m2 received; one invoice lists L1 twice with different quantities (not an identical repeat)
    data["invoices"] = [dict(data["invoices"][0], qty="300", amount="4200.00"), dict(data["invoices"][0], qty="300", amount="4200.00")]
    data["invoices"][1]["qty"] = "250"; data["invoices"][1]["amount"] = "3500.00"
    (i,) = calc.match(data)["invoices"]
    assert [l["payable_qty"] for l in i["lines"]] == [D("300"), D("200")]   # 300 + 200 = the 500 received, not 550
    assert [l["prior_claimed"] for l in i["lines"]] == [D("0"), D("300")]
    assert i["recommend"] == D("7000.00") and "quantity" in i["flags"]


def test_partial_delivery_action_says_what_is_paid_and_what_is_held():
    res = calc.match(pack("partial-delivery-and-staged-invoices"))
    b = next(i for i in res["invoices"] if i["invoice"] == "RE-502")
    act = calc._action(b)
    assert b["recommend"] == D("180.00")
    assert act == ("pay 180.00 for the quantity received and hold the rest (L1: pay 300 of 600 pcs, hold 300). "
                   "Release the held quantity only after a receipt is posted and the row is re-run.")
    assert "Pay nothing" not in act and "no delivery note" not in act
    # nothing delivered at all: the old wording is still right and still says nothing is paid
    c = next(i for i in res["invoices"] if i["invoice"] == "RE-503")
    assert c["recommend"] == D("0.00") and calc._action(c).startswith("hold — no delivery note for pallet deposit. Pay nothing")
    # delivered quantity already claimed by earlier invoices: not described as a missing delivery note
    r2 = calc.match(pack("invoices-out-of-date-order-share-one-delivery"))
    last = next(i for i in r2["invoices"] if i["invoice"] == "RE-903")
    assert calc._action(last) == ("hold — insulation boards: delivered quantity is already claimed (300 received, 350 claimed). "
                                  "Pay nothing until a receipt is posted and the row is re-run.")


def test_off_rate_within_tolerance_action_states_the_recommended_amount_and_the_difference():
    res = calc.match(pack("price-variance-inside-and-outside-tolerance"))
    ok = next(i for i in res["invoices"] if i["invoice"] == "RE-601")
    assert (ok["billed"], ok["recommend"], ok["flags"]) == (D("1585.80"), D("1580.00"), [])
    assert calc._action(ok) == ("approve payment of 1,580.00 at PO rates. The billed total 1,585.80 is 5.80 above that "
                                "(price within tolerance); the recommendation is the PO-rate amount.")
    # billed below the PO rate (inside tolerance): worded as below
    data = pack("price-variance-inside-and-outside-tolerance")
    data["invoices"] = [dict(data["invoices"][0], qty="100", rate="13.96", amount="1396.00")]
    (low,) = calc.match(data)["invoices"]
    assert (low["flags"], low["billed"], low["recommend"]) == ([], D("1396.00"), D("1400.00"))
    assert "The billed total 1,396.00 is 4.00 below that" in calc._action(low)
    # an exact match keeps the plain wording
    assert calc._action(next(i for i in calc.match(pack("duplicate-invoice-and-same-number-other-supplier"))["invoices"]
                             if i["recommend"] == D("7000.00"))) == "approve payment of the invoice total (three-way match)."


@pytest.mark.parametrize("name", NAMES + ["demo"])
def test_action_text_never_contradicts_the_recommendation(name):
    path = (HERE / "fixtures" / ("demo.json" if name == "demo" else f"variants/{name}.json"))
    for i in calc.match(json.loads(path.read_text()))["invoices"]:
        act = calc._action(i)
        if i["recommend"] == 0:
            assert not act.startswith("approve") and not act.startswith("pay "), (i["invoice"], act)
        else:
            assert "Pay nothing" not in act and not act.startswith("hold —"), (i["invoice"], act)
            assert calc.money(i["recommend"]) in act or act.startswith("approve payment of the invoice total") or "pay matched quantity" in act, (i["invoice"], act)


def test_study_lists_an_identical_same_date_repeat_as_a_number_seen_more_than_once(tmp_path):
    seen = {}
    class Spy(Llm):
        def complete(self, key, payload, *a, **k):
            seen[key] = payload
            return super().complete(key, payload, *a, **k)
    tools = {k: v for k, v in discover().items() if k == TID}
    e = Engine(Store(tmp_path / "e.db"), Spy(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)
    e.execute(e.start(TID, pack("same-date-identical-repeat-is-held")))
    assert seen["po-invoice-matching.study"]["invoice_numbers_seen_more_than_once"] == ["RE-700"]


def test_missing_inputs_are_all_named(eng):
    base = pack("price-variance-inside-and-outside-tolerance")
    with pytest.raises(ValueError, match=r"^po-invoice-matching input is missing: po \(the purchase order"):
        calc.match({k: v for k, v in base.items() if k != "po"})
    with pytest.raises(ValueError, match=r"missing: invoices \(at least one invoice row\)$"):
        calc.match({"po": base["po"], "invoices": []})
    bad_po = {k: v for k, v in base["po"].items() if k not in ("supplier", "lines")}
    with pytest.raises(ValueError, match=r"missing: po\.supplier; po\.lines \(at least one line"):
        calc.match(dict(base, po=bad_po))
    # through the tool: a pack with a PO but no invoice rows is refused with the same naming, not run on the demo data
    rid = eng.start(TID, {"po": base["po"]})
    assert eng.execute(rid)["status"] == "failed"
    assert eng.detail(rid)["steps"][0]["result"]["error"] == "po-invoice-matching input is missing: invoices (at least one invoice row)"


def test_over_delivery_is_noted_even_when_nothing_is_invoiced_over():
    data = pack("price-variance-inside-and-outside-tolerance")
    data["delivery_notes"] = [dict(data["delivery_notes"][0], qty="520"), data["delivery_notes"][1]]
    res = calc.match(data)
    l1 = next(r for r in res["residual"] if r["line"] == "L1")
    assert (l1["ordered"], l1["received"], l1["over_delivered"]) == (D("500"), D("520"), D("20"))
    assert "over-delivered by 20" in l1["notes"] and not any("over-claimed" in n for n in l1["notes"])
    assert next(r for r in res["residual"] if r["line"] == "L2")["over_delivered"] == D("0")


def _by(res):
    return [(i["invoice"], i["date"], i["flags"], i["recommend"]) for i in res["invoices"]]


def test_norm_strips_collapses_and_ignores_case():
    assert calc.norm("  RE-700 ") == calc.norm("re-700") == "re-700"
    assert calc.norm("RE   701") == calc.norm("re 701") == "re 701"
    assert calc.norm("RE-700") != calc.norm("RE 700")   # a hyphen is not a space: this is not a spelling variant
    assert calc.norm(None) == ""


@pytest.mark.parametrize("second", [
    pytest.param(dict(invoice="re-700"), id="invoice-number-case"),
    pytest.param(dict(invoice="RE-700 "), id="invoice-number-trailing-space"),
    pytest.param(dict(invoice="  RE-700"), id="invoice-number-leading-space"),
    pytest.param(dict(supplier="daemmstoff test GMBH"), id="supplier-case"),
    pytest.param(dict(supplier=" Daemmstoff   Test GmbH "), id="supplier-spaces"),
])
def test_spelling_variants_of_the_same_invoice_are_duplicates_and_not_paid_twice(eng, second):
    """Two partial invoices of 200 against 500 received used to be paid twice (5,600.00) when the spelling differed."""
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    first = dict(data["invoices"][0], qty="200", amount="2800.00", date="2027-01-20")
    data["invoices"] = [first, dict(first, date="2027-01-22", **second)]
    res = calc.match(data)
    a, b = res["invoices"]
    assert (a["flags"], a["recommend"]) == ([], D("2800.00"))
    assert (b["flags"], b["duplicate"], b["recommend"], b["matched"], b["lines"]) == (["duplicate-invoice"], True, D("0.00"), D("0.00"), [])
    assert res["total_recommended"] == D("2800.00")   # not 5,600.00
    assert [r["claimed"] for r in res["residual"]][0] == D("200")   # the duplicate does not use up room
    rid = eng.start(TID, data)
    assert eng.execute(rid)["status"] == "waiting"
    titles = [(f["severity"], f["title"]) for f in eng.detail(rid)["findings"]]
    assert ("high", f"{second.get('invoice', 'RE-700')} (2027-01-22): duplicate invoice") in titles
    assert not [t for _, t in titles if "not the PO supplier" in t]   # spelling variants of the PO supplier are not off-PO


def test_same_number_from_another_supplier_is_not_a_duplicate_but_is_off_po_and_not_paid():
    data = pack("duplicate-invoice-and-same-number-other-supplier")
    first = dict(data["invoices"][0], qty="200", amount="2800.00", date="2027-01-20")
    data["invoices"] = [first, dict(first, date="2027-01-22", supplier="Befestigung Test KG")]
    a, b = calc.match(data)["invoices"]
    assert (b["duplicate"], b["flags"], b["recommend"]) == (False, ["supplier"], D("0.00"))
    assert calc.match(data)["total_recommended"] == D("2800.00")


def test_spelling_variant_pack_recorded_report_and_both_rules_agree(eng):
    name = "invoice-number-and-supplier-spelling-duplicates"
    res = calc.match(pack(name))
    assert _by(res) == [
        ("RE-700", "2027-01-20", [], D("2800.00")),
        ("re-700", "2027-01-22", ["duplicate-invoice"], D("0.00")),
        ("RE-700 ", "2027-01-23", ["duplicate-invoice"], D("0.00")),
        ("RE 701", "2027-01-24", [], D("700.00")),
        ("RE  701", "2027-01-25", ["duplicate-invoice"], D("0.00")),
        ("RE-702", "2027-01-26", [], D("1400.00")),
        ("RE-702", "2027-01-27", ["duplicate-invoice"], D("0.00")),
        ("RE-700", "2027-01-28", ["supplier"], D("0.00"))]
    assert res["total_recommended"] == D("4900.00")
    _, report, f = run(eng, name)
    assert [t for s, t in f if t.endswith("duplicate invoice")] == [
        "re-700 (2027-01-22): duplicate invoice", "RE-700  (2027-01-23): duplicate invoice",
        "RE  701 (2027-01-25): duplicate invoice", "RE-702 (2027-01-27): duplicate invoice"]
    assert ("high", "RE-700 (2027-01-28): invoice supplier is not the PO supplier") in f


def test_three_identical_copies_one_paid_two_held_each_with_its_own_finding(eng):
    name = "three-identical-copies-one-paid-two-held"
    res = calc.match(pack(name))
    paid, dup1, dup2 = res["invoices"]
    assert (paid["flags"], paid["billed"], paid["recommend"]) == ([], D("7000.00"), D("7000.00"))
    for d in (dup1, dup2):
        assert (d["flags"], d["duplicate"], d["billed"], d["recommend"], d["lines"]) == (["duplicate-invoice"], True, D("7000.00"), D("0.00"), [])
    assert res["total_recommended"] == D("7000.00")
    d, report, f = run(eng, name)
    dups = [x for x in d["findings"] if x["title"].endswith("duplicate invoice")]
    assert len(dups) == 2   # one finding per extra copy
    assert all("billed 7,000.00 held at 0.00" in x["detail"] for x in dups)   # each shows one copy, not 14,000.00 / 21,000.00
    assert report.count("flags: duplicate-invoice") == 2 and "Total recommended payable: 7,000.00" in report


def test_a_delivery_note_dated_after_the_invoice_still_counts_as_received(eng):
    """The invoice is dated 20 Jan, the delivery note 25 Jan. Code totals all notes in the pack, so the invoice is paid."""
    name = "delivery-note-dated-after-the-invoice"
    res = calc.match(pack(name))
    (i,) = res["invoices"]
    assert i["date"] == "2027-01-20" and pack(name)["delivery_notes"][0]["date"] == "2027-01-25"
    assert (i["flags"], i["billed"], i["matched"], i["recommend"]) == ([], D("9100.00"), D("9100.00"), D("9100.00"))
    assert all(l["received"] == l["inv_qty"] == D("200") for l in i["lines"])
    assert res["total_recommended"] == D("9100.00")
    assert all(r["notes"] == [] and r["received"] == r["ordered"] for r in res["residual"])
    _, report, f = run(eng, name)
    assert "approve payment of the invoice total" in report
    assert not [t for _, t in f if "duplicate" in t or "delivery" in t or "quantity" in t or "price differs" in t]
