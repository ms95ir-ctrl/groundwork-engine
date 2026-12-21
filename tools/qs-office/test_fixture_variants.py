"""New SYNTHETIC fixture variants for the three qs-office tools (brief 4 Dec, section F).

Each variant lives in fixtures/<name>/ with the same file names as the demo bundle.
The default fixtures/ files are unchanged; these tests pass the variant bundle as run input
so the 18 recorded demo transcripts stay as they are.
Finding.code is not set by these tools; the tests pin (severity, title), which is what the
engine stores and the demo transcript prints.
"""
from pathlib import Path

import pytest

VAL = Path(__file__).parent / "monthly-valuation-check"
QTY = Path(__file__).parent / "quantity-reconciliation"
BUD = Path(__file__).parent / "budget-against-forecast"

import importlib.util


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


vcalc = _load(VAL / "calc.py")
qcalc = _load(QTY / "calc.py")
bcalc = _load(BUD / "calc.py")

VID, QID, BID = "qs-office.monthly-valuation-check", "qs-office.quantity-reconciliation", "qs-office.budget-against-forecast"


def _titles(detail):
    return [(f["severity"], f["title"]) for f in detail["findings"]]


def _run(run_tool, tool_id, calc, folder):
    bundle = calc.load_fixture_bundle(folder)
    return run_tool(tool_id, input_={"bundle": bundle}), bundle


# ---- default demo fixtures still produce the known totals ------------------------------------

def test_default_valuation_totals_are_unchanged():
    r = vcalc.compute_valuation(vcalc.load_fixture_bundle())
    assert (r["amount_due_claimed_cents"], r["amount_due_recommended_cents"], r["difference_cents"]) == (5989275, 5526530, 462745)


def test_default_reconciliation_summary_is_unchanged():
    r = qcalc.compute_reconciliation(qcalc.load_fixture_bundle())
    assert r["summary"] == {"rows": 9, "needs_decision": 5, "within": 4}


def test_default_forecast_totals_are_unchanged():
    r = bcalc.compute_forecast(bcalc.load_fixture_bundle())
    assert r["totals"]["eac_commit_cents"] == 48040000 and r["totals"]["vac_commit_cents"] == -1500000


# ---- monthly valuation check -----------------------------------------------------------------

def test_valuation_german_formats_over_measure(run_tool):
    (eng, rid, d), bundle = _run(run_tool, VID, vcalc, VAL / "fixtures/german-formats")
    r = vcalc.compute_valuation(bundle)
    assert bundle["project"]["valuation_date"] == "2026-10-31"
    assert bundle["project"]["project"].startswith("SYN-Copper Brook")
    assert r["amount_due_claimed_cents"] == 244804336          # includes EUR 2.5m, 12.000 EUR, 59.892,75
    assert r["amount_due_recommended_cents"] == 244734036
    assert r["difference_cents"] == 70300                      # 740.00 gross gap after 5% retention
    assert r["heads"]["recommended"]["variations"] == 257189275
    assert [g["id"] for g in r["gap_lines"]] == ["1.1.10"]
    assert vcalc.check_valuation(r) == []
    assert _titles(d) == [
        ("high", "Application exceeds the recommended amount"),
        ("medium", "Claimed above measured: 1.1.10"),
    ]


def test_valuation_credits_zero_qty_and_zero_retention(run_tool):
    (eng, rid, d), bundle = _run(run_tool, VID, vcalc, VAL / "fixtures/credits-and-edges")
    r = vcalc.compute_valuation(bundle)
    assert bundle["project"]["valuation_date"] == "2026-10-31"
    assert r["retention_rate"] == "0"
    assert r["heads"]["recommended"]["retention"] == 0
    assert r["heads"]["recommended"]["variations"] == -185000   # credit VO-11
    assert r["amount_due_recommended_cents"] == r["amount_due_claimed_cents"] == 240500
    assert r["difference_cents"] == 0 and r["gap_lines"] == []
    assert "0% VAT" in bundle["project"]["currency"] and "not computed" in bundle["project"]["currency"]
    assert vcalc.check_valuation(r) == []
    assert _titles(d) == []                                    # zero/credit lines agree; no materials-on-site note


def test_valuation_clean_raises_no_findings(run_tool):
    (eng, rid, d), bundle = _run(run_tool, VID, vcalc, VAL / "fixtures/clean")
    r = vcalc.compute_valuation(bundle)
    assert r["amount_due_recommended_cents"] == r["amount_due_claimed_cents"] == 2266225
    assert r["difference_cents"] == 0 and r["gap_lines"] == []
    assert vcalc.check_valuation(r) == []
    assert _titles(d) == []


# ---- quantity reconciliation (Aufmaß) --------------------------------------------------------

