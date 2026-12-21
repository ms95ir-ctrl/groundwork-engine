"""Reproduces the spec's synthetic demo (PR #72 sketch 01, SYN-Willow Reach Outfall) exactly."""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


calc = _load("qs_mvc_calc", "calc.py")


@pytest.fixture(scope="module")
def result():
    return calc.compute_valuation(calc.load_fixture_bundle())


def test_headline_numbers(result):
    assert result["amount_due_claimed_cents"] == 5989275      # €59,892.75
    assert result["amount_due_recommended_cents"] == 5526530  # €55,265.30
    assert result["difference_cents"] == 462745               # €4,627.45
    assert result["previous_certified_net_cents"] == 13601625  # €136,016.25


def test_mos1_held_at_inspected_quantity(result):
    mos = result["materials"][0]
    assert mos["id"] == "MOS-1"
    assert mos["recommended_cents"] == 742500   # 4.500 t × 1,650.00
    assert mos["claimed_cents"] == 990000
    assert mos["prev_cents"] == 330000
    assert mos["formula"] == "4.500 × 1,650.00 = 7,425.00"


def test_line_values(result):
    rec = {l["id"]: l["recommended_cents"] for l in result["works"] + result["variations"]}
    assert rec == {"1.1.10": 1813000, "1.2.20": 6860000, "1.3.15": 7104000, "2.1.05": 3360000,
                   "VO-03": 185000, "VO-05": 70400}
    claimed = {l["id"]: l["claimed_cents"] for l in result["works"] + result["variations"]}
    assert claimed["1.1.10"] == 1887000 and claimed["1.3.15"] == 7252000 and claimed["VO-05"] == 88000
    assert {l["id"]: l["prev_cents"] for l in result["works"]}["1.1.10"] == 1387500


def test_heads_and_retention(result):
    h = result["heads"]
    assert (h["claimed"]["measured_works"], h["recommended"]["measured_works"], h["prev"]["measured_works"]) == (19359000, 19137000, 13987500)
    assert (h["claimed"]["variations"], h["recommended"]["variations"], h["prev"]["variations"]) == (273000, 255400, 0)
    assert (h["claimed"]["gross"], h["recommended"]["gross"], h["prev"]["gross"]) == (20622000, 20134900, 14317500)
    assert (h["claimed"]["retention"], h["recommended"]["retention"], h["prev"]["retention"]) == (1031100, 1006745, 715875)
    assert (h["claimed"]["net"], h["recommended"]["net"], h["prev"]["net"]) == (19590900, 19128155, 13601625)


def test_gap_explanation(result):
    gaps = {g["id"]: g["gap_cents"] for g in result["gap_lines"]}
    assert gaps == {"1.1.10": 74000, "1.3.15": 148000, "VO-05": 17600, "MOS-1": 247500}
    assert result["gross_gap_cents"] == 487100
    assert result["retention_on_gap_cents"] == 24355
    assert result["gross_gap_cents"] - result["retention_on_gap_cents"] == 462745


def test_identities_hold(result):
    assert calc.check_valuation(result) == []


def test_money_formatting():
    assert calc.eur(5526530) == "€55,265.30"
    assert calc.eur(462745) == "€4,627.45"


def test_missing_rate_is_refused():
    b = calc.load_fixture_bundle()
    b["works"][0]["rate_eur"] = ""
    with pytest.raises(calc.CalcRefusal):
        calc.compute_valuation(b)


def test_missing_previous_quantity_is_refused():
    b = calc.load_fixture_bundle()
    b["materials"][0]["prev_certified_qty"] = ""
    with pytest.raises(calc.CalcRefusal):
        calc.compute_valuation(b)


def test_unsupported_figure_detector(result):
    ok = "Recommended amount due is €55,265.30; claimed €59,892.75; MOS-1 4.500 t."
    assert calc.unsupported_figures(ok, result) == []
    assert calc.unsupported_figures("Recommended €55,265.31", result) == ["€55,265.31"]
