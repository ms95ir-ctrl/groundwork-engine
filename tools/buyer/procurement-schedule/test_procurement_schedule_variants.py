"""Edge-case packs for buyer.procurement-schedule (section F, fixture variety). Synthetic, fictional names only.

Every pack in fixtures/variants/*.json runs through the Engine in mock mode (no key, no model call).
The recorded report next to each pack (<name>.expected.txt) is the code's own output, written by
`GW_REGEN_VARIANTS=1 pytest <this file>`; never typed by hand. Dates asserted below come from calc.py.
"""
import importlib.util
import json
import os
from datetime import date
from pathlib import Path

import pytest

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
VARIANTS = HERE / "fixtures" / "variants"
TID = "buyer.procurement-schedule"
_spec = importlib.util.spec_from_file_location("buyer_ps_calc_variants", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)
NAMES = sorted(p.stem for p in VARIANTS.glob("*.json"))
d_ = date.fromisoformat


def pack(name):
    return json.loads((VARIANTS / f"{name}.json").read_text())


@pytest.fixture
def eng(tmp_path):
    tools = {k: v for k, v in discover().items() if k == TID}
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"), tools)


def run(eng, name):
    rid = eng.start(TID, pack(name))
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    report = next(s for s in d["steps"] if s["step_id"] == "output")["result"]["report"]
    return d, report, [(f["severity"], f["title"]) for f in d["findings"]]


def rows(name):
    res = calc.schedule(pack(name))
    return res, {r["package_id"]: r for r in res["rows"]}


def test_there_are_five_variant_packs():
    assert len(NAMES) == 5


@pytest.mark.parametrize("name", NAMES)
def test_recorded_report_matches_code_output(eng, name):
    _, report, f = run(eng, name)
    path = VARIANTS / f"{name}.expected.txt"
    if os.environ.get("GW_REGEN_VARIANTS") == "1":
        path.write_text(report)
    assert report == path.read_text()
    assert not [t for _, t in f if "did not produce" in t]


def test_order_by_passed_and_zero_float(eng):
    name = "order-by-passed-and-zero-float"
    res, r = rows(name)
    lift, glaz, rebar = r["PKG-LF-01"], r["PKG-GL-01"], r["PKG-RB-01"]
    assert (lift["order_by"], lift["design_release_by"], lift["order_by_days_from_as_of"]) == (d_("2026-10-12"), d_("2026-09-21"), -91)
    assert (glaz["order_by"], glaz["design_release_by"], glaz["order_by_days_from_as_of"]) == (d_("2027-01-01"), d_("2026-12-18"), -10)
    assert lift["overdue"] and glaz["overdue"] and not rebar["overdue"]
    # zero float: the latest on-site date is the need-by date itself
    assert lift["latest_on_site"] == lift["need_by"] and glaz["latest_on_site"] == glaz["need_by"]
    # zero design days: design release and order-by fall on the same day
    assert rebar["design_release_by"] == rebar["order_by"] == d_("2027-03-24")
    assert [x["package_id"] for x in res["rows"]] == ["PKG-LF-01", "PKG-GL-01", "PKG-RB-01"]
    d, _, f = run(eng, name)
    assert ("high", "PKG-LF-01 Passenger lift: order-by date passed") in f
    assert ("high", "PKG-GL-01 Glazing units: order-by date passed") in f
    assert ("medium", "PKG-LF-01 Passenger lift: long-lead package") in f
    assert not [t for _, t in f if t.startswith("PKG-GL-01") and "long-lead" in t]  # chain 73 < 84
    assert d["signoffs"][0]["shows"]["overdue_for_the_planner"] == ["PKG-LF-01", "PKG-GL-01"]


def test_long_lead_threshold_is_inclusive_and_dates_cross_boundaries(eng):
    name = "long-lead-threshold-and-boundary-dates"
    res, r = rows(name)
    assert (r["PKG-A-84"]["chain"], r["PKG-A-84"]["long_lead"]) == (84, True)
    assert (r["PKG-B-83"]["chain"], r["PKG-B-83"]["long_lead"]) == (83, False)
    # order-by exactly on the as-of date is not overdue (strictly before as-of is overdue)
    today = r["PKG-D-TODAY"]
    assert today["order_by"] == res["as_of"] == d_("2027-01-11") and not today["overdue"] and today["order_by_days_from_as_of"] == 0
    # one day earlier is overdue by one day
    one = r["PKG-E-ONE"]
    assert one["order_by"] == d_("2027-01-10") and one["order_by_overdue"] and one["order_by_days_from_as_of"] == -1
    # a backward pass over 29 February 2028 (a leap day)
    leap = r["PKG-C-LEAP"]
    assert (leap["latest_dispatch"], leap["latest_fab_start"], leap["order_by"]) == (d_("2028-02-23"), d_("2028-02-09"), d_("2028-02-02"))
    assert [x["package_id"] for x in res["rows"]] == ["PKG-E-ONE", "PKG-D-TODAY", "PKG-A-84", "PKG-B-83", "PKG-C-LEAP"]
    _, _, f = run(eng, name)
    assert ("high", "PKG-E-ONE Order-by one day before the as-of date: order-by date passed") in f
    assert ("medium", "PKG-A-84 Chain of exactly 84 days: long-lead package") in f
    assert not [t for _, t in f if t.startswith(("PKG-B-83", "PKG-D-TODAY")) and ("passed" in t or "long-lead" in t)]