def test_quantity_german_formats_and_over_measure(run_tool):
    (eng, rid, d), bundle = _run(run_tool, QID, qcalc, QTY / "fixtures/german-formats")
    r = qcalc.compute_reconciliation(bundle)
    assert bundle["project"]["valuation_date"] == "2026-10-31"
    assert r["summary"] == {"rows": 2, "needs_decision": 1, "within": 1}
    assert r["needs_decision"] == ["2.1.05"]
    equal = next(x for x in r["rows"] if x["item"] == "1.1.10")
    assert equal["design"] == equal["bill"] == equal["installed"] == "59892.75"
    over = next(x for x in r["rows"] if x["item"] == "2.1.05")
    assert over["pairs"]["installed_vs_bill"]["pct"] == "13.33%"
    assert over["pairs"]["installed_vs_bill"]["price_band_flag"] is True
    assert qcalc.check_reconciliation(r) == []
    assert _titles(d) == [("high", "Surveyor decision needed: 2.1.05 Over-measure trial pits")]


def test_quantity_missing_and_extra_rows(run_tool):
    (eng, rid, d), bundle = _run(run_tool, QID, qcalc, QTY / "fixtures/missing-and-extra")
    r = qcalc.compute_reconciliation(bundle)
    assert r["summary"] == {"rows": 3, "needs_decision": 2, "within": 1}
    assert r["needs_decision"] == ["1.1.10", "2.1.05"]
    by = {x["item"]: x for x in r["rows"]}
    assert by["1.1.10"]["pairs"]["design_vs_bill"]["verdict"] == "extra_element"     # design row, no bill
    assert by["2.1.05"]["pairs"]["design_vs_bill"]["verdict"] == "no_design_content"  # bill/installed, no design
    assert by["3.1.10"]["installed"] == "0.00" and by["3.1.10"]["needs_decision"] is False
    assert r["remaining_work"][0]["item"] == "3.1.10"
    assert qcalc.check_reconciliation(r) == []
    titles = _titles(d)
    assert ("medium", "Normalise: missing or unmatched quantity") in titles
    assert ("medium", "Surveyor decision needed: 1.1.10 Design-only culvert units") in titles
    assert ("medium", "Surveyor decision needed: 2.1.05 Extra rip-rap not on the design") in titles
    assert ("info", "Remaining work on in-progress item 3.1.10") in titles


def test_quantity_clean_raises_no_findings(run_tool):
    (eng, rid, d), bundle = _run(run_tool, QID, qcalc, QTY / "fixtures/clean")
    r = qcalc.compute_reconciliation(bundle)
    assert r["summary"] == {"rows": 2, "needs_decision": 0, "within": 2}
    assert r["needs_decision"] == r["remaining_work"] == []
    assert qcalc.check_reconciliation(r) == []
    assert _titles(d) == []


# ---- budget against forecast -----------------------------------------------------------------

def test_budget_german_formats_scaled_and_over_commitment(run_tool):
    (eng, rid, d), bundle = _run(run_tool, BID, bcalc, BUD / "fixtures/german-formats")
    r = bcalc.compute_forecast(bundle)
    assert bundle["project"]["cutoff_date"] == "2026-10-31"
    t = r["totals"]
    assert t["budget_cents"] == 258689275                     # 59.892,75 + 2.5m + 12.000 + 15,000
    assert t["committed_cents"] == 258200000
    assert t["eac_commit_cents"] == 259189275
    assert t["vac_commit_cents"] == -500000                    # P-CON over-commitment
    assert r["flagged"] == ["P-EXC", "P-ACC", "P-CON"]
    by = {p["package"]: p for p in r["packages"]}
    assert by["P-ACC"]["budget_cents"] == 250000000
    assert by["P-CMP"]["budget_cents"] == 1200000
    assert by["P-EXC"]["budget_cents"] == 5989275
    assert bcalc.check_forecast(r) == []
    titles = _titles(d)
    assert ("medium", "Normalise: data issue") in titles       # P-CON commitment above budget
    assert ("medium", "Forecast divergence: P-EXC") in titles
    assert ("medium", "Forecast divergence: P-ACC") in titles
    assert ("medium", "Forecast divergence: P-CON") in titles
    assert ("high", "Commitment-based overrun: P-CON") in titles
    assert ("info", "Risk R-WX unaccepted") in titles


def test_budget_credit_and_zero_invoice(run_tool):
    (eng, rid, d), bundle = _run(run_tool, BID, bcalc, BUD / "fixtures/credit-and-zero")
    r = bcalc.compute_forecast(bundle)
    t = r["totals"]
    assert t["budget_cents"] == 815000 and t["invoiced_cents"] == -185000
    assert t["eac_commit_cents"] == 815000 and t["vac_commit_cents"] == 0
    assert t["eac_cpi_cents"] is None                          # P-ZRO invoiced is zero; CPI refused
    by = {p["package"]: p for p in r["packages"]}
    assert by["P-ZRO"]["cpi"] is None and by["P-CRD"]["budget_cents"] == -185000
    assert r["flagged"] == [] and bcalc.check_forecast(r) == []
    assert "0% VAT" in bundle["project"]["currency"]
    assert _titles(d) == [("low", "CPI refused: P-ZRO")]


