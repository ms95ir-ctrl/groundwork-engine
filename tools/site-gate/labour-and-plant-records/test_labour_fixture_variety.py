"""New synthetic labour-and-plant-records fixture cases (brief 4 Dec, spare queue F). Totals come from calc.py."""
from decimal import Decimal as D
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from _load import load

calc = load("labour-and-plant-records", "calc.py", "sg_labour_calc")


def _reg(week: str, delay=None):
    labour = calc.rows((calc.FIXTURES / f"labour-rows-{week}.csv").read_text())
    plant = calc.rows((calc.FIXTURES / f"plant-rows-{week}.csv").read_text())
    qty = calc.rows((calc.FIXTURES / f"week-quantities-{week}.csv").read_text())
    reg = calc.compute_register(labour, plant, qty, delay)
    return labour, plant, qty, reg, calc.check_register(reg)


def _labour_hours(labour):
    total = D(0)
    by_trade = {}
    for r in labour:
        if r["hours_each"] in ("", None) or r["people"] in ("", None):
            continue
        h = calc.hours_from(r["hours_each"], r.get("hours_unit"))
        row = int(r["people"]) * h
        total += row
        key = (r["trade"], r["party"], r["activity"])
        by_trade[key] = by_trade.get(key, D(0)) + row
    return total, by_trade


def _plant_hours(plant):
    op = idle = D(0)
    for r in plant:
        op += calc.hours_from(r["operating_h"], r.get("operating_unit"))
        idle += calc.hours_from(r["idle_h"], r.get("idle_unit"))
    return op, idle


def test_hours_from_converts_minutes_and_leaves_hours_alone():
    assert calc.hours_from("8") == D(8)
    assert calc.hours_from("8", "h") == D(8)
    assert calc.hours_from("480", "min") == D(8)
    assert calc.hours_from("60", "minutes") == D(1)
    assert calc.hours_from("90", "min") == D("1.5")


def test_overtime_and_night_shift_totals_from_calc():
    labour, plant, qty, reg, flags = _reg("2027-W29")
    week_h, by_trade = _labour_hours(labour)
    op, idle = _plant_hours(plant)
    assert reg["register_id"] == "LPR-2027-W29"
    assert reg["period"] == ("2027-07-19", "2027-07-23")
    assert reg["week_hours"] == week_h
    # 8 people × 10 h overtime × 5 days; 6 people × 12 h night × 5 days; 2 × 8 × 5
    assert by_trade[("Steel fixers", "Bauhof Nord GmbH", "Rebar soffit Shaft 4")] == D(8) * D(10) * 5
    assert by_trade[("Miners", "Al-Nahr Civil LLC", "Pipe jacking Drive 4")] == D(6) * D(12) * 5
    assert by_trade[("Fitters", "Al-Nahr Civil LLC", "Pipe jacking Drive 4")] == D(2) * D(8) * 5
    for t in reg["by_trade"]:
        assert t["hours"] == by_trade[(t["trade"], t["party"], t["activity"])]
    assert (reg["plant_operating"], reg["plant_idle"]) == (op, idle)
    # Wednesday breakdown idle on the MTBM
    mtbm = next(p for p in reg["by_plant"] if p["plant"] == "MTBM")
    assert any(r["date"] == "2027-07-21" and r["reason"] == "breakdown" for r in mtbm["reasons"])
    calc.render_register(reg, flags=flags)


