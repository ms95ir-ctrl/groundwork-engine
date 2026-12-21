"""Reproduces the spec's synthetic demo (PR #70 sketch 03, SYN-Willow Reach Outfall) exactly."""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("qs_qr_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calc)


@pytest.fixture(scope="module")
def res():
    return calc.compute_reconciliation(calc.load_fixture_bundle())


def row(res, item):
    return next(r for r in res["rows"] if r["item"] == item)


def test_nine_rows_five_need_decision(res):
    assert res["summary"] == {"rows": 9, "needs_decision": 5, "within": 4}
    assert res["needs_decision"] == ["1.1.10", "3.1.10", "3.2.05", "4.1.10", "4.2.05"]


def test_every_row_prints_method_none(res):
    assert [r["method"] for r in res["rows"]] == ["none"] * 9


def test_excavation_complete(res):
    p = row(res, "1.1.10")["pairs"]
    assert (p["design_vs_bill"]["diff"], p["design_vs_bill"]["pct"], p["design_vs_bill"]["verdict"]) == ("-190.00", "-15.83%", "outside_tolerance")
    assert p["design_vs_bill"]["cause"] == "unexplained" and p["design_vs_bill"]["price_band_flag"] is True
    assert (p["installed_vs_design"]["diff"], p["installed_vs_design"]["pct"], p["installed_vs_design"]["verdict"]) == ("-30.00", "-2.97%", "outside_tolerance")
    assert (p["installed_vs_bill"]["diff"], p["installed_vs_bill"]["pct"]) == ("-220.00", "-18.33%")
    assert p["installed_vs_bill"]["price_band_flag"] is True


def test_in_progress_is_remaining_work_not_a_tolerance_test(res):
    p = row(res, "1.2.20")["pairs"]
    assert (p["design_vs_bill"]["pct"], p["design_vs_bill"]["verdict"]) == ("-0.47%", "within_tolerance")  # 0.46875% < 0.5%
    assert (p["installed_vs_design"]["remaining"], p["installed_vs_design"]["verdict"], p["installed_vs_design"]["pct"]) == ("38.50", "in_progress", "-12.09%")
    assert (p["installed_vs_bill"]["remaining"], p["installed_vs_bill"]["pct"]) == ("40.00", "-12.50%")
    t = row(res, "1.3.15")["pairs"]
    assert (t["design_vs_bill"]["diff"], t["design_vs_bill"]["pct"], t["design_vs_bill"]["verdict"]) == ("-0.200", "-0.48%", "within_tolerance")
    assert (t["installed_vs_design"]["remaining"], t["installed_vs_bill"]["remaining"]) == ("3.400", "3.600")
    assert (t["installed_vs_design"]["pct"], t["installed_vs_bill"]["pct"]) == ("-8.13%", "-8.57%")
    c = row(res, "2.1.05")["pairs"]
    assert (c["installed_vs_design"]["remaining"], c["installed_vs_bill"]["pct"], c["design_vs_bill"]["band"]) == ("4", "-33.33%", "exact")


def test_headwall_outside_band_inside_price_band(res):
    p = row(res, "3.1.10")["pairs"]
    assert (p["design_vs_bill"]["diff"], p["design_vs_bill"]["pct"], p["design_vs_bill"]["verdict"]) == ("0.62", "3.10%", "outside_tolerance")
    assert p["design_vs_bill"]["price_band_flag"] is False
    assert p["installed_vs_design"]["verdict"] == "within_tolerance"
    assert p["installed_vs_bill"]["verdict"] == "outside_tolerance" and p["installed_vs_bill"]["price_band_flag"] is False


def test_count_cause(res):
    p = row(res, "3.2.05")["pairs"]
    assert (p["installed_vs_design"]["diff"], p["installed_vs_design"]["pct"], p["installed_vs_design"]["cause"]) == ("-1", "-6.25%", "count")
    assert p["installed_vs_bill"]["verdict"] == "outside_tolerance" and p["design_vs_bill"]["verdict"] == "within_tolerance"


def test_missing_design_is_not_zero(res):
    r = row(res, "4.1.10")
    assert r["pairs"]["design_vs_bill"]["verdict"] == "no_design_content"
    assert r["pairs"]["design_vs_bill"]["pct"] is None
    assert r["pairs"]["installed_vs_design"]["verdict"] == "no_data"
    assert r["pairs"]["installed_vs_bill"]["verdict"] == "not_started"


def test_design_with_no_bill_item(res):
    r = row(res, "4.2.05")
    assert r["pairs"]["design_vs_bill"]["verdict"] == "extra_element" and r["pairs"]["design_vs_bill"]["pct"] is None
    assert (r["pairs"]["installed_vs_design"]["remaining"], r["pairs"]["installed_vs_design"]["verdict"]) == ("12.00", "not_started")
    assert r["pairs"]["installed_vs_bill"]["verdict"] == "extra_element"


def test_clean_row(res):
    r = row(res, "5.1.10")
    assert not r["needs_decision"]
    assert all(p["verdict"] == "within_tolerance" for p in r["pairs"].values())


def test_identities_hold(res):
    assert calc.check_reconciliation(res) == []


def test_unknown_unit_refused():
    b = calc.load_fixture_bundle()
    b["items"][0]["unit"] = "ft"
    with pytest.raises(calc.CalcRefusal):
        calc.compute_reconciliation(b)


def test_remaining_work_on_in_progress_and_not_started(res):
    """Spec: remaining work is computed for in-progress and not-started installed pairs, not a tolerance test."""
    by = {w["item"]: w for w in res["remaining_work"]}
    assert list(by) == ["1.2.20", "1.3.15", "2.1.05", "4.2.05"]
    assert by["1.2.20"]["status"] == "in_progress"
    assert [(x["against"], x["remaining"]) for x in by["1.2.20"]["pairs"]] == [("design", "38.50"), ("bill", "40.00")]
    assert [(x["against"], x["remaining"]) for x in by["1.3.15"]["pairs"]] == [("design", "3.400"), ("bill", "3.600")]
    assert [(x["against"], x["remaining"]) for x in by["2.1.05"]["pairs"]] == [("design", "4"), ("bill", "4")]
    assert by["4.2.05"]["status"] == "not_started"
    assert [(x["against"], x["remaining"]) for x in by["4.2.05"]["pairs"]] == [("design", "12.00")]
    assert "4.1.10" not in by  # no installed quantity, so no remaining figure
