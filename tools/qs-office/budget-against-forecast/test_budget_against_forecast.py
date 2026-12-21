"""Reproduces the spec's synthetic demo (PR #71 sketch 02, SYN-Willow Reach Outfall) exactly."""
import importlib.util
from pathlib import Path

import pytest

HERE = Path(__file__).parent
spec = importlib.util.spec_from_file_location("qs_baf_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(calc)


@pytest.fixture(scope="module")
def res():
    return calc.compute_forecast(calc.load_fixture_bundle())


def pk(res, code):
    return next(p for p in res["packages"] if p["package"] == code)


def test_package_ev(res):
    assert [pk(res, c)["ev_cents"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        6941667, 18375000, 7131429, 3360000, 2100000]
    assert res["totals"]["ev_cents"] == 37908096  # 379,080.96


def test_cpi(res):
    assert [pk(res, c)["cpi"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        "1.3611", "1.4583", "1.2190", "1.0000", "0.7500"]


def test_commitment_forecast(res):
    assert [pk(res, c)["etc_commit_cents"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        3400000, 9900000, 1950000, 1680000, 1400000]
    assert [pk(res, c)["eac_commit_cents"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        8500000, 22500000, 7800000, 5040000, 4200000]
    assert [pk(res, c)["vac_commit_cents"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        0, -1500000, 0, 0, 0]


def test_cpi_style_forecast(res):
    assert [pk(res, c)["eac_cpi_cents"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        6244898, 14400000, 6398438, 5040000, 5600000]


def test_flags(res):
    assert [pk(res, c)["divergence"] for c in ("P-EXC", "P-CON", "P-RFT", "P-PRE", "P-PRM")] == [
        "26.53%", "38.57%", "17.97%", "0.00%", "33.33%"]
    assert res["flagged"] == ["P-EXC", "P-CON", "P-RFT", "P-PRM"]


def test_totals(res):
    t = res["totals"]
    assert t["budget_cents"] == 46540000
    assert t["committed_cents"] == 47740000
    assert t["invoiced_cents"] == 29710000
    assert t["etc_commit_cents"] == 18330000
    assert t["eac_commit_cents"] == 48040000
    assert t["eac_cpi_cents"] == 37683336
    assert t["vac_commit_cents"] == -1500000


def test_risks(res):
    t = res["totals"]
    assert [r["allowance_cents"] for r in res["risks"]] == [1250000, 600000]
    assert all(r["status"] == "unaccepted" for r in res["risks"])
    assert t["risks_cents"] == 1850000
    assert t["eac_commit_with_risks_cents"] == 49890000
    assert t["etc_commit_with_risks_cents"] == 20180000
    assert t["vac_commit_with_risks_cents"] == -3350000


def test_identities(res):
    assert calc.check_forecast(res) == []


def test_zero_invoiced_refuses_cpi():
    b = calc.load_fixture_bundle()
    b["packages"][0]["invoiced_eur"] = "0"
    r = calc.compute_forecast(b)
    p = r["packages"][0]
    assert p["cpi"] is None and p["eac_cpi_cents"] is None and p["flag"] is False


def test_missing_progress_refused():
    b = calc.load_fixture_bundle()
    b["packages"][0]["qty_installed"] = ""
    with pytest.raises(calc.CalcRefusal):
        calc.compute_forecast(b)


def test_cpi_total_refused_when_any_package_refused():
    b = calc.load_fixture_bundle()
    b["packages"][0]["invoiced_eur"] = "0"
    assert calc.compute_forecast(b)["totals"]["eac_cpi_cents"] is None
