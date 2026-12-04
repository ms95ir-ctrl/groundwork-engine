"""Independent cross-check of qs-office.monthly-valuation-check (Quantities-and-cost seat).

Procurement seat. Their calc.py and fixtures are an unchanged copy; nothing here edits them.
All expected figures are recomputed here with Decimal from the CSV inputs printed in the spec
(specs/qs-office/monthly-valuation-check.md "Synthetic demo / Input"), using the spec's stated
rules (line = quantity x rate, retention 5% of gross, materials-on-site replace the previous figure,
amount due = net - previous certified net, round half up to 2 dp). Not copied from their tests.

Source of the imported files (unchanged):
  branch seat/quantities-cost/engine
  commit 8d6f20d (2026-12-03 02:19:15 +0100 Europe/Berlin); calc.py last changed in
  07089a3f23846e69b00b64c0307d07aed50154e8 (2026-12-03 02:16:24 +0100 Europe/Berlin)
Legal content in the spec (Construction Act, JCT, NEC, VOB/B) is a researched summary, not law.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "qs-office" / "monthly-valuation-check.md"
D = Decimal
_s = importlib.util.spec_from_file_location("procurement_xc_mvc_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

RATE = D("0.05")


def r2(x: Decimal) -> Decimal:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def spec_csv_blocks() -> list[list[dict]]:
    txt = SPEC.read_text()
    demo = txt[txt.index("### Input"):txt.index("### Output")]
    return [list(csv.DictReader(io.StringIO(b))) for b in re.findall(r"```csv\n(.*?)```", demo, re.S)]


WORKS, VOS, MOS = spec_csv_blocks()


def independent() -> dict:
    """Everything recomputed from the spec's CSV rows."""
    out = {"lines": {}}
    heads = {"claimed": [D(0)] * 3, "recommended": [D(0)] * 3, "previous": [D(0)] * 3}
    groups = [(0, WORKS, "item", "rate_eur", "claimed_qty", "measured_qty"),
              (1, VOS, "vo_id", "agreed_rate_or_lump_eur", "claimed_qty", "measured_or_agreed_qty"),
              (2, MOS, "mos_id", "rate_eur", "claimed_qty", "inspected_qty")]
    for gi, rows, idk, ratek, ck, rk in groups:
        for r in rows:
            rate = D(r[ratek])
            v = {"claimed": r2(D(r[ck]) * rate), "recommended": r2(D(r[rk]) * rate), "previous": r2(D(r["prev_certified_qty"]) * rate)}
            out["lines"][r[idk]] = v
            for k in v:
                heads[k][gi] += v[k]
    for k, (w, v, m) in heads.items():
        gross = w + v + m
        ret = r2(gross * RATE)
        out[k] = {"works": w, "variations": v, "materials": m, "gross": gross, "retention": ret, "net": gross - ret}
    out["due_claimed"] = out["claimed"]["net"] - out["previous"]["net"]
    out["due_recommended"] = out["recommended"]["net"] - out["previous"]["net"]
    out["difference"] = out["due_claimed"] - out["due_recommended"]
    gaps = {i: v["claimed"] - v["recommended"] for i, v in out["lines"].items() if v["claimed"] != v["recommended"]}
    out["gaps"] = gaps
    out["gross_gap"] = sum(gaps.values(), D(0))
    out["gap_retention"] = r2(out["gross_gap"] * RATE)
    return out


def spec_table() -> dict:
    """Numbers printed in the spec's Output table, keyed by first column."""
    txt = SPEC.read_text()
    tbl = txt[txt.index("### Output"):]
    rows = {}
    for m in re.finditer(r"^\| (.+?) \| (.+?) \| \*{0,2}([\d,.—]+)\*{0,2} \| \*{0,2}([\d,.—]+)\*{0,2} \| \*{0,2}([\d,.—]+)\*{0,2} \|$", tbl, re.M):
        num = lambda s: None if s == "—" else D(s.replace(",", ""))
        rows[m.group(1)] = {"formula": m.group(2), "claimed": num(m.group(3)), "recommended": num(m.group(4)), "previous": num(m.group(5))}
    return rows


