"""Reproduces spec 03's synthetic demo numbers exactly (PR #60)."""
import importlib.util, json, pathlib
from decimal import Decimal

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location("buyer_po_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)

DATA = json.loads((HERE / "fixtures/demo.json").read_text())
RES = calc.match(DATA)
D = Decimal


def inv(n, i=0):
    return [r for r in RES["invoices"] if r["invoice"] == n][i]


def test_po_total_and_invoice_totals_foot():
    assert RES["po_total"] == D("6310.00")
    assert [r["billed"] for r in RES["invoices"]] == [D("3362.50")] * 2 + [D("2917.50"), D("80.00"), D("640.00")]
    assert RES["issues"] == []


def test_recommendations_and_flags():
    got = [(r["invoice"], r["matched"], r["recommend"], r["flags"]) for r in RES["invoices"]]
    assert got == [
        ("INV-9001", D("3362.50"), D("3362.50"), []),
        ("INV-9001", D("0.00"), D("0.00"), ["duplicate-invoice"]),
        ("INV-9002", D("2867.50"), D("0.00"), ["price"]),
        ("INV-9003", D("0.00"), D("0.00"), ["quantity", "missing-delivery"]),
        ("INV-9004", D("0.00"), D("0.00"), ["quantity"]),
    ]
    assert RES["total_recommended"] == D("3362.50")


def test_price_variance_and_partial_claims():
    l2 = next(l for l in inv("INV-9002")["lines"] if l["line"] == "L2")
    assert l2["price_variance"] == D("50.00") and l2["matched"] == D("850.00")
    l1 = inv("INV-9002")["lines"][0]
    assert (l1["prior_claimed"], l1["payable_qty"], l1["matched"]) == (D(25), D(15), D("1920.00"))


def test_residual():
    got = {r["line"]: (r["ordered"], r["received"], r["claimed"]) for r in RES["residual"]}
    assert got == {"L1": (40, 40, 45), "L2": (1, 1, 1), "L3": (40, 40, 40), "L4": (20, 0, 20)}


def test_report_matches_spec_text_exactly():
    assert calc.render(RES) == (HERE / "fixtures/expected_output.txt").read_text()


def test_duplicate_does_not_change_claimed_quantity():
    d = json.loads(json.dumps(DATA))
    d["invoices"] = [r for r in d["invoices"] if not (r["invoice"] == "INV-9001" and r["date"] == "2026-10-23")]
    a = calc.match(d)
    assert {r["line"]: r["claimed"] for r in a["residual"]} == {r["line"]: r["claimed"] for r in RES["residual"]}


def test_price_within_one_cent_is_not_flagged():
    d = json.loads(json.dumps(DATA))
    for r in d["invoices"]:
        if r["invoice"] == "INV-9002" and r["line"] == "L2":
            r["rate"], r["amount"] = "850.01", "850.01"
    assert calc.match(d)["invoices"][2]["flags"] == []


def test_held_invoice_occupies_quantity_so_second_invoice_gets_nothing():
    pack = {"po": {"po": "PO-T", "supplier": "Testco", "lines": [{"line": "L1", "description": "Bolts", "unit": "nr", "qty": "10", "rate": "5.00"}]},
            "delivery_notes": [{"dn": "DN-1", "line": "L1", "qty": "10"}],
            "invoices": [{"invoice": "A-1", "date": "2026-11-01", "line": "L1", "qty": "10", "rate": "6.00"},
                         {"invoice": "A-2", "date": "2026-11-02", "line": "L1", "qty": "10", "rate": "5.00"}]}
    r = calc.match(pack)
    first, second = r["invoices"]
    assert first["flags"] == ["price"] and first["recommend"] == D("0")          # held
    assert second["lines"][0]["prior_claimed"] == D("10")                          # the held invoice still occupies it
    assert second["lines"][0]["payable_qty"] == D("0") and second["recommend"] == D("0.00")
    assert "quantity" in second["flags"]
    assert r["held_claims"] == [{"invoice": "A-1", "line": "L1", "occupied": D("10"), "claimed_total": D("20"), "room_left": D("0")}]


def test_no_held_claims_when_nothing_is_held():
    pack = {"po": {"po": "PO-T", "supplier": "Testco", "lines": [{"line": "L1", "description": "Bolts", "unit": "nr", "qty": "10", "rate": "5.00"}]},
            "delivery_notes": [{"dn": "DN-1", "line": "L1", "qty": "10"}],
            "invoices": [{"invoice": "A-1", "date": "2026-11-01", "line": "L1", "qty": "10", "rate": "5.00"}]}
    assert calc.match(pack)["held_claims"] == []
