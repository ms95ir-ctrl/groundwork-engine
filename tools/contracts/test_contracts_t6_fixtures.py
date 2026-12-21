"""T6 (5 Dec): one awkward-but-realistic SYNTHETIC fixture per contracts tool, run through the tool in mock mode.

Default fixtures/ (and the 18 demo transcripts) are unchanged. Variant bundles live in
fixtures/<name>/ and are passed as run input. Fictional names only. Every asserted id, date
and amount is produced in code; a German discussion figure, a public holiday and a record
gap are never invented into the coded result.
"""
import json
from pathlib import Path

from engine.contract import RunContext
from lib import common as C

HERE = C.HERE
CR = HERE / "change-register" / "fixtures" / "awkward-german-duplicate"
NT = HERE / "notice-deadline-tracking" / "fixtures" / "awkward-year-end"
DC = HERE / "delay-claim-build-up" / "fixtures" / "awkward-weekend-gap"


def _read(folder: Path, name: str) -> str:
    return (folder / name).read_text()


def _texts(folder: Path) -> dict:
    return {p.stem: p.read_text() for p in folder.glob("*.txt")}


def _llm(folder: Path, fallback_tool: str):
    """Prefer the variant's canned answers; fall back to the demo canned set for prompts the variant does not override."""
    base = C.canned_llm(fallback_tool)
    canned = folder / "canned"

    def llm(name, data):
        for ext in ("json", "txt"):
            p = canned / f"{name}.{ext}"
            if p.exists():
                return p.read_text()
        return base(name, data)
    return llm


def _codes(ctx) -> dict:
    return {f.code: f for f in ctx.findings if f.code}


# ---- change-register: mixed DE/EN minutes with 1.234,50 EUR, a duplicated instruction, a verbal later confirmed ----

def test_t6_change_register_awkward_german_duplicate_and_verbal_confirmation():
    assert "1.234,50" in _read(CR, "MOM-040.txt")
    assert "1.234,50" not in _read(CR, "rates.csv")          # discussion figure is not a rate on file
    mod = C.load("change-register", "tool")
    ctx = RunContext(_llm=_llm(CR, "change-register"))
    ctx.input.update({
        "source_texts": _texts(CR),
        "rates_csv": _read(CR, "rates.csv"),
        "productivity_csv": _read(CR, "productivity.csv"),
        "desk_date": "2026-11-20",
        "timezone": "Europe/Berlin",
        "example_dates": True,
    })
    status, ctx, _ = C.run_steps(mod.ChangeRegister(), ctx, answers={"decision": "need_more_information"})
    assert status == "done"
    res = ctx.results["calculate"]
    rows = {r["change_id"]: r for r in res["rows"]}
    assert set(rows) == {"CR-001", "CR-002", "CR-003"}
    # both letters of ENG-201 price the same 12 m at the CSV rate 850.00, not at 1.234,50
    for cid in ("CR-001", "CR-002"):
        assert rows[cid]["amount_eur"] == "10,200.00" and rows[cid]["duration_wd"] == "1.50"
    # verbal instruction confirmed in writing (ENG-203) is calculated from the CSV rate
    assert rows["CR-003"]["amount_eur"] == "5,000.00" and rows["CR-003"]["duration_wd"] == "2.00"
    assert res["total_eur"] == "25,400.00"
    assert "1,234.50" not in res["total_eur"] and "1234.50" not in json.dumps(res)
    assert "1.234,50" not in rows["CR-001"]["amount_eur"]
    codes = _codes(ctx)
    assert codes["CR-DUPLICATE-ENTRY"].severity == "medium"
    assert "CR-001" in codes["CR-DUPLICATE-ENTRY"].detail and "CR-002" in codes["CR-DUPLICATE-ENTRY"].detail
    assert "same item, quantity and unit" in codes["CR-DUPLICATE-ENTRY"].detail
    assert "CR-NO-INSTRUCTION" not in codes          # every row has an instruction on file, including the verbal confirmation
    assert "CR-001" in codes["CR-NO-CLAUSE"].detail and "CR-003" in codes["CR-NO-CLAUSE"].detail
    assert any("ENG-201" in (f.detail or "") and f.title == "Duplicate source" for f in ctx.findings)
    # source dates on the rows are the ISO dates code can check, not invented
    assert {s["date"] for r in res["rows"] for s in r["sources"]} <= {"2026-11-05", "2026-11-08", "2026-11-10", "2026-11-12"}


# ---- notice: Friday 25 Dec 2026 awareness, DD.MM.YYYY letter, event with no clause / rule pack ----