def theirs() -> dict:
    bundle = calc.load_fixture_bundle(HERE / "fixtures")
    return calc.compute_valuation(bundle)


c = lambda cents: D(cents) / 100


def test_their_fixtures_equal_the_spec_inputs():
    b = calc.load_fixture_bundle(HERE / "fixtures")
    assert b["works"] == WORKS and b["variations"] == VOS and b["materials"] == MOS


def test_spec_printed_table_follows_from_its_own_rules():
    t, i, s = spec_table(), independent(), None
    for lid, v in i["lines"].items():
        for k in ("claimed", "recommended", "previous"):
            assert t[lid][k] == v[k], (lid, k)
    for label, key in (("Measured works", "works"), ("Variations", "variations")):
        for k, col in (("claimed", "claimed"), ("recommended", "recommended"), ("previous", "previous")):
            assert t[label][col] == i[col][key], (label, col)
    for col in ("claimed", "recommended", "previous"):
        assert t["Gross valuation"][col] == i[col]["gross"]
        assert t["Retention 5%"][col] == i[col]["retention"]
        assert t["Net after retention"][col] == i[col]["net"]
    assert t["MOS-1"]["recommended"] == D("7425.00")
    assert t["Amount due this period"]["claimed"] == i["due_claimed"] == D("59892.75")
    assert t["Amount due this period"]["recommended"] == i["due_recommended"] == D("55265.30")
    # Prose figures (spec L103-L105)
    assert i["difference"] == D("4627.45")
    assert (i["gaps"]["1.1.10"], i["gaps"]["1.3.15"], i["gaps"]["VO-05"], i["gaps"]["MOS-1"]) == (D("740.00"), D("1480.00"), D("176.00"), D("2475.00"))
    assert set(i["gaps"]) == {"1.1.10", "1.3.15", "VO-05", "MOS-1"}
    assert i["gross_gap"] == D("4871.00") and i["gap_retention"] == D("243.55") and i["gross_gap"] - i["gap_retention"] == D("4627.45")
    assert D("139875.00") + D(0) + D("3300.00") == D("143175.00") == i["previous"]["gross"]
    assert i["previous"]["retention"] == D("7158.75") and i["previous"]["net"] == D("136016.25")
    # Materials replace, not add: previous 2.000 t x 1650 = 3300, not 3300 + current stock
    assert i["previous"]["materials"] == D("3300.00")


def test_their_calc_produces_the_independent_figures():
    i, r = independent(), theirs()
    for col, ours in (("claimed", "claimed"), ("recommended", "recommended"), ("prev", "previous")):
        h = r["heads"][col]
        assert (c(h["measured_works"]), c(h["variations"]), c(h["materials_on_site"]), c(h["gross"]), c(h["retention"]), c(h["net"])) == (
            i[ours]["works"], i[ours]["variations"], i[ours]["materials"], i[ours]["gross"], i[ours]["retention"], i[ours]["net"])
    lines = {l["id"]: l for k in ("works", "variations", "materials") for l in r[k]}
    for lid, v in i["lines"].items():
        assert (c(lines[lid]["claimed_cents"]), c(lines[lid]["recommended_cents"]), c(lines[lid]["prev_cents"])) == (v["claimed"], v["recommended"], v["previous"]), lid
    assert c(r["previous_certified_net_cents"]) == D("136016.25")
    assert c(r["amount_due_claimed_cents"]) == D("59892.75") and c(r["amount_due_recommended_cents"]) == D("55265.30")
    assert c(r["difference_cents"]) == D("4627.45")
    assert {g["id"]: c(g["gap_cents"]) for g in r["gap_lines"]} == i["gaps"]
    assert c(r["gross_gap_cents"]) == D("4871.00") and c(r["retention_on_gap_cents"]) == D("243.55")
    assert calc.check_valuation(r) == []
    assert r["retention_rate"] == "0.05"
    f = {l["id"]: l["formula"] for k in ("works", "variations", "materials") for l in r[k]}
    assert f["1.1.10"] == "980 × 18.50 = 18,130.00" and f["1.3.15"] == "38.400 × 1,850.00 = 71,040.00"
    assert f["2.1.05"] == "8 × 4,200.00 = 33,600.00" and f["VO-05"] == "32 × 22.00 = 704.00" and f["MOS-1"] == "4.500 × 1,650.00 = 7,425.00"