def test_budget_clean_raises_no_findings(run_tool):
    (eng, rid, d), bundle = _run(run_tool, BID, bcalc, BUD / "fixtures/clean")
    r = bcalc.compute_forecast(bundle)
    t = r["totals"]
    assert t["budget_cents"] == t["eac_commit_cents"] == t["eac_cpi_cents"] == 8500000
    assert t["vac_commit_cents"] == 0 and r["flagged"] == [] and r["risks"] == []
    assert bcalc.check_forecast(r) == []
    assert _titles(d) == []


# ---- T6: one more awkward-but-realistic fixture per tool ------------------------------------

def test_valuation_mid_period_rate_change(run_tool):
    """Same item code split across two rates (a mid-period re-rate). Previous work stays
    at 18.50; only the new quantity is at 21.00. Rows are listed, not joined.
    valuation_date is an ISO datetime (2026-11-30T23:59:04Z); parse_date keeps the date only."""
    (eng, rid, d), bundle = _run(run_tool, VID, vcalc, VAL / "fixtures/mid-period-rate-change")
    r = vcalc.compute_valuation(bundle)
    assert bundle["project"]["valuation_date"] == "2026-11-30"
    assert bundle["project"]["project"].startswith("SYN-Reed Fen")
    assert r["amount_due_claimed_cents"] == 49875
    assert r["amount_due_recommended_cents"] == 39900
    assert r["difference_cents"] == 9975
    assert r["heads"]["recommended"]["measured_works"] == 190000
    assert r["heads"]["claimed"]["measured_works"] == 200500
    assert [g["id"] for g in r["gap_lines"]] == ["1.1.10"]
    assert vcalc.check_valuation(r) == []
    titles = _titles(d)
    assert ("medium", "Normalise: unmatched or incomplete line") in titles
    assert ("medium", "Claimed above measured: 1.1.10") in titles
    assert ("high", "Application exceeds the recommended amount") in titles


def test_quantity_mixed_units_are_not_added(run_tool):
    """Design and bill in metres, installed recorded in m2: do not subtract or add, flag instead."""
    (eng, rid, d), bundle = _run(run_tool, QID, qcalc, QTY / "fixtures/mixed-units")
    r = qcalc.compute_reconciliation(bundle)
    assert r["summary"] == {"rows": 2, "needs_decision": 1, "within": 1}
    assert r["needs_decision"] == ["4.1.10"]
    ok = next(x for x in r["rows"] if x["item"] == "3.1.10")
    assert ok["needs_decision"] is False
    assert ok["design"] == ok["bill"] == ok["installed"] == "250.00"
    bad = next(x for x in r["rows"] if x["item"] == "4.1.10")
    assert bad["pairs"]["design_vs_bill"]["verdict"] == "within_tolerance"
    assert bad["pairs"]["installed_vs_design"]["verdict"] == "unit_mismatch"
    assert bad["pairs"]["installed_vs_bill"]["verdict"] == "unit_mismatch"
    assert bad["pairs"]["installed_vs_design"]["diff"] is None
    assert bad["pairs"]["installed_vs_design"]["pct"] is None
    assert qcalc.check_reconciliation(r) == []
    titles = _titles(d)
    assert ("medium", "Normalise: missing or unmatched quantity") in titles
    assert ("medium", "Surveyor decision needed: 4.1.10 Filter drain") in titles
    assert all("3.1.10" not in t for _, t in titles)


def test_budget_closed_package_keeps_the_accrual(run_tool):
    """A package at 100% progress still has an un-invoiced accrual (open commitment).
    EAC_commit stays at budget (invoiced + accrual); VAC_commit is 0; the 10% CPI
    divergence is flagged because the accrual has not yet been invoiced."""
    (eng, rid, d), bundle = _run(run_tool, BID, bcalc, BUD / "fixtures/closed-with-accrual")
    r = bcalc.compute_forecast(bundle)
    t = r["totals"]
    assert t["budget_cents"] == 4800000
    assert t["committed_cents"] == 4800000
    assert t["invoiced_cents"] == 4320000
    assert t["eac_commit_cents"] == 4800000
    assert t["vac_commit_cents"] == 0
    by = {p["package"]: p for p in r["packages"]}
    assert by["P-CLS"]["progress"] == "1"
    assert by["P-CLS"]["open_commitment_cents"] == 480000     # the accrual
    assert by["P-CLS"]["cpi"] == "1.1111"
    assert by["P-CLS"]["eac_cpi_cents"] == 4320000
    assert r["flagged"] == ["P-CLS"]
    assert bcalc.check_forecast(r) == []
    assert _titles(d) == [("medium", "Forecast divergence: P-CLS")]