def test_custom_long_lead_limit_and_the_assumed_flag(eng):
    name = "custom-long-lead-limit-and-assumed-flag"
    res, r = rows(name)
    assert res["long_lead_days"] == 56
    assert (r["PKG-X-03"]["chain"], r["PKG-X-03"]["long_lead"]) == (56, True)
    assert (r["PKG-X-02"]["chain"], r["PKG-X-02"]["long_lead"]) == (42, False)
    assert r["PKG-X-01"]["order_by"] == d_("2027-04-14") and not r["PKG-X-01"]["confirmed"]
    assert [x["package_id"] for x in res["rows"]] == ["PKG-X-02", "PKG-X-03", "PKG-X-01"]
    d, report, f = run(eng, name)
    assert ("medium", "PKG-X-01 Transformer: lead times assumed") in f
    assert ("medium", "PKG-X-03 Pumps: long-lead package") in f
    assert "Chain of 56 calendar days (flag at 56 or more)" in " ".join(x["detail"] for x in d["findings"])
    assert calc.check_schedule(pack(name), res, report)["ok"]


def test_hand_edited_dates_unlabelled_assumed_and_identical_rows(eng):
    name = "hand-edited-date-and-same-dates-tiebreak"
    data = pack(name)
    res, r = rows(name)
    # identical dates: package id decides the order
    assert [x["package_id"] for x in res["rows"]][:2] == ["PKG-T-01", "PKG-T-02"]
    assert r["PKG-T-01"]["order_by"] == r["PKG-T-02"]["order_by"] == d_("2027-02-25")
    _, report, f = run(eng, name)
    chk = calc.check_schedule(data, res, report)
    # only the hand-typed order-by that differs from the recomputed date is caught; the matching one is not
    assert chk["hand_edited"] == [{"package_id": "PKG-H-01", "field": "order_by", "stated": d_("2027-03-01"), "recomputed": d_("2027-03-12")}]
    assert chk["unlabelled"] == ["PKG-U-01"] and chk["blank_dates"] == [] and not chk["ok"]
    assert ("high", "PKG-H-01: programme change edited by hand, not re-run") in f
    assert ("high", "PKG-U-01: unconfirmed leads not labelled assumed") in f
    assert not [t for _, t in f if t.startswith("PKG-T-01:")]


def test_negative_lead_time_is_refused():
    pkg = dict(pack("custom-long-lead-limit-and-assumed-flag")["packages"][1], float_days=-1)
    with pytest.raises(ValueError, match="lead times must not be negative"):
        calc.backward_pass(pkg, d_("2027-01-11"))


def test_design_release_can_be_late_while_order_by_is_still_ahead(eng):
    """Confirmed leads: the design-release date has passed, but the order-by date has not (a late design gate)."""
    name = "design-release-passed-order-by-still-ahead"
    res, r = rows(name)
    ahu = r["PKG-AH-01"]
    assert (ahu["design_release_by"], ahu["order_by"]) == (d_("2026-12-22"), d_("2027-02-20"))
    assert ahu["design_release_overdue"] and not ahu["order_by_overdue"] and ahu["overdue"]
    assert ahu["design_days_from_as_of"] == -20 and ahu["order_by_days_from_as_of"] == 40
    assert not r["PKG-GR-01"]["overdue"]
    assert [x["package_id"] for x in res["rows"]] == ["PKG-AH-01", "PKG-GR-01"]  # overdue first
    d, _, f = run(eng, name)
    assert ("high", "PKG-AH-01 Air handling units: design release date passed") in f
    assert not [t for _, t in f if "order-by date passed" in t]
    assert d["signoffs"][0]["shows"]["overdue_for_the_planner"] == ["PKG-AH-01"]
