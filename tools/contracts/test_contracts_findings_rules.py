"""Brief F (5 Dec): the new findings rules of the three contracts tools. Each rule has a test that fires it and a test that
shows it stays quiet on clean data. All rules are computed in code (calc.rule_findings); dates and counts in a detail come
from code; synthetic data only; no model call."""
import copy
import json
from decimal import Decimal

import pytest
import yaml

from lib import common as C
from tools.contracts import run_demo

FIX = lambda tool: C.HERE / tool / "fixtures"
CATALOG = lambda tool: yaml.safe_load((C.HERE.parents[1] / "catalog" / "contracts" / f"{tool}.yaml").read_text())
cr = C.load("change-register", "calc")
nt = C.load("notice-deadline-tracking", "calc")
dc = C.load("delay-claim-build-up", "calc")


def codes(hits):
    return {h["code"] for h in hits}


# ---------------------------------------------------------------- change-register
def cr_clean():
    """Three changes, each with an instruction, a clause label, a young source date and a distinct item."""
    texts = {n[:-4]: (FIX("change-register") / n).read_text() for n in ("ENG-012.txt", "MOM-014.txt", "C-044.txt")}
    texts["ENG-013"] = "Riverside Lab Authority  [fictional]\nInstruction ENG-013  |  14 February 2026\nInstall the additional pit lining.\n"
    texts["ENG-014"] = "Riverside Lab Authority  [fictional]\nInstruction ENG-014  |  15 February 2026\nExtend the access ramp.\n"
    cands = [
        {"change_id": "CR-001", "description": "Additional DN1200 pipe at the west outfall", "sources": [{"id": "ENG-012", "date": "2026-02-12", "ref": ""}],
         "quantity": "40", "unit": "m", "item_code": "PIPE-1200", "clause_label": "cl. 13.1"},
        {"change_id": "CR-002", "description": "Pit lining", "sources": [{"id": "ENG-013", "date": "2026-02-14", "ref": ""}],
         "quantity": "6", "unit": "nr", "item_code": "PIT-TRIAL", "clause_label": "cl. 13.1"},
        {"change_id": "CR-003", "description": "Access ramp extension", "sources": [{"id": "ENG-014", "date": "2026-02-15", "ref": ""}],
         "quantity": "3", "unit": "m", "item_code": "PIPE-1200", "clause_label": "cl. 13.1"},
    ]
    return cands, texts, "2026-02-20"


def test_cr_clean_data_fires_no_rule():
    assert cr.rule_findings(*cr_clean()) == []


def _cr_case(code):
    c, t, d = cr_clean()
    c, t = copy.deepcopy(c), dict(t)
    if code == "CR-NO-INSTRUCTION":
        c[1]["sources"] = [{"id": "MOM-014", "date": "2026-02-13", "ref": "item 4.2"}]
        t["MOM-014"] = (FIX("change-register") / "MOM-014.txt").read_text()
    elif code == "CR-NO-CLAUSE":
        c[2]["clause_label"] = ""
    elif code == "CR-DUPLICATE-ENTRY":
        c[2]["description"] = "  additional DN1200 pipe at the WEST outfall "
    elif code == "CR-AGED-UNDECIDED":
        d = "2026-03-20"   # ENG-012 is then 36 days old
    elif code == "CR-SOURCE-AFTER-DESK":
        d = "2026-02-13"   # ENG-013 (14 Feb) and ENG-014 (15 Feb) are then after the desk date
    elif code == "CR-SOURCE-DATE-INVALID":
        c[0]["sources"][0]["date"] = "12/02/2026"
    elif code == "CR-QUANTITY-NOT-POSITIVE":
        c[0]["quantity"] = "-4"
    return c, t, d


@pytest.mark.parametrize("code", sorted(cr.RULES))
def test_cr_rule_fires(code):
    hits = {h["code"]: h for h in cr.rule_findings(*_cr_case(code))}
    assert code in hits
    h = hits[code]
    assert (h["severity"], h["title"]) == cr.RULES[code] and h["ids"] and h["detail"]


@pytest.mark.parametrize("code", sorted(cr.RULES))
def test_cr_rule_quiet_on_clean_data(code):
    assert code not in codes(cr.rule_findings(*cr_clean()))


def test_cr_duplicate_same_item_quantity_unit_and_aged_figures_come_from_code():
    c, t, d = cr_clean()
    c[2].update(item_code="PIPE-1200", quantity="40", unit="m")
    h = {x["code"]: x for x in cr.rule_findings(c, t, d)}["CR-DUPLICATE-ENTRY"]
    assert "same item, quantity and unit" in h["detail"] and h["ids"] == ["CR-001", "CR-003"]
    h = {x["code"]: x for x in cr.rule_findings(c, t, "2026-03-20")}["CR-AGED-UNDECIDED"]
    assert "CR-001: 36 days since 2026-02-12" in h["detail"] and "CR-002: 34 days since 2026-02-14" in h["detail"]


def test_cr_source_kind_reads_the_header_only():
    assert [cr.source_kind(t) for t in ("x\nInstruction ENG-1 | d\n", "Progress meeting 14\n", "x\nletter C-044\n", None, "")] == \
        ["instruction", "minutes", "letter", "unknown", "unknown"]