def test_zero_hours_trade_and_plant_shared_across_activities():
    labour, plant, qty, reg, flags = _reg("2027-W30")
    week_h, by_trade = _labour_hours(labour)
    op, idle = _plant_hours(plant)
    assert reg["register_id"] == "LPR-2027-W30"
    assert reg["week_hours"] == week_h
    fitters = next(t for t in reg["by_trade"] if t["trade"] == "Fitters")
    assert fitters["hours"] == D(0)
    assert fitters["people_days"] == 3 * 5  # present each day, zero hours
    assert by_trade[("Fitters", "Al-Nahr Civil LLC", "Pipe jacking Drive 4")] == D(0)
    # same crane, two activities
    crane_rows = [p for p in reg["by_plant"] if p["plant"] == "Mobile crane"]
    assert {p["activity"] for p in crane_rows} == {"Rebar soffit Shaft 4", "Concrete Column A1"}
    assert sum(p["operating"] for p in crane_rows) == op
    assert sum(p["idle"] for p in crane_rows) == idle
    assert any(r["reason"] == "breakdown" for p in crane_rows for r in p["reasons"])
    # jacking has a zero-hours trade only, so rate is 0 / qty
    jack = next(x for x in reg["rates"] if x["activity"] == "Pipe jacking Drive 4")
    assert jack["hours"] == D(0)
    calc.render_register(reg, flags=flags)


def test_mixed_units_minutes_normalised_to_hours():
    labour, plant, qty, reg, flags = _reg("2027-W31")
    week_h, by_trade = _labour_hours(labour)
    op, idle = _plant_hours(plant)
    assert reg["register_id"] == "LPR-2027-W31"
    assert reg["week_hours"] == week_h
    # miners: 6 people × 480 min (= 8 h) × 5 days
    assert by_trade[("Miners", "Al-Nahr Civil LLC", "Pipe jacking Drive 4")] == D(6) * calc.hours_from("480", "min") * 5
    assert by_trade[("Steel fixers", "Bauhof Nord GmbH", "Rebar soffit Shaft 4")] == D(8) * calc.hours_from("8", "h") * 5
    assert (reg["plant_operating"], reg["plant_idle"]) == (op, idle)
    # 420 min operating + 60 min idle, five days
    mtbm = next(p for p in reg["by_plant"] if p["plant"] == "MTBM")
    assert mtbm["operating"] == calc.hours_from("420", "min") * 5
    assert mtbm["idle"] == calc.hours_from("60", "min") * 5
    calc.render_register(reg, flags=flags)


def test_night_shift_crossing_midnight_is_split_across_dates():
    """Miners 22:00–06:00 on Monday are 2 h on Monday and 6 h on Tuesday, from calc.split_shift."""
    parts = calc.split_shift("2027-08-16", "22:00", "06:00")
    assert parts == [("2027-08-16", D(2)), ("2027-08-17", D(6))]
    assert sum((h for _, h in parts), D(0)) == D(8)
    labour, plant, qty, reg, flags = _reg("2027-W33")
    # expand the source rows the same way compute_register does, then total with hours_from
    expanded, splits = calc.expand_labour_rows(labour)
    week_h, by_trade = _labour_hours(expanded)
    op, idle = _plant_hours(plant)
    assert len(splits) == 1
    assert splits[0]["parts"] == parts
    assert reg["register_id"] == "LPR-2027-W33"
    assert reg["period"] == ("2027-08-16", "2027-08-20")
    assert reg["week_hours"] == week_h
    miners = next(t for t in reg["by_trade"] if t["trade"] == "Miners")
    # 6 people x 2 h Mon + 6 x 6 h Tue + 6 x 8 h Wed–Fri
    mon, tue = parts[0][1], parts[1][1]
    expected_miners = D(6) * mon + D(6) * tue + D(6) * D(8) * 3
    assert miners["hours"] == expected_miners == by_trade[("Miners", "Al-Nahr Civil LLC", "Pipe jacking Drive 4")]
    assert miners["people_by_date"]["2027-08-16"] == 6
    assert miners["people_by_date"]["2027-08-17"] == 6
    assert "2027-08-16" in reg["days"] and "2027-08-17" in reg["days"]
    steel = next(t for t in reg["by_trade"] if t["trade"] == "Steel fixers")
    assert steel["hours"] == D(8) * D(8) * 5
    assert (reg["plant_operating"], reg["plant_idle"]) == (op, idle)
    assert "shift_crosses_midnight" in [f["code"] for f in flags]
    calc.render_register(reg, flags=flags)
