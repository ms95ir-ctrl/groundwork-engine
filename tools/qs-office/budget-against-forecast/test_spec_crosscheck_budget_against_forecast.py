"""Independent cross-check of qs-office.budget-against-forecast (owner: Quantities-cost seat).

Procurement seat. calc.py and fixtures/ are an unchanged copy:
  branch seat/quantities-cost/engine, tip bf10cf7 (calc.py last changed in 07089a3, 2026-12-03 02:16:24 +0100)
Recomputes every package figure, total, flag and risk line in the spec's demo with Decimal (half-up, 2 places) from the
spec's own two input CSV blocks, and asserts (a) the spec's printed output follows from its stated formulas and (b) the
copied calc produces the same. Fictional project (SYN-Willow Reach Outfall); synthetic figures.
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
SPEC = Path(__file__).resolve().parents[3] / "specs" / "qs-office" / "budget-against-forecast.md"
TEXT = SPEC.read_text()
_s = importlib.util.spec_from_file_location("procurement_xc_baf_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_baf_calc"] = calc
_s.loader.exec_module(calc)

D = Decimal
Q = D("0.01")


def r2(x):
    return D(x).quantize(Q, rounding=ROUND_HALF_UP)


def fmt(x, minus="\u2212"):
    x = r2(x)
    s = f"{abs(x):,.2f}"
    return (minus + s) if x < 0 else s


def csv_block(marker):
    i = TEXT.index(marker)
    return list(csv.DictReader(io.StringIO(re.search(r"```csv\n(.*?)```", TEXT[i:], re.S).group(1))))


PK = csv_block("**Packages (CSV)**")
RK = csv_block("**Risk allowances, not yet accepted (CSV)**")


def package(r):
    B, C, AC = D(r["budget_eur"]), D(r["committed_eur"]), D(r["invoiced_eur"])
    if r["progress_basis"] == "quantity":
        p = D(r["qty_installed"]) / D(r["qty_budget"])
        ev = r2(B * D(r["qty_installed"]) / D(r["qty_budget"]))
        eac_cpi = r2(AC * D(r["qty_budget"]) / D(r["qty_installed"]))
    else:
        p = D(r["progress_basis"].split("_")[1])
        ev = r2(B * p)
        eac_cpi = r2(AC / p)
    open_c, unc = max(C - AC, D(0)), max(B - C, D(0))
    etc = open_c + unc
    eac = AC + etc
    div = abs(eac - eac_cpi) / B
    return {"id": r["package"], "B": B, "C": C, "AC": AC, "p": p, "ev": ev, "cpi": (ev / AC).quantize(D("0.0001"), rounding=ROUND_HALF_UP),
            "open": open_c, "unc": unc, "etc": etc, "eac": eac, "eac_cpi": eac_cpi, "vac": B - eac, "div": r2(div * 100),
            "flag": div > D("0.10")}


P = {r["package"]: package(r) for r in PK}
TOT = {
    "B": sum(p["B"] for p in P.values()), "C": sum(p["C"] for p in P.values()), "AC": sum(p["AC"] for p in P.values()),
    "ev": sum(p["ev"] for p in P.values()), "etc": sum(p["etc"] for p in P.values()), "eac": sum(p["eac"] for p in P.values()),
    "eac_cpi": sum(p["eac_cpi"] for p in P.values()), "vac": sum(p["vac"] for p in P.values()),
    "open": sum(p["open"] for p in P.values()), "unc": sum(p["unc"] for p in P.values()),
}
RISK = sum(D(r["allowance_eur"]) for r in RK)


def theirs():
    return calc.compute_forecast(calc.load_fixture_bundle(HERE / "fixtures"))


def row_of(pkg):
    return next(l for l in TEXT.splitlines() if l.startswith(f"| {pkg} |"))


def test_inputs_equal_the_copied_fixtures():
    b = calc.load_fixture_bundle(HERE / "fixtures")
    strip = lambda rows: [{k: v.strip() for k, v in r.items()} for r in rows]
    assert strip(b["packages"]) == strip(PK) and strip(b["risks"]) == strip(RK)   # spec P-PRM unit cell is ' ', fixture is ''
    assert [r["unit"] for r in PK][4] == " " and b["packages"][4]["unit"] == ""


def test_spec_package_table_follows_from_its_own_formulas():
    for k, p in P.items():
        row = row_of(k)
        assert f"{fmt(p['ev'])}" in row, (k, "EV")
        assert f"= {p['cpi']}" in row, (k, "CPI")
        assert f"{fmt(p['etc'])} |" in row and f"= {fmt(p['eac'])}" in row, (k, "ETC/EAC commit")
        assert f"= {fmt(p['eac_cpi'])} |" in row, (k, "EAC_cpi")
        assert (f"| {fmt(p['vac'])} |" in row) or (p["vac"] == 0 and "| 0.00 |" in row), (k, "VAC")
        assert (f"yes, {p['div']}%" in row) if p["flag"] else row.rstrip().endswith("| no |"), (k, "flag")
    # progress strings
    assert "980 / 1,200" in row_of("P-EXC") and "280 / 320 = 0.875" in row_of("P-CON") and "stated 0.50" in row_of("P-PRM")
    pk = [l for l in TEXT.splitlines() if l.startswith("| **Packages**")][0]
    for s in (fmt(TOT["ev"]), fmt(TOT["etc"]), fmt(TOT["eac"]), fmt(TOT["eac_cpi"]), fmt(TOT["vac"])):
        assert s in pk, s
    assert [k for k, p in P.items() if p["flag"]] == ["P-EXC", "P-CON", "P-RFT", "P-PRM"]


def test_spec_totals_text_follows_from_its_own_formulas():
    assert (TOT["B"], TOT["C"], TOT["AC"]) == (D("465400.00"), D("477400.00"), D("297100.00"))
    assert (TOT["open"], TOT["unc"], TOT["etc"], TOT["eac"], TOT["vac"]) == (D("180300"), D("3000"), D("183300"), D("480400"), D("-15000"))
    assert (RISK, TOT["eac"] + RISK, TOT["etc"] + RISK, TOT["B"] - (TOT["eac"] + RISK)) == (D("18500"), D("498900"), D("201800"), D("-33500"))
    # the 'different method' figure in the prose
    alt = r2(TOT["AC"] * TOT["B"] / TOT["ev"])
    assert alt == D("364751.48")
    for s in ("297,100.00 × 465,400.00 / 379,080.96 = 364,751.48", "sum 180,300", "183,300", "480,400", "498,900.00", "201,800.00", "\u221233,500.00",
              "477,400.00", "12,500.00", "6,000.00", "18,500.00", "\u221215,000.00"):
        assert s in TEXT, s
    assert "Open commitments: Earthworks max(82,000 \u2212 51,000, 0) = 31,000; Concrete 99,000; Reinforcement 19,500; Precast 16,800; Preliminaries 14,000" in TEXT
    assert [P[k]["open"] for k in P] == [D(31000), D(99000), D(19500), D(16800), D(14000)]
    assert [k for k, p in P.items() if p["unc"] > 0] == ["P-EXC"]
    # sum of rounded line EVs (spec) vs rounding the unrounded sum
    unrounded = sum(D(r["budget_eur"]) * (D(r["qty_installed"]) / D(r["qty_budget"]) if r["progress_basis"] == "quantity" else D(r["progress_basis"].split("_")[1])) for r in PK)
    assert r2(unrounded) == D("379080.95") and TOT["ev"] == D("379080.96")


def test_their_calc_produces_the_independent_figures():
    t = theirs()
    c = lambda x: int(r2(x) * 100)
    for r in t["packages"]:
        p = P[r["package"]]
        assert (r["ev_cents"], r["cpi"], r["open_commitment_cents"], r["uncommitted_budget_cents"], r["etc_commit_cents"], r["eac_commit_cents"],
                r["eac_cpi_cents"], r["vac_commit_cents"]) == (c(p["ev"]), str(p["cpi"]), c(p["open"]), c(p["unc"]), c(p["etc"]), c(p["eac"]),
                                                               c(p["eac_cpi"]), c(p["vac"])), r["package"]
        assert r["flag"] == p["flag"] and (r["divergence"] == f"{p['div']}%"), r["package"]
    T = t["totals"]
    assert (T["budget_cents"], T["committed_cents"], T["invoiced_cents"], T["ev_cents"], T["etc_commit_cents"], T["eac_commit_cents"], T["eac_cpi_cents"],
            T["vac_commit_cents"], T["risks_cents"], T["eac_commit_with_risks_cents"], T["etc_commit_with_risks_cents"], T["vac_commit_with_risks_cents"]) == tuple(
        c(x) for x in (TOT["B"], TOT["C"], TOT["AC"], TOT["ev"], TOT["etc"], TOT["eac"], TOT["eac_cpi"], TOT["vac"], RISK, TOT["eac"] + RISK, TOT["etc"] + RISK,
                       TOT["B"] - TOT["eac"] - RISK))
    assert t["flagged"] == ["P-EXC", "P-CON", "P-RFT", "P-PRM"]
    assert [(x["risk_id"], x["allowance_cents"]) for x in t["risks"]] == [("R-VO07", 1250000), ("R-WX", 600000)]
    assert calc.check_forecast(t) == []


def test_flag_boundary_and_refusals_agree_with_the_stated_rule():
    """Spec says 'diverge by more than 10% of budget'; calc flags at >= 10%. Not exercised by the demo (no package sits at exactly 10%)."""
    assert all(p["div"] != D("10.00") for p in P.values())
    row = dict(PK[3])                                                   # P-PRE, divergence 0
    row.update(budget_eur="100.00", committed_eur="100.00", invoiced_eur="50.00", qty_budget="10", qty_installed="5")
    base = calc.compute_package(row)
    assert base["flag"] is False
    row.update(committed_eur="110.00")                                  # EAC_commit 110, EAC_cpi 100 -> exactly 10% of budget
    edge = calc.compute_package(row)
    assert edge["divergence"] == "10.00%" and edge["flag"] is True      # '>= 10%' in calc; spec wording is 'more than 10%'
    z = dict(PK[0]); z.update(qty_installed="0")
    assert calc.compute_package(z)["eac_cpi_cents"] is None             # zero installed: no CPI forecast, never invented


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "specs/qs-office/budget-against-forecast.md:115 vs calc.py compute_package",
     "spec: flag where forecasts 'diverge by more than 10% of budget'; calc flags at |EAC_commit - EAC_cpi| / budget >= 10%",
     "identical on the demo (no package at exactly 10.00%); a package at exactly 10% would be flagged by calc and not by the spec wording"),
    ("ambiguity", "…md:93 (EV sum 379,080.96)",
     "portfolio EV is the sum of the line EVs each rounded to cents (379,080.96); rounding the unrounded sum gives 379,080.95",
     "spec states 'portfolio figures are sums of the lines' so 379,080.96 is the consistent figure; calc sums rounded lines (same)"),
    ("wording", "…md:78 vs fixtures/packages.csv:6", "spec P-PRM row has unit cell ' ' (a space); fixture has an empty unit", "no figure effect"),
    ("wording", "…md:93 'Packages' totals row vs calc",
     "'—' for CPI total; calc has no portfolio CPI", "consistent: spec never defines a portfolio CPI"),
]


def test_inventory_is_real():
    assert NUMBER_MISMATCHES == []
    assert "diverge by more than 10% of budget" in TEXT
    assert theirs()["totals"]["ev_cents"] == 37908096
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