def test_t6_notice_year_end_german_letter_date_and_missing_clause():
    assert "25.12.2026" in _read(NT, "C-088.txt")
    assert "2026-12-25" in C.figures_in(_read(NT, "C-088.txt"))   # code reads the German letter date
    mod = C.load("notice-deadline-tracking", "tool")
    ctx = RunContext(_llm=_llm(NT, "notice-deadline-tracking"))
    ctx.input.update({
        "events_csv": _read(NT, "events.csv"),
        "rule_packs": json.loads((HERE / "notice-deadline-tracking" / "fixtures" / "rule-packs.json").read_text()),
        "source_texts": _texts(NT),
        "desk_date": "2027-01-08",
        "timezone": "Europe/Berlin",
        "example_dates": True,
    })
    status, ctx, _ = C.run_steps(mod.NoticeDeadlineTracking(), ctx,
                                 answers={"confirm_awareness": "confirm", "decision": "take_advice"})
    assert status == "done"
    events = {e["event_id"]: e for e in ctx.results["normalise"]["events"]}
    assert set(events) == {"EV-11", "EV-12"}
    assert events["EV-11"]["awareness_date"] == "2026-12-25"
    assert events["EV-11"]["source_check"] == "awareness date found in source text"
    assert events["EV-12"]["awareness_date"] == "2026-12-28" and events["EV-12"]["rule_pack"] == ""
    clocks = {(c["event_id"], c["clock"].split(",")[0]): c for c in ctx.results["calculate"]["clocks"]}
    notice = clocks[("EV-11", "Notice")]
    # 25 Dec 2026 plus 28 calendar days, event day not counted, no holiday roll-over, even though 25 Dec is Christmas
    assert notice["deadline"] == "2027-01-22" and notice["slack_days"] == 14 and notice["status"] == "calculated"
    assert notice["start"] == "2026-12-25"
    particulars = clocks[("EV-11", "Fully detailed claim")]
    assert particulars["deadline"] == "2027-03-19" and particulars["slack_days"] == 70
    ev12 = next(c for c in ctx.results["calculate"]["clocks"] if c["event_id"] == "EV-12")
    assert ev12["status"] == "not_calculated" and ev12["deadline"] is None
    assert ev12["reason"] == "rule pack not loaded or not named"
    codes = _codes(ctx)
    assert codes["NT-RULE-PACK-NOT-LOADED"].detail.startswith("EV-12")
    assert "NT-DEADLINE-WEEKEND" not in codes          # 22 January 2027 is a Friday; no roll-over was applied or invented
    # nothing invented a holiday adjustment: 2026-12-25 + 28 calendar days is exactly 2027-01-22
    from datetime import date, timedelta
    assert date.fromisoformat("2026-12-25") + timedelta(days=28) == date.fromisoformat(notice["deadline"])


# ---- delay-claim: window crosses a weekend and 25 Dec, concurrent work, partial record gap ----

def test_t6_delay_claim_weekend_holiday_concurrent_and_record_gap():
    event = json.loads(_read(DC, "event.json"))
    case = json.loads(_read(DC, "case-input.json"))
    mod = C.load("delay-claim-build-up", "tool")
    ctx = RunContext(_llm=C.canned_llm("delay-claim-build-up"))
    ctx.input.update({
        "programme_csv": _read(DC, "programme.csv"),
        "event": event,
        "cost_rates_csv": _read(DC, "cost-rates.csv"),
        "site_records_csv": _read(DC, "SITE-090.csv"),
        "case_input": case,
        "desk_date": case["desk_date"],
        "timezone": case["timezone"],
        "example_dates": True,
    })
    status, ctx, _ = C.run_steps(mod.DelayClaimBuildUp(), ctx, answers={"review": "needs_more_records"})
    assert status == "done"
    res = ctx.results["calculate"]
    assert res["baseline_replays_planned_dates"] is True
    assert res["event_window_working_days"] == 4                 # 25, 28, 29, 30 Dec; 26–27 are a weekend
    ti = res["time_impact"]
    assert ti["status"] == "calculated"
    assert ti["planned_completion"] == "2027-01-06" and ti["impacted_completion"] == "2027-01-12"
    assert ti["eot_working_days"] == 4 and ti["calendar_span_days"] == 6
    # 25 December (Christmas, a Friday) is a working day in this lab calendar — a holiday is not invented or skipped
    assert "25 December is a Friday and is a working day in this lab calendar." in res["workings"][0]
    crane = next(l for l in res["cost_lines"] if "crane" in l["line"].lower() and l["amount_eur"] != "not calculated")
    assert crane["amount_eur"] == "3,600.00" and crane["qty"] == "2 wd"   # 25 and 28 only; Saturday 26 and the 29–30 gap are not priced
    assert "25 and 28 December" in crane["basis"]
    pre = next(l for l in res["cost_lines"] if l["line"].startswith("Time-related"))
    assert pre["amount_eur"] == "4,600.00"                      # 4 wd EOT × 1,150.00
    assert res["total_eur"] == "8,200.00"
    codes = _codes(ctx)
    assert "2026-12-26" in codes["DC-STANDING-OUTSIDE-WINDOW"].detail and "Saturday" in codes["DC-STANDING-OUTSIDE-WINDOW"].detail
    assert "D East bank works" in codes["DC-CONCURRENT-WORK-IN-WINDOW"].detail
    assert "DC-NOTICE-NOT-SENT-AGED" not in codes               # notice is recorded as sent
    # a four-day window was not invented into four standing days
    assert crane["qty"] != "4 wd"
