"""Independent cross-check of qs-office.quantity-reconciliation (owner: Quantities-cost seat).

Procurement seat. calc.py and fixtures/ are an unchanged copy:
  branch seat/quantities-cost/engine, tip bf10cf7 (calc.py last changed in 9af1de7, 2026-12-03 02:13:54 +0100)
Recomputes every difference, percent, band verdict, remaining-work figure, price-band flag and the five 'needs decision'
rows of the spec's demo from the spec's own CSV and stated rules (Decimal, half-up, unrounded ratio for verdicts), and
asserts the spec's printed output and the copied calc agree. Fictional project; synthetic figures. Researched summary,
not a measurement standard (the spec itself says method: none).
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "qs-office" / "quantity-reconciliation.md"
TEXT = SPEC.read_text()
_s = importlib.util.spec_from_file_location("procurement_xc_qr_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_qr_calc"] = calc
_s.loader.exec_module(calc)

D = Decimal
MINUS = "\u2212"
BAND = {"m": D("0.005"), "m2": D("0.005"), "m3": D("0.005"), "t": D("0.015"), "nr": "exact"}   # spec: 0.5% m/m2/m3, 1.5% t, exact nr
PRICE = D("0.10")


def csv_rows():
    i = TEXT.index("**Design, bill and installed (CSV)**")
    return list(csv.DictReader(io.StringIO(re.search(r"```csv\n(.*?)```", TEXT[i:], re.S).group(1))))


ROWS = csv_rows()


def q(unit):
    return D("0.001") if unit == "t" else D(1) if unit == "nr" else D("0.01")


def num(x, unit):
    """Number as the spec prints it: thousands comma, unit decimals, U+2212 minus."""
    x = D(x).quantize(q(unit), rounding=ROUND_HALF_UP)
    s = f"{abs(x):,.{max(0, -q(unit).as_tuple().exponent)}f}"
    return (MINUS + s) if x < 0 else s


def pct(r):
    x = (r * 100).quantize(D("0.01"), rounding=ROUND_HALF_UP)
    return (MINUS if x < 0 else "") + f"{abs(x)}%"


def val(s):
    return D(s) if s.strip() else None


def pair(first, second, unit, complete_test):
    """Independent verdict: returns dict(diff, ratio, verdict) for a comparable pair. complete_test False means remaining work."""
    d = first - second
    ratio = d / second
    if not complete_test:
        return {"diff": d, "ratio": ratio, "verdict": "remaining", "remaining": second - first}
    if BAND[unit] == "exact":
        ok = first == second
    else:
        ok = abs(ratio) <= BAND[unit]
    return {"diff": d, "ratio": ratio, "verdict": "within_tolerance" if ok else "outside_tolerance"}


def expected():
    out = {}
    for r in ROWS:
        u, st = r["unit"], r["status"]
        des, bil, ins = val(r["design_qty"]), val(r["bill_qty"]), val(r["installed_qty"])
        e = {"unit": u, "status": st, "design": des, "bill": bil, "inst": ins}
        e["db"] = pair(des, bil, u, True) if des is not None and bil is not None else None
        done = st == "complete"
        e["id"] = pair(ins, des, u, done) if ins is not None and des is not None else None
        e["ib"] = pair(ins, bil, u, done) if ins is not None and bil is not None else None
        e["price_ib"] = bool(done and e["ib"] and abs(e["ib"]["ratio"]) > PRICE)
        e["price_db"] = bool(done and e["db"] and abs(e["db"]["ratio"]) > PRICE)
        e["needs"] = any(p and p["verdict"] == "outside_tolerance" for p in (e["db"], e["id"], e["ib"])) or des is None or bil is None
        out[r["item"]] = e
    return out


EXP = expected()


def row_text(item):
    return next(l for l in TEXT.splitlines() if l.startswith(f"| {item} "))


def theirs():
    return calc.compute_reconciliation(calc.load_fixture_bundle(HERE / "fixtures"))


def test_inputs_equal_the_copied_fixtures():
    assert list(csv.DictReader(open(HERE / "fixtures" / "items.csv"))) == ROWS and len(ROWS) == 9
    assert [r["method"] for r in ROWS] == ["none"] * 9
    assert (EXP["4.1.10"]["design"], EXP["4.1.10"]["inst"], EXP["4.2.05"]["bill"]) == (None, None, None)      # empty cell = missing, not zero
    assert EXP["4.2.05"]["inst"] == 0


def test_spec_rows_follow_from_its_own_rules():
    for k, e in EXP.items():
        row, u = row_text(k), e["unit"]
        for key in ("db", "id", "ib"):
            p = e[key]
            if not p:
                continue
            if p["verdict"] == "remaining":
                first, second = (e["inst"], e["design"]) if key == "id" else (e["inst"], e["bill"])
                f0 = "0" if first == 0 else num(first, u)          # spec prints an installed quantity of zero as '0' (wording)
                assert f"{num(second, u)} {MINUS} {f0} = {num(p['remaining'], u)}" in row, (k, key)
                continue
            first, second = {"db": (e["design"], e["bill"]), "id": (e["inst"], e["design"]), "ib": (e["inst"], e["bill"])}[key]
            assert f"{num(first, u)} {MINUS} {num(second, u)} = {num(p['diff'], u)}" in row, (k, key, "diff")
            if p["diff"] != 0 and u != "nr":
                assert f"{pct(p['ratio'])}" in row, (k, key, "pct")
            if u == "nr":
                assert "exact" in row or key != "db"
        verdicts = [v for v in re.findall(r"\*\*(\w+_tolerance)\*\*", row)]
        want = [e[key]["verdict"] for key in ("db", "id", "ib") if e[key] and e[key]["verdict"].endswith("_tolerance")]
        assert verdicts == want, (k, verdicts, want)
        assert (f"| **yes**" in row) == e["needs"], k
    # specific stated figures
    assert pct(EXP["1.2.20"]["db"]["ratio"]) == MINUS + "0.47%" and "0.46875%" in TEXT
    assert abs(EXP["1.2.20"]["db"]["ratio"]) == D("0.0046875") and abs(EXP["1.2.20"]["db"]["ratio"]) < D("0.005")
    assert EXP["3.1.10"]["db"]["ratio"] == D("0.031") and not EXP["3.1.10"]["price_ib"] and "3.10% is inside the 10% price band" in TEXT
    assert EXP["1.1.10"]["price_ib"] and EXP["1.1.10"]["price_db"] and "also over the 10% price band" in row_text("1.1.10")
    assert [k for k, e in EXP.items() if e["needs"]] == ["1.1.10", "3.1.10", "3.2.05", "4.1.10", "4.2.05"]
    assert "Nine rows in the demo; five need a surveyor decision (1.1.10, 3.1.10, 3.2.05, 4.1.10, 4.2.05) and four do not." in TEXT
    assert [k for k, e in EXP.items() if e["price_ib"]] == ["1.1.10"]


def test_their_calc_produces_the_independent_figures():
    t = theirs()
    assert [r["item"] for r in t["rows"]] == list(EXP)
    for r in t["rows"]:
        e = EXP[r["item"]]
        u = e["unit"]
        assert r["method"] == "none"
        for key, name in (("db", "design_vs_bill"), ("id", "installed_vs_design"), ("ib", "installed_vs_bill")):
            p, c = e[key], r["pairs"][name]
            if p is None:
                assert c["diff"] is None and (c["pct"] is None or not str(c["pct"]).endswith("%")), (r["item"], name)
                continue
            assert c["diff"] == str(p["diff"].quantize(q(u), rounding=ROUND_HALF_UP)), (r["item"], name)
            assert c["pct"] == pct(p["ratio"]).replace(MINUS, "-"), (r["item"], name)
            if p["verdict"] == "remaining":
                assert c["verdict"] == e["status"] and c["remaining"] == str(p["remaining"].quantize(q(u), rounding=ROUND_HALF_UP)), (r["item"], name)
            else:
                assert c["verdict"] == p["verdict"], (r["item"], name)
        assert r["pairs"]["installed_vs_bill"]["price_band_flag"] == e["price_ib"], r["item"]
        assert r["pairs"]["design_vs_bill"]["price_band_flag"] == e["price_db"], r["item"]
        assert r["needs_decision"] == e["needs"], r["item"]
    assert t["needs_decision"] == ["1.1.10", "3.1.10", "3.2.05", "4.1.10", "4.2.05"]
    assert t["summary"] == {"rows": 9, "needs_decision": 5, "within": 4}
    by = {r["item"]: r["pairs"] for r in t["rows"]}
    assert by["3.2.05"]["installed_vs_design"]["cause"] == by["3.2.05"]["installed_vs_bill"]["cause"] == "count"
    assert by["1.1.10"]["design_vs_bill"]["cause"] == by["1.1.10"]["installed_vs_design"]["cause"] == "unexplained"
    assert by["3.1.10"]["design_vs_bill"]["cause"] == "unexplained"
    assert by["4.1.10"]["design_vs_bill"]["verdict"] == "no_design_content"
    assert by["4.2.05"]["design_vs_bill"]["verdict"] == "extra_element"
    assert by["4.2.05"]["installed_vs_design"]["remaining"] == "12.00" and by["4.2.05"]["installed_vs_design"]["verdict"] == "not_started"
    assert calc.check_reconciliation(t) == []


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "specs/qs-office/quantity-reconciliation.md:37 vs 88 and calc.py _pair",
     "rule says the price-band flag is |installed - bill| / |bill| > 10% on completed items; the 1.1.10 design-vs-bill cell also says 'over the 10% price band'",
     "calc sets the price-band flag on design_vs_bill as well as installed_vs_bill (ref_name 'bill' covers both), matching the demo cell, not the one-pair rule text"),
    ("ambiguity", "…md:94 (4.1.10 installed vs design: 'no design and no installed quantity; no percent')",
     "no verdict or cause is stated for a pair where both quantities are missing",
     "calc returns verdict 'no_data' with cause 'unexplained' (calc.py _pair first branch); the spec cause list (md:36) does not include no_data"),
    ("wording", "…md:95 (4.2.05 installed vs bill: 'no bill item; percent refused')",
     "calc verdict/cause for that pair is 'extra_element' (same as design vs bill)", "spec names it in prose only"),
    ("wording", "…md:95 (4.2.05 installed vs design)", "'remaining 12.00 − 0 = 12.00' prints the zero installed quantity as '0'", "calc/other cells print 0.00 for m3 quantities; same number"),
    ("ambiguity", "…md:33 (band edge)",
     "band test is 'within' at exactly the band (calc: abs(ratio) <= band); the spec does not state whether the band edge is inside",
     "not exercised by the demo (closest row 1.2.20 at 0.46875% vs 0.5%)"),
]


def test_inventory_is_real():
    assert NUMBER_MISMATCHES == []
    t = {r["item"]: r["pairs"] for r in theirs()["rows"]}
    assert t["4.1.10"]["installed_vs_design"]["verdict"] == "no_data" and t["4.1.10"]["installed_vs_design"]["cause"] == "unexplained"
    assert t["1.1.10"]["design_vs_bill"]["price_band_flag"] is True
    assert t["4.2.05"]["installed_vs_bill"]["verdict"] == "extra_element"
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
