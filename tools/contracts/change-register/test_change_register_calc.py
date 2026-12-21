"""Reproduces the synthetic demo of spec 01 (change register) exactly."""
import json
from pathlib import Path

from lib.common import load

calc = load("change-register", "calc")
F = Path(__file__).parent / "fixtures"
RATES, PROD = (F / "rates.csv").read_text(), (F / "productivity.csv").read_text()
CANDS = json.loads((F / "candidates.json").read_text())["candidates"]


def run():
    return calc.calculate_register(CANDS, RATES, PROD)


def test_spec_rows():
    r = {x["change_id"]: x for x in run()["rows"]}
    assert r["CR-001"]["amount_eur"] == "34,000.00" and r["CR-001"]["duration_wd"] == "5.00"
    assert r["CR-002"]["amount_eur"] == "7,500.00" and r["CR-002"]["duration_wd"] == "3.00"
    assert r["CR-001"]["rate"] == "850.00 /m" and r["CR-002"]["rate"] == "1,250.00 /nr"
    assert r["CR-001"]["quantity"] == "40 m" and r["CR-002"]["quantity"] == "6 nr"
    assert r["CR-001"]["status"] == r["CR-002"]["status"] == "estimate_ready"


def test_cr003_not_calculated():
    r = {x["change_id"]: x for x in run()["rows"]}["CR-003"]
    assert r["amount_eur"] is None and r["duration_wd"] is None
    assert r["amount_reason"] == "no quantity and no rate"
    assert r["duration_reason"] == "no productivity input"
    assert r["status"] == "estimate_incomplete"


def test_total_excludes_cr003():
    res = run()
    assert res["total_eur"] == "41,500.00" and res["total_rows"] == ["CR-001", "CR-002"]
    assert "34,000.00 + 7,500.00 = 41,500.00 EUR" in " ".join(res["workings"])


def test_check_replay_and_render():
    res = run()
    chk = calc.check_register(res, CANDS, RATES, PROD)
    assert chk["arithmetic_replay_matches"] and chk["rows_not_calculated"] == ["CR-003"]
    assert chk["unit_mismatches"] == [] and chk["duplicate_sources"] == []
    out = calc.render_register(res, "2026-03-20", "Europe/Berlin")
    assert "not a legal determination" in out and "Example dates" in out
    assert "not calculated — no quantity and no rate" in out
    for r in res["rows"]:
        assert r["status"] not in ("pursue", "do_not_pursue")


def test_unit_mismatch_not_converted():
    c = [dict(CANDS[0], unit="km")]
    r = calc.calculate_register(c, RATES, PROD)["rows"][0]
    assert r["amount_eur"] is None and r["unit_mismatch"] and "unit mismatch" in r["amount_reason"]
