"""Reproduces spec 01's synthetic demo numbers exactly (PR #58)."""
import importlib.util, json, pathlib
from decimal import Decimal

HERE = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location("buyer_ql_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)

DATA = json.loads((HERE / "fixtures/demo.json").read_text())
RES = calc.level(DATA)
D = Decimal


def row(name):
    return next(r for r in RES["rows"] if r["quoter"] == name)


def test_original_totals_foot():
    assert row("NordFit")["original"] == D("60500.00")
    assert row("WallCraft")["original"] == D("70700.00")
    assert row("PutzPartner")["original"] == D("80400.00")
    assert RES["issues"] == []


def test_adjusted_totals():
    assert row("NordFit")["adjusted"] == D("75200.00")
    assert row("WallCraft")["adjusted"] == D("73900.00")
    assert row("PutzPartner")["adjusted"] == D("80400.00")


def test_plugs():
    got = {(p["quoter"], p["item"]): p["amount"] for r in RES["rows"] for p in r["plugs"]}
    assert got == {("NordFit", "PW-01"): D("4800.00"), ("NordFit", "PW-03"): D("7800.00"),
                   ("NordFit", "PW-04"): D("2100.00"), ("WallCraft", "PW-05"): D("3200.00")}


def test_ranking_and_cover_swing():
    assert [(r["quoter"], r["adjusted"]) for r in RES["ranking"]] == [
        ("WallCraft", D("73900.00")), ("NordFit", D("75200.00")), ("PutzPartner", D("80400.00"))]
    assert RES["cover_ranking"][0]["quoter"] == "NordFit"
    assert row("WallCraft")["original"] - row("NordFit")["original"] == D("10200.00")
    assert row("NordFit")["adjusted"] - row("WallCraft")["adjusted"] == D("1300.00")


def test_sheet_matches_spec_text_exactly():
    assert calc.render_sheet(RES) == (HERE / "fixtures/expected_output.txt").read_text()


def test_allowance_used_only_when_nobody_included():
    d = json.loads(json.dumps(DATA))
    for q in d["quotes"]:
        if q["item"] == "PW-05" and q["quoter"] != "WallCraft":
            q["status"], q["amount"], q["rate"], q["qty"] = "excluded", "0.00", None, None
    res = calc.level(d)
    p = next(p for r in res["rows"] for p in r["plugs"] if p["quoter"] == "WallCraft" and p["item"] == "PW-05")
    assert p["amount"] == D("4000.00") and p["source"] == "buyer allowance"


def test_unpriced_gap_is_not_ranked():
    d = json.loads(json.dumps(DATA))
    d["allowances"] = {}
    for q in d["quotes"]:
        if q["item"] == "PW-05" and q["quoter"] != "WallCraft":
            q["status"], q["amount"] = "excluded", "0.00"
    res = calc.level(d)
    assert next(r for r in res["rows"] if r["quoter"] == "WallCraft")["adjusted"] is None
    assert "WallCraft" not in [r["quoter"] for r in res["ranking"]]


def test_alternatives_stay_outside_total():
    d = json.loads(json.dumps(DATA))
    d["quotes"].append(dict(quoter="NordFit", item="PW-01", status="alternative", qty=None, rate=None, amount="999.00"))
    res = calc.level(d)
    assert next(r for r in res["rows"] if r["quoter"] == "NordFit")["adjusted"] == D("75200.00")
    assert res["alternatives"][0]["amount"] == D("999.00")


def test_unknown_figure_detector():
    assert calc.unknown_figures("WallCraft 73,900.00 and NordFit 75200.00", RES) == []
    assert calc.unknown_figures("WallCraft 70,000.00", RES) == ["70000.00"]


def test_gaps_before_calculation():
    got = {(g["quoter"], g["item"], g["gap"]) for g in calc.gaps(DATA)}
    assert got == {("NordFit", "PW-01", "short quantity"), ("NordFit", "PW-03", "excluded"),
                   ("NordFit", "PW-04", "silent"), ("WallCraft", "PW-05", "excluded")}


def _pack(**extra):
    d = json.loads(json.dumps(DATA))
    d.update(extra)
    return d


def test_every_plug_cites_the_rule():
    chk = calc.check_levelling(RES, DATA)
    assert chk["plugs_without_rule"] == [] and chk["ok"] is True
    assert {p["rule"].split(":")[0] for r in RES["rows"] for p in r["plugs"]} == {"rule 2", "rule 3"}
    broken = json.loads(json.dumps({"rows": [{"quoter": "NordFit", "plugs": [{"item": "PW-03"}], "adjusted": None}], "items": [], "alternatives": []}))
    assert calc.check_levelling(broken, DATA)["plugs_without_rule"] == [{"quoter": "NordFit", "item": "PW-03"}]


def test_alternatives_stay_outside_the_comparison():
    d = _pack()
    d["quotes"].append({"quoter": "WallCraft", "item": "PW-01", "status": "alternative", "amount": "1000.00"})
    d["quotes"].append({"quoter": "NordFit", "item": "PW-02", "status": "provisional", "amount": "250.00"})
    res = calc.level(d)
    chk = calc.check_levelling(res, d)
    assert [(a["quoter"], a["status"]) for a in chk["alternatives"]] == [("WallCraft", "alternative"), ("NordFit", "provisional")]
    assert chk["alternatives_inside"] == []
    assert [r["adjusted"] for r in res["rows"]] == [r["adjusted"] for r in RES["rows"]]      # figures unchanged
    res["rows"][0]["adjusted"] += D("1000.00")                                                # an alternative leaks in
    assert calc.check_levelling(res, d)["alternatives_inside"] == ["NordFit"]


def test_open_clarifications_mark_the_quote_provisional():
    d = _pack(clarifications=[{"quoter": "NordFit", "item": "PW-03", "status": "open", "text": "fire stopping scope"},
                              {"quoter": "WallCraft", "item": "PW-05", "status": "closed", "text": "scaffold"}])
    chk = calc.check_levelling(calc.level(d), d)
    assert chk["provisional"] == [{"quoter": "NordFit", "open": [{"item": "PW-03", "text": "fire stopping scope"}]}]
    assert calc.check_levelling(RES, DATA)["provisional"] == []


def test_excluded_or_silent_amount_is_not_counted_as_included():
    """A stated amount on an excluded or silent line is not 'inside' the comparison."""
    import copy
    d = _pack()
    for q in d["quotes"]:
        if (q["quoter"], q["item"]) == ("NordFit", "PW-03"):
            q["amount"] = "5000.00"          # excluded, stated
        if (q["quoter"], q["item"]) == ("NordFit", "PW-04"):
            q["amount"] = "1200.00"          # silent, stated
    # the demo result (included lines + plugs only) must not be flagged
    chk = calc.check_levelling(RES, d)
    assert chk["alternatives_inside"] == []
    # a leaked alternative on that same pack still is
    res = copy.deepcopy(RES)
    res["rows"][0]["adjusted"] = res["rows"][0]["adjusted"] + D("1000.00")
    assert calc.check_levelling(res, d)["alternatives_inside"] == ["NordFit"]


def test_demo_adjusted_totals_are_the_spec_figures():
    assert [calc.money(row(n)["adjusted"]) for n in ("NordFit", "WallCraft", "PutzPartner")] == [
        "75,200.00", "73,900.00", "80,400.00"]
    sheet = (HERE / "fixtures/expected_output.txt").read_text()
    assert calc.render_sheet(RES) == sheet
    assert "75,200.00" in sheet and "73,900.00" in sheet and "80,400.00" in sheet


def test_short_quantity_gap_includes_the_code_computed_difference():
    """Demo pack: NordFit quoted 1100 m2 of a 1200 m2 scope. qty_gap is 100, computed in code (fallback1)."""
    short = [g for g in calc.gaps(DATA) if g["gap"] == "short quantity"]
    assert short == [{"quoter": "NordFit", "item": "PW-01", "gap": "short quantity",
                      "quoted_qty": "1100", "scope_qty": "1200", "qty_gap": "100", "unit": "m2"}]
    # the difference is scope minus quoted; the model must not invent this (fallback1 wrote "100 = 1200-1100")
    assert short[0]["qty_gap"] == calc.qty_str(calc.D(short[0]["scope_qty"]) - calc.D(short[0]["quoted_qty"]))
