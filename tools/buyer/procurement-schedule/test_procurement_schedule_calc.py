"""Reproduces spec 02's synthetic demo numbers exactly (PR #59)."""
import importlib.util, json, pathlib
from datetime import date

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location("buyer_ps_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)

DATA = json.loads((HERE / "fixtures/demo.json").read_text())
RES = calc.schedule(DATA)


def row(pid):
    return next(r for r in RES["rows"] if r["package_id"] == pid)


def test_dates_facade():
    r = row("PKG-FC-01")
    assert (r["design_release_by"], r["order_by"], r["latest_fab_start"], r["latest_dispatch"], r["latest_on_site"]) == (
        date(2026, 9, 22), date(2026, 10, 13), date(2026, 11, 3), date(2027, 1, 12), date(2027, 1, 26))
    assert r["chain"] == 133 and r["long_lead"] and r["overdue"]
    assert -r["design_days_from_as_of"] == 50 and -r["order_by_days_from_as_of"] == 29


def test_dates_doors_provisional():
    r = row("PKG-DR-01")
    assert (r["design_release_by"], r["order_by"], r["latest_fab_start"], r["latest_dispatch"], r["latest_on_site"]) == (
        date(2027, 1, 3), date(2027, 1, 3), date(2027, 1, 10), date(2027, 1, 24), date(2027, 1, 29))
    assert r["chain"] == 29 and not r["long_lead"] and not r["confirmed"] and r["order_by_days_from_as_of"] == 53


def test_dates_switchboard():
    r = row("PKG-EL-01")
    assert (r["design_release_by"], r["order_by"], r["latest_fab_start"], r["latest_dispatch"], r["latest_on_site"]) == (
        date(2026, 12, 26), date(2027, 1, 5), date(2027, 1, 20), date(2027, 3, 3), date(2027, 3, 10))
    assert r["chain"] == 79 and not r["long_lead"] and r["order_by_days_from_as_of"] == 55


def test_look_ahead_order():
    assert [r["package_id"] for r in RES["rows"]] == ["PKG-FC-01", "PKG-DR-01", "PKG-EL-01"]


def test_render_matches_spec_text_exactly():
    assert calc.render(RES) == (HERE / "fixtures/expected_output.txt").read_text()


def test_identity_for_every_row():
    from datetime import timedelta
    for r in RES["rows"]:
        assert r["design_release_by"] + timedelta(days=r["chain"]) == r["need_by"]


def test_long_lead_threshold_is_inclusive():
    d = json.loads(json.dumps(DATA))
    d["packages"] = [dict(d["packages"][0], design_days=15, submittal_days=15, fabrication_days=47, delivery_days=7, float_days=0)]
    r = calc.schedule(d)["rows"][0]
    assert r["chain"] == 84 and r["long_lead"]
    d["packages"][0]["design_days"] = 14
    assert not calc.schedule(d)["rows"][0]["long_lead"]


def test_check_passes_on_the_demo_and_labels_unconfirmed_leads():
    chk = calc.check_schedule(DATA, RES, calc.render(RES))
    assert chk == {"blank_dates": [], "unlabelled": [], "hand_edited": [], "ok": True}
    assert "Lead times: assumed (not confirmed)" in calc.render(RES)  # PKG-DR-01


def test_check_flags_an_unconfirmed_package_whose_report_lost_the_assumed_label():
    report = calc.render(RES).replace("Lead times: assumed (not confirmed) — dates are provisional", "Lead times: fine")
    chk = calc.check_schedule(DATA, RES, report)
    assert chk["unlabelled"] == ["PKG-DR-01"] and chk["ok"] is False


def test_check_flags_a_hand_edited_date_and_accepts_a_rerun_one():
    d = json.loads(json.dumps(DATA))
    d["packages"][1]["stated_order_by"] = "2026-10-01"           # typed over the computed 2026-10-... order_by
    res = calc.schedule(d)
    chk = calc.check_schedule(d, res, calc.render(res))
    assert [(h["package_id"], h["field"]) for h in chk["hand_edited"]] == [("PKG-FC-01", "order_by")]
    assert chk["hand_edited"][0]["recomputed"] == row("PKG-FC-01")["order_by"]
    d["packages"][1]["stated_order_by"] = row("PKG-FC-01")["order_by"].isoformat()   # re-run: same date
    assert calc.check_schedule(d, calc.schedule(d), calc.render(calc.schedule(d)))["hand_edited"] == []


def test_blank_date_is_reported():
    res = {"rows": [dict(RES["rows"][0], order_by=None)]}
    assert calc.check_schedule(DATA, RES, "")["blank_dates"] == []
    assert calc.check_schedule({"packages": []}, res, "")["blank_dates"] == [{"package_id": RES["rows"][0]["package_id"], "date": "order_by"}]


def test_lead_times_assumed_flag_true_wins_over_missing_text():
    d = json.loads(json.dumps(DATA))
    d["packages"][2]["lead_times_assumed"] = True          # PKG-DR-01 is unconfirmed
    report = calc.render(RES).replace("Lead times: assumed (not confirmed) — dates are provisional", "Lead times: fine")
    chk = calc.check_schedule(d, RES, report)
    assert chk["unlabelled"] == [] and chk["ok"] is True


def test_lead_times_assumed_flag_false_wins_over_assumed_text():
    d = json.loads(json.dumps(DATA))
    d["packages"][2]["lead_times_assumed"] = False
    report = calc.render(RES)                               # still says 'Lead times: assumed'
    assert "Lead times: assumed" in report
    chk = calc.check_schedule(d, RES, report)
    assert chk["unlabelled"] == ["PKG-DR-01"] and chk["ok"] is False


def test_lead_times_assumed_flag_absent_falls_back_to_report_text():
    # no flag on the demo pack: the existing text-parse still decides
    assert "lead_times_assumed" not in DATA["packages"][2]
    assert calc.check_schedule(DATA, RES, calc.render(RES))["unlabelled"] == []
    report = calc.render(RES).replace("Lead times: assumed (not confirmed) — dates are provisional", "Lead times: fine")
    assert calc.check_schedule(DATA, RES, report)["unlabelled"] == ["PKG-DR-01"]


def test_lead_times_assumed_flag_on_the_result_row_is_also_read():
    res = {"rows": [dict(r) for r in RES["rows"]]}
    row = next(r for r in res["rows"] if r["package_id"] == "PKG-DR-01")
    row["lead_times_assumed"] = False
    chk = calc.check_schedule(DATA, res, calc.render(RES))
    assert chk["unlabelled"] == ["PKG-DR-01"]
