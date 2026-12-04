"""Reproduces the synthetic demo of spec 03 (delay claim build-up) exactly."""
import json
from pathlib import Path

from lib.common import load

calc = load("delay-claim-build-up", "calc")
F = Path(__file__).parent / "fixtures"


def run(**over):
    ev = dict(json.loads((F / "event.json").read_text()), **over)
    return calc.calculate_case((F / "programme.csv").read_text(), ev, (F / "cost-rates.csv").read_text(),
                               (F / "SITE-044.csv").read_text())


def test_time_impact_exact():
    r = run()
    ti = r["time_impact"]
    rows = {x["activity_id"]: x for x in ti["rows"]}
    assert (rows["C"]["planned_start"], rows["C"]["planned_finish"]) == ("2026-06-01", "2026-06-19")
    assert (rows["C"]["impacted_start"], rows["C"]["impacted_finish"]) == ("2026-06-15", "2026-07-03")
    assert (rows["E"]["planned_start"], rows["E"]["planned_finish"]) == ("2026-06-22", "2026-07-03")
    assert (rows["E"]["impacted_start"], rows["E"]["impacted_finish"]) == ("2026-07-06", "2026-07-17")
    assert [k for k, v in rows.items() if not v["changed"]] == ["A", "B", "D"]
    assert (ti["planned_completion"], ti["impacted_completion"]) == ("2026-07-03", "2026-07-17")
    assert ti["eot_working_days"] == 10 and ti["calendar_span_days"] == 14
    assert r["event_window_working_days"] == 10 and r["baseline_replays_planned_dates"]


def test_cost_sheet_exact():
    r = run()
    L = {l["line"]: l for l in r["cost_lines"]}
    assert L["Time-related site preliminaries"]["amount_eur"] == "11,500.00"
    assert L["80t crane standing"]["amount_eur"] == "3,600.00" and L["80t crane standing"]["qty"] == "2 wd"
    assert L["Head-office overhead"]["amount_eur"] == "not calculated"
    assert L["Disruption"]["amount_eur"] == "not calculated"
    assert r["total_eur"] == "15,100.00"
    assert r["total_lines"] == ["Time-related site preliminaries", "80t crane standing"]


def test_check_and_render():
    r = run()
    chk = calc.check_case(r, "")
    assert chk["ok"] and chk["total_equals_sum_of_calculated_lines"]
    inp = json.loads((F / "case-input.json").read_text())
    out = calc.render_case(r, inp, "2026-06-15", "Europe/Berlin")
    assert "Concurrent delay | not assessed" in out and "Example dates" in out
    assert "not a legal finding of entitlement" in out and "not a second EOT" in out
    assert "not assessed as a legal step; the notice workflow shows a draft only" in out


def test_holiday_not_loaded_4_june_is_working_day():
    from datetime import date
    assert calc.is_wd(date(2026, 6, 4))


def test_fail_closed_window_outside_activity():
    r = run(window_start="2026-08-03", window_finish="2026-08-07")
    assert r["time_impact"]["status"] == "not calculated" and r["total_eur"] is None


def test_weak_record_is_flagged_and_numbers_are_unchanged():
    """Spec Check step: the agent may flag a weak record, not change a number."""
    r = run()
    weak = calc.weak_records(r)
    assert any("Head-office overhead" in w for w in weak)
    assert any("Disruption" in w for w in weak)
    assert r["total_eur"] == "15,100.00"  # coded total unchanged
    # Synthetic: standing days are on file but the crane rate is missing. EOT and prelims stay put.
    ev = json.loads((F / "event.json").read_text())
    rates = "\n".join(l for l in (F / "cost-rates.csv").read_text().splitlines() if "crane" not in l.lower())
    thin = calc.calculate_case((F / "programme.csv").read_text(), ev, rates, (F / "SITE-044.csv").read_text())
    w2 = calc.weak_records(thin)
    assert any("crane" in w.lower() or "standing" in w.lower() for w in w2)
    assert thin["time_impact"]["eot_working_days"] == 10
    assert any(l["line"] == "Time-related site preliminaries" and l["amount_eur"] == "11,500.00" for l in thin["cost_lines"])
    assert thin["total_eur"] == "11,500.00"


def test_weak_record_finding_is_raised_on_the_demo_case():
    from tools.contracts import run_demo
    status, ctx, at = run_demo.run("delay-claim-build-up", {}, log=lambda *_: None)
    assert (status, at) == ("waiting", "review")
    titles = [f.title for f in ctx.findings]
    assert titles.count("Weak record") >= 2
    assert ctx.results["calculate"]["total_eur"] == "15,100.00"
    details = " ".join(f.detail for f in ctx.findings if f.title == "Weak record")
    assert "coded numbers are not changed" in details
    assert "Head-office" in details and "Disruption" in details