def test_record_carries_the_spec_amounts_and_stays_a_draft():
    r = theirs()
    rec = calc.build_record(r, calc.load_fixture_bundle(HERE / "fixtures")["project"])
    assert rec["status"] == "draft" and "Not a certificate" in rec["notice"]
    assert c(rec["recommended_amount_due_cents"]) == D("55265.30") and c(rec["difference_cents"]) == D("4627.45")


def test_refuses_missing_rate_or_previous_certificate():
    import pytest
    b = calc.load_fixture_bundle(HERE / "fixtures")
    b["works"] = [dict(b["works"][0], rate_eur="")] + b["works"][1:]
    with pytest.raises(calc.CalcRefusal):
        calc.compute_valuation(b)
    b = calc.load_fixture_bundle(HERE / "fixtures")
    b["works"] = [dict(b["works"][0], prev_certified_qty="")] + b["works"][1:]
    with pytest.raises(calc.CalcRefusal):
        calc.compute_valuation(b)


# Wording / ambiguity inventory (no number differs). Passing, not xfail; each entry is re-verified below.
WORDING_DIFFS = [
    ("wording", "specs/qs-office/monthly-valuation-check.md:94 vs calc.py:88",
     "VO-03 formula 'agreed lump sum 1,850.00'", "'1 × 1,850.00 = 1,850.00'"),
    ("wording", "…md:93,96,98-101 (aggregate rows 'sum of the four lines', 'VO-03 + VO-05', '0.05 × gross')",
     "aggregate-row formulas are prose", "calc.py:134-139 'formulas' dict: 'measured works + variations + materials on site', '0.05 × gross', 'gross − retention', 'net − previous certified net'"),
    ("wording", "…md:103 vs calc.py:117",
     "gap formulas written '40 m³ × 18.50', '0.800 t × 1,850.00', '8 m³ × 22.00', '1.500 t × 1,650.00' (quantity difference first)",
     "'(1020 − 980) × 18.50', '(39.200 − 38.400) × 1,850.00', '(40 − 32) × 22.00', '(6.000 − 4.500) × 1,650.00' (units omitted, difference not pre-computed)"),
    ("wording", "…md:87 vs calc.py", "money shown without symbol in table cells (e.g. 18,130.00)", "calc.eur() adds the euro sign: '€55,265.30'"),
]
AMBIGUITIES = [
    ("ambiguity", "specs/qs-office/monthly-valuation-check.md:52",
     "figures 'computed by /workspace/qc-workflows/_demo/compute.py'", "that script is not in this repo, so the spec's 'nothing was typed by hand' cannot be re-run; this test recomputes independently instead"),
    ("ambiguity", "…md:46",
     "QS may 'change a measured or inspected quantity' at sign-off", "spec does not say whether the figures are then re-run in code; calc has no re-run entry point other than calling compute_valuation again"),
    ("ambiguity", "…md:50 vs 99",
     "'Retention: 5% of gross' with no rounding rule for retention", "calc rounds retention half-up to the cent (cents(gross × rate)); all demo values are exact so nothing differs here"),
]


def test_wording_inventory_is_real_and_has_no_number_diff():
    r = theirs()
    f = {l["id"]: l["formula"] for k in ("works", "variations", "materials") for l in r[k]}
    assert f["VO-03"] == "1 × 1,850.00 = 1,850.00" and "lump sum" not in f["VO-03"]
    assert r["formulas"] == {"gross": "measured works + variations + materials on site", "retention": "0.05 × gross",
                             "net": "gross − retention", "amount_due": "net − previous certified net"}
    assert {g["id"]: g["formula"] for g in r["gap_lines"]}["1.1.10"] == "(1020 − 980) × 18.50"
    assert calc.eur(r["amount_due_recommended_cents"]) == "€55,265.30"
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_DIFFS + AMBIGUITIES)
