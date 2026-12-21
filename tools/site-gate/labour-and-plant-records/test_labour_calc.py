from decimal import Decimal as D
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("labour-and-plant-records", "calc.py", "sg_labour_calc")


def test_spec_demo_numbers():
    r = calc.run_demo()["register"]
    got = [(t["trade"], t["party"], t["people_days"], int(t["hours"])) for t in r["by_trade"]]
    assert got == [("Steel fixers", "Bauhof Nord GmbH", 40, 320), ("Carpenters", "Bauhof Nord GmbH", 10, 80),
                   ("Miners", "Al-Nahr Civil LLC", 30, 240), ("Fitters", "Al-Nahr Civil LLC", 10, 80),
                   ("Carpenters", "Al-Nahr Civil LLC", 58, 464)]
    assert (r["people_days"], r["week_hours"]) == (148, 1184)
    assert {k: int(v) for k, v in r["by_activity"].items()} == {"Rebar soffit Shaft 4": 400, "Pipe jacking Drive 4": 320, "Concrete Column A1": 464}
    assert [int(r["by_party_day"]["Bauhof Nord GmbH"][d]) for d in r["days"]] == [80] * 5
    assert [int(r["by_party_day"]["Al-Nahr Civil LLC"][d]) for d in r["days"]] == [144, 152, 160, 160, 168]
    assert [int(r["day_hours"][d]) for d in r["days"]] == [224, 232, 240, 240, 248]
    assert int(r["party_hours"]["Bauhof Nord GmbH"]) == 400 and int(r["party_hours"]["Al-Nahr Civil LLC"]) == 784
    assert [r["people_by_day"][d] for d in r["days"]] == [28, 29, 30, 30, 31]
    assert r["avg_headcount"] == D("29.6") and r["peak_headcount"] == 31 and r["peak_day"] == "2027-06-18"


def test_plant():
    r = calc.run_demo()["register"]
    got = {p["plant"]: (int(p["operating"]), int(p["idle"])) for p in r["by_plant"]}
    assert got == {"Mobile crane": (39, 1), "MTBM": (35, 5), "Concrete pump": (36, 4)}
    assert (int(r["plant_operating"]), int(r["plant_idle"])) == (110, 10)
    assert r["delay_hours"] == 10


def test_rates():
    r = calc.run_demo()["register"]
    assert [str(x["rate"]) for x in r["rates"]] == ["6.62", "6.50", "5.80"]


def test_flags_agree_with_weekly():
    r = calc.run_demo()
    wk = load("weekly-progress-report", "calc.py", "sg_weekly_calc").run_demo()["week"]["totals"]
    codes = [f["code"] for f in calc.check_register(r["register"], wk)]
    assert "idle_delay_match" in codes and "agrees_with_weekly" in codes


def test_missing_hours_flagged_not_defaulted():
    labour = calc.rows((calc.FIXTURES / "labour-rows-2027-W24.csv").read_text())
    labour[0]["hours_each"] = ""
    plant = calc.rows((calc.FIXTURES / "plant-rows-2027-W24.csv").read_text())
    qty = calc.rows((calc.FIXTURES / "week-quantities-2027-W24.csv").read_text())
    reg = calc.compute_register(labour, plant, qty, 10)
    assert reg["week_hours"] == 1184 - 64
    assert "missing_hours" in [f["code"] for f in calc.check_register(reg)]


def test_report_text():
    rep = calc.run_demo()["report"]
    for s in ("LPR-2027-W24", "1,184", "6.62 h/m²", "6.50 h/m", "5.80 h/m³"):
        assert s in rep


def test_unknown_trade_kept_and_flagged():
    labour = calc.rows((calc.FIXTURES / "labour-rows-2027-W24.csv").read_text())
    labour[0]["trade"] = "Welders"
    plant = calc.rows((calc.FIXTURES / "plant-rows-2027-W24.csv").read_text())
    qty = calc.rows((calc.FIXTURES / "week-quantities-2027-W24.csv").read_text())
    reg = calc.compute_register(labour, plant, qty, 10)
    assert any(t["trade"] == "Welders" and t["hours"] == 64 for t in reg["by_trade"])
    assert "unknown_trade" in [f["code"] for f in calc.check_register(reg)]


def test_hours_sheet_daily_wins():
    r = calc.run_demo()
    sheet = [{"date": "2027-06-16", "party": "Bauhof Nord GmbH", "trade": "Steel fixers", "people": "8", "hours_each": "9"}]
    flags = calc.check_register(r["register"], hours_sheet=sheet)
    assert "hours_sheet_disagrees" in [f["code"] for f in flags]
    # register hours themselves are unchanged
    assert r["register"]["week_hours"] == 1184


def test_c2_flag_in_demo_run():
    out = calc.run_demo()
    assert "agrees_with_weekly" in [f["code"] for f in out["flags"]]
    assert "C2  Register labour 1,184 h and plant 110 + 10 h agree with" in out["report"]


def test_c2_not_emitted_when_weekly_totals_disagree():
    out = calc.run_demo()
    wk = dict(load("weekly-progress-report", "calc.py", "sg_weekly_for_c2").run_demo()["week"]["totals"])
    wk["labour_h"] = wk["labour_h"] + 1
    flags = calc.check_register(out["register"], wk)
    codes = [f["code"] for f in flags]
    assert "weekly_mismatch" in codes and "agrees_with_weekly" not in codes
    rep = calc.render_register(out["register"], flags=flags)
    assert "C2  Register totals do not agree with the weekly progress totals" in rep