# ---------------------------------------------------------------- notice-deadline-tracking
def nt_clean(desk="2026-03-20"):
    events = nt.parse_events((FIX("notice-deadline-tracking") / "events.csv").read_text())
    return events, json.loads((FIX("notice-deadline-tracking") / "rule-packs.json").read_text()), desk


def nt_hits(events, packs, desk):
    sheet = nt.compute_sheet(events, packs, desk, {e["event_id"] for e in events})
    return nt.rule_findings(events, packs, sheet, desk)


def test_nt_clean_data_fires_no_rule():
    assert nt_hits(*nt_clean()) == []


def _nt_case(code):
    ev, packs, desk = nt_clean()
    ev = copy.deepcopy(ev)
    if code == "NT-AWARENESS-FUTURE":
        desk = "2026-03-01"
    elif code == "NT-AWARENESS-AFTER-SOURCE":
        ev[0]["awareness_date"] = "2026-03-05"
    elif code == "NT-DEADLINE-WEEKEND":
        ev[0].update(awareness_date="2026-03-07", awareness_stated_in="C-061 (2026-03-07)")   # +28 days = Saturday 2026-04-04
    elif code == "NT-PARTICULARS-OPEN":
        ev[0].update(awareness_date="2026-02-01", awareness_stated_in="C-061 (2026-02-01)")   # notice 2026-03-01 past, claim 2026-04-26 open
    elif code == "NT-DUPLICATE-EVENT":
        ev.append({**ev[0], "event_id": "EV-05"})
    elif code == "NT-NOTICE-STATUS-UNCLEAR":
        ev[3]["notice_already_sent"] = "maybe"
    elif code == "NT-RULE-PACK-NOT-LOADED":
        ev[2]["rule_pack"] = "NO-SUCH-PACK-v1"
    return ev, packs, desk


@pytest.mark.parametrize("code", sorted(nt.RULES))
def test_nt_rule_fires(code):
    hits = {h["code"]: h for h in nt_hits(*_nt_case(code))}
    assert code in hits
    h = hits[code]
    assert (h["severity"], h["title"]) == nt.RULES[code] and h["ids"] and h["detail"]


@pytest.mark.parametrize("code", sorted(nt.RULES))
def test_nt_rule_quiet_on_clean_data(code):
    assert code not in codes(nt_hits(*nt_clean()))


def test_nt_details_are_computed_and_never_a_legal_determination():
    h = {x["code"]: x for x in nt_hits(*_nt_case("NT-DEADLINE-WEEKEND"))}["NT-DEADLINE-WEEKEND"]
    assert "2026-04-04 is a Saturday" in h["detail"] and "not moved" in h["detail"]
    h = {x["code"]: x for x in nt_hits(*_nt_case("NT-PARTICULARS-OPEN"))}["NT-PARTICULARS-OPEN"]
    assert "2026-03-01" in h["detail"] and "2026-04-26" in h["detail"] and "take advice" in h["detail"]
    for code in nt.RULES:
        text = " ".join(h["detail"] for h in nt_hits(*_nt_case(code)) if h["code"] == code).lower()
        assert not any(w in text for w in ("entitle", "time-barred", "invalid claim", "out of time"))


# ---------------------------------------------------------------- delay-claim-build-up
def dc_inputs(**over):
    f = FIX("delay-claim-build-up")
    x = {"programme": (f / "programme.csv").read_text().replace("D,East bank works,15,2026-05-18,2026-06-05,A",
                                                                  "D,East bank works,10,2026-05-18,2026-05-29,A"),   # clean: nothing else runs in the window
         "event": json.loads((f / "event.json").read_text()), "rates": (f / "cost-rates.csv").read_text(),
         "site": (f / "SITE-044.csv").read_text(), "notice": "notice sent 2026-03-04 (letter C-061)", "desk": "2026-06-15"}
    x.update(over)
    return x


def dc_hits(x):
    res = dc.calculate_case(x["programme"], x["event"], x["rates"], x["site"])
    return dc.rule_findings(res, x["event"], x["programme"], x["site"], x["notice"], x["desk"]), res


def test_dc_clean_data_fires_no_rule():
    hits, res = dc_hits(dc_inputs())
    assert res["time_impact"]["status"] == "calculated" and hits == []


def _dc_case(code):
    x = dc_inputs()
    if code == "DC-STANDING-OUTSIDE-WINDOW":
        x["site"] += "2026-06-20,80t crane,standing — no access to lift\n"          # a Saturday, outside the window
    elif code == "DC-COST-WITHOUT-EOT":
        # C is short and D is long, so delaying C moves no completion date (EOT 0) while standing plant is priced
        x["programme"] = ("activity_id,name,duration_wd,planned_start,planned_finish,predecessor\n"
                          "A,Site establishment,10,2026-05-04,2026-05-15,\nB,West bank excavation,10,2026-05-18,2026-05-29,A\n"
                          "C,Culvert install (west),5,2026-06-01,2026-06-05,B\nD,East bank works,30,2026-05-18,2026-06-26,A\n"
                          "E,Reinstatement,10,2026-06-29,2026-07-10,\"C,D\"\n")
    elif code == "DC-CONCURRENT-WORK-IN-WINDOW":
        x["programme"] = (FIX("delay-claim-build-up") / "programme.csv").read_text()   # D (15 wd) runs into the window
    elif code == "DC-NOTICE-NOT-SENT-AGED":
        x["notice"] = "drafted, not sent"
    return x


DC_FIRING = sorted(set(dc.RULES))


@pytest.mark.parametrize("code", DC_FIRING)
def test_dc_rule_fires(code):
    hits, res = dc_hits(_dc_case(code))
    got = {h["code"]: h for h in hits}
    assert code in got, (code, codes(hits), res["time_impact"].get("eot_working_days"))
    assert (got[code]["severity"], got[code]["title"]) == dc.RULES[code] and got[code]["detail"]


@pytest.mark.parametrize("code", DC_FIRING)
def test_dc_rule_quiet_on_clean_data(code):
    assert code not in codes(dc_hits(dc_inputs())[0])


def test_dc_cost_without_eot_setup_really_has_eot_zero_and_priced_lines():
    hits, res = dc_hits(_dc_case("DC-COST-WITHOUT-EOT"))
    assert res["time_impact"]["eot_working_days"] == 0
    assert any(Decimal(l["amount_eur"].replace(",", "")) > 0 for l in res["cost_lines"] if l["amount_eur"] != dc.NC)


def test_dc_details_use_code_figures_and_keep_the_caveats():
    x = _dc_case("DC-NOTICE-NOT-SENT-AGED")
    h = {y["code"]: y for y in dc_hits(x)[0]}["DC-NOTICE-NOT-SENT-AGED"]
    assert "2026-03-03 is 104 days before the desk date 2026-06-15" in h["detail"] and "Not a finding that anything is time-barred" in h["detail"]
    h = {y["code"]: y for y in dc_hits(_dc_case("DC-CONCURRENT-WORK-IN-WINDOW"))[0]}["DC-CONCURRENT-WORK-IN-WINDOW"]
    assert "D East bank works" in h["detail"] and "not assessed" in h["detail"]


def test_dc_not_calculated_time_impact_flags_nothing():
    x = dc_inputs(event={**json.loads((FIX("delay-claim-build-up") / "event.json").read_text()), "withholds_activity": "ZZ"})
    assert dc_hits(x)[0] == []


# ---------------------------------------------------------------- registry and tool wiring
@pytest.mark.parametrize("tool,mod", [("change-register", cr), ("notice-deadline-tracking", nt), ("delay-claim-build-up", dc)])
def test_catalog_findings_rules_list_every_code_with_the_same_severity_and_title(tool, mod):
    listed = {r["code"]: (r["severity"], r["title"]) for r in CATALOG(tool)["findings_rules"] if r.get("code")}
    assert listed == mod.RULES
    assert all(r["when"] for r in CATALOG(tool)["findings_rules"])


def test_codes_are_unique_across_the_contracts_tools():
    allc = [*cr.RULES, *nt.RULES, *dc.RULES]
    assert len(allc) == len(set(allc))


def _tool_findings(tool, answers):
    _, ctx, _ = run_demo.run(tool, answers, log=lambda *_: None)
    return ctx.findings


def test_demo_runs_emit_exactly_the_expected_rule_codes_with_finding_code_set():
    got = {t: {f.code for f in _tool_findings(t, a) if f.code} for t, a in [
        ("change-register", {}), ("delay-claim-build-up", {}), ("notice-deadline-tracking", {"confirm_awareness": "confirm"})]}
    assert got == {"change-register": {"CR-NO-INSTRUCTION", "CR-NO-CLAUSE", "CR-AGED-UNDECIDED"},
                   "delay-claim-build-up": {"DC-CONCURRENT-WORK-IN-WINDOW", "DC-NOTICE-NOT-SENT-AGED"},
                   "notice-deadline-tracking": set()}
    for t, a in [("change-register", {}), ("delay-claim-build-up", {})]:
        for f in _tool_findings(t, a):
            if f.code:
                assert f.code in {**cr.RULES, **dc.RULES} and (f.severity, f.title) == {**cr.RULES, **dc.RULES}[f.code]


def test_tool_emits_a_notice_rule_through_the_engine_path():
    """The notice rules run in the tool's check step, from the same data the calculate step used."""
    mod = C.load("notice-deadline-tracking", "tool")
    from engine.contract import RunContext
    ctx = RunContext(_llm=C.canned_llm("notice-deadline-tracking"))
    ctx.answers["confirm_awareness"] = "confirm"
    ctx.input.update(desk_date="2026-03-01")           # before the awareness dates of EV-01, EV-03, EV-04
    C.with_demo_defaults(ctx, "notice-deadline-tracking")
    status, ctx, _ = C.run_steps(mod.NoticeDeadlineTracking(), ctx)
    assert any(f.code == "NT-AWARENESS-FUTURE" and f.severity == "high" for f in ctx.findings)
