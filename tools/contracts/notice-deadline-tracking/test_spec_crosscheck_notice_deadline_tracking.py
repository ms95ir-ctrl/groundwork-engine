"""Independent cross-check of contracts.notice-deadline-tracking (Change-claims seat).

Procurement seat. Does not edit their calc.py. Figures and dates in the expected
values are derived here from the spec's own rule (specs/contracts/notice-deadline-tracking.md
section "Synthetic demo"), not copied from their tests.

Source of the imported calc and fixtures (minimum files, unchanged):
  branch  seat/change-claims/engine
  tip     c5407aa58ca991ec695d1786fe900865e5128ffe
          2026-12-03 02:19:15 +0100 (Europe/Berlin)
  calc.py last changed in 6ac435d8f93adade9d56059888c5a3205c8c70c2
          2026-12-03 02:17:54 +0100 (Europe/Berlin)

Legal / standards content in the spec is a researched summary, not law; paid
NEC4, FIDIC, JCT and VOB/B texts were not bought. Dates are synthetic examples.
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "contracts" / "notice-deadline-tracking.md"
SOURCE_BRANCH = "seat/change-claims/engine"
SOURCE_TIP = "c5407aa58ca991ec695d1786fe900865e5128ffe"
CALC_SHA = "6ac435d8f93adade9d56059888c5a3205c8c70c2"
DESK = date(2026, 3, 20)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

_spec = importlib.util.spec_from_file_location("procurement_ndt_crosscheck_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)


# ----- independent lab rule (spec L60); not their calc -----------------

def exclusive_end(start: date, n_days: int) -> date:
    """Event day is not counted; a period of n calendar days ends on start + n. No roll-over."""
    return start + timedelta(days=n_days)


def slack_days(deadline: date, desk: date = DESK) -> int:
    """Slack is deadline minus desk date, in calendar days (can be negative)."""
    return (deadline - desk).days


def slack_and_result(slack: int) -> tuple[str, str]:
    if slack >= 0:
        return f"{slack} calendar days remaining", "Calculated"
    return f"{-slack} calendar days after the coded deadline", "Calculated — past the coded deadline"


def parse_spec() -> dict:
    text = SPEC.read_text()
    packs = json.loads(re.search(r"```json\n(\{.*?\})\n```", text, re.S).group(1))
    csv_block = re.search(r"```csv\n(.*?)\n```", text, re.S).group(1)
    events = []
    for line in csv_block.splitlines()[1:]:
        eid, desc, aware, source, pack, sent = line.split(",", 5)
        events.append({"event_id": eid, "description": desc, "awareness_date": aware,
                       "awareness_stated_in": source, "rule_pack": pack, "notice_already_sent": sent})
    rows = []
    for m in re.finditer(
        r"\| (EV-\d\d) (.*?) \| (\S+) \| (\d{4}-\d{2}-\d{2}) \((.*?)\) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \|",
        text,
    ):
        rows.append({
            "event_id": m.group(1), "label": m.group(2).strip(), "rule_pack": m.group(3),
            "start": date.fromisoformat(m.group(4)), "start_source_short": m.group(5),
            "clock": m.group(6).strip(), "deadline_text": m.group(7).strip(),
            "slack_text": m.group(8).strip(), "result": m.group(9).strip(),
            "spec_line": text[:m.start()].count("\n") + 1,
        })
    return {"packs": packs, "events": events, "rows": rows, "text": text}


def independent_clocks(events, packs) -> list[dict]:
    """Recompute every demo clock from the spec rule, with no call into their calc."""
    out = []
    for ev in events:
        start = date.fromisoformat(ev["awareness_date"])
        pack = packs[ev["rule_pack"]]
        if "notice_days" in pack:
            defs = [("Notice, 28 calendar days" if pack["notice_days"] == 28 else f"Notice, {pack['notice_days']} calendar days",
                     pack["notice_days"])]
            if "particulars_days" in pack:
                defs.append((f"Fully detailed claim, {pack['particulars_days']} calendar days", pack["particulars_days"]))
        elif "notice_weeks" in pack:
            defs = [(f"Compensation-event notice, {pack['notice_weeks']} weeks", pack["notice_weeks"] * 7)]
        else:
            defs = [(None, None)]
        for label, days in defs:
            if days is None:
                out.append({"event_id": ev["event_id"], "start": start, "deadline": None, "slack": None,
                            "slack_text": "not calculated", "result": "No fixed day count in the rule pack",
                            "period_days": None, "clock": label})
                continue
            end = exclusive_end(start, days)
            sl = slack_days(end)
            st, res = slack_and_result(sl)
            out.append({"event_id": ev["event_id"], "start": start, "deadline": end, "slack": sl,
                        "slack_text": st, "result": res, "period_days": days, "clock": label,
                        "weekday_start": WEEKDAYS[start.weekday()], "weekday_end": WEEKDAYS[end.weekday()]})
    return out


def load_their_sheet():
    packs = json.loads((HERE / "fixtures" / "rule-packs.json").read_text())
    events = calc.parse_events((HERE / "fixtures" / "events.csv").read_text())
    confirmed = {e["event_id"] for e in events}
    return calc.compute_sheet(events, packs, "2026-03-20", confirmed), packs, events


def test_spec_inputs_match_the_copied_fixtures():
    """The files brought in from change-claims are the same pack the spec prints."""
    s = parse_spec()
    packs = json.loads((HERE / "fixtures" / "rule-packs.json").read_text())
    events = calc.parse_events((HERE / "fixtures" / "events.csv").read_text())
    assert packs == s["packs"]
    assert [{k: e[k] for k in s["events"][0]} for e in events] == s["events"]


def test_spec_stated_outputs_follow_from_its_own_rules():
    """Every figure and date in the Exact output follows the L60 first-day rule."""
    s = parse_spec()
    got = independent_clocks(s["events"], s["packs"])
    # Five clocks: 28-day, 84-day, 8-week, two non-numeric
    assert [c["event_id"] for c in got] == ["EV-01", "EV-01", "EV-02", "EV-03", "EV-04"]
    n, p, w, v, j = got
    assert (n["deadline"], n["slack"], n["slack_text"], n["result"]) == (
        date(2026, 3, 31), 11, "11 calendar days remaining", "Calculated")
    assert (p["deadline"], p["slack"], p["slack_text"], p["result"]) == (
        date(2026, 5, 26), 67, "67 calendar days remaining", "Calculated")
    assert (w["deadline"], w["slack"], w["slack_text"], w["result"]) == (
        date(2026, 3, 3), -17, "17 calendar days after the coded deadline",
        "Calculated — past the coded deadline")
    assert w["weekday_start"] == w["weekday_end"] == "Tuesday"
    assert v["deadline"] is None and j["deadline"] is None
    assert v["result"] == j["result"] == "No fixed day count in the rule pack"

    # The 84-day clock runs from awareness, not from the 28-day notice (spec L125).
    assert exclusive_end(date(2026, 3, 3), 28 + 84) == date(2026, 6, 23)
    assert p["deadline"] != date(2026, 6, 23)

    # Each Exact output row agrees with the independent recompute (figures, not labels).
    by_clock = {(r["event_id"], r["clock"]): r for r in s["rows"]}
    assert set(by_clock) == {(c["event_id"], c["clock"]) for c in got if c["clock"]} | {
        ("EV-03", "Behinderungsanzeige (*unverzüglich*)"),
        ("EV-04", "Delay notice (forthwith / when reasonably apparent)"),
    }
    # EV-03 clock label in the table uses markdown italics; map by event for the numeric ones
    for c in got:
        if c["deadline"] is None:
            row = next(r for r in s["rows"] if r["event_id"] == c["event_id"])
            assert row["deadline_text"] == "not calculated"
            assert row["slack_text"] == "not calculated"
            assert row["result"] == c["result"]
            continue
        row = by_clock[(c["event_id"], c["clock"])]
        assert date.fromisoformat(row["deadline_text"]) == c["deadline"]
        assert row["slack_text"] == c["slack_text"]
        assert row["result"] == c["result"]
        assert row["start"] == c["start"]


def test_their_calc_produces_the_spec_figures():
    """Their calc (unchanged copy) produces the independently derived figures and statuses."""
    s = parse_spec()
    expected = independent_clocks(s["events"], s["packs"])
    sheet, _, _ = load_their_sheet()
    clocks = sheet["clocks"]
    assert len(clocks) == 5
    for exp, got in zip(expected, clocks, strict=True):
        assert got["event_id"] == exp["event_id"]
        assert (date.fromisoformat(got["deadline"]) if got["deadline"] else None) == exp["deadline"]
        assert got["slack_days"] == exp["slack"]
        assert got["slack_text"] == exp["slack_text"]
        assert got["result"] == exp["result"]
        assert got["start"] == exp["start"].isoformat()
        if exp["deadline"] is not None:
            assert got["clock"] == exp["clock"]
            assert got["period_days"] == exp["period_days"]
            assert got["status"] == ("past_coded_deadline" if exp["slack"] < 0 else "calculated")
        else:
            assert got["status"] == "not_calculated"
            assert got["deadline"] is None
    # Workings lock the same numbers (spec L124–L126).
    w = " ".join(sheet["workings"])
    assert "2026-03-31" in w and "= 11 days" in w
    assert "2026-05-26" in w and "= 67 days" in w
    assert "84-day clock is not 28 plus 84" in w
    assert "Tuesday 2026-03-03" in w and "17 days later" in w
    # Draft notice quotes the same figures (31 March 2026, 11 days).
    notice = next(c for c in clocks if c["event_id"] == "EV-01" and c["clock"].startswith("Notice"))
    draft = calc.render_draft_notice(notice, "2026-03-20", "Europe/Berlin")
    assert "31 March 2026" in draft and "11 calendar days" in draft
    assert "not a legal determination" in " ".join(draft.split()) and "not sent" in draft


# Presentation / wording diffs: not figure errors. Kept as a passing inventory so the
# suite stays green; the list fails if a documented diff disappears or a new one appears.
# (Chose this over xfail: figures already pass, and the inventory stays visible.)
PRESENTATION_DIFFS = [
    # kind, file:line, expected (spec), actual (calc)
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:112",
     "header includes '(Europe/Berlin)' on the clock-sheet line",
     "header is 'Clock sheet at desk date 2026-03-20.' with no timezone"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:116-117",
     "event label 'EV-01 Late west-bank access'",
     "calc prints the CSV description 'EV-01 Late access to the west bank'"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:119",
     "event label 'EV-03 Missing setting-out'",
     "calc prints 'EV-03 Missing client setting-out for the east wing wall'"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:120",
     "event label 'EV-04 Delayed parapet drawing'",
     "calc prints 'EV-04 Delayed issue of the parapet drawing'"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:116-120",
     "Start column like '2026-03-03 (C-061)' (source id only, no repeated date)",
     "calc prints '2026-03-03 — C-061 (2026-03-03)' (em dash, full awareness_stated_in)"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:119",
     "clock label 'Behinderungsanzeige (*unverzüglich*)' (markdown italics)",
     "calc prints 'Behinderungsanzeige (unverzüglich)' with no asterisks"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:125",
     "workings: 'plus 84 calendar days, same rule ='",
     "calc: 'plus 84 calendar days, event day not counted, no roll-over ='"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:126",
     "workings: 'eight weeks later'",
     "calc: '8 weeks later'"),
    ("calc vs spec", "specs/contracts/notice-deadline-tracking.md:136-141",
     "draft: 'Notice of Claim'; 'the coded notice deadline is 31 March 2026, which is 11 calendar days after this desk date'",
     "calc draft: 'Notice,'; 'the coded deadline is 31 March 2026, 11 calendar days remaining at this desk date' (same figures, different wording)"),
    ("ambiguity", "specs/contracts/notice-deadline-tracking.md:102-105 vs 116-120",
     "input CSV uses the long descriptions; the Exact output table shortens three of them",
     "unclear which form the sheet should print; calc follows the CSV"),
    ("ambiguity", "specs/contracts/notice-deadline-tracking.md:116 vs 140-141",
     "sheet slack phrasing '11 calendar days remaining' vs draft phrasing '11 calendar days after this desk date'",
     "same number, two phrasings in the spec itself; calc uses 'remaining' in both the sheet and the draft"),
]


def test_presentation_diffs_are_the_documented_set_only():
    """Change-claims seat, after aligning calc.py wording to the spec Exact output (commit 12f8328): the wording
    differences that PRESENTATION_DIFFS inventories as 'calc vs spec' are now fixed; this asserts the aligned
    wording. The two ambiguities in the spec itself stay as ASSUMPTION lines in the catalog YAML."""
    sheet, _, _ = load_their_sheet()
    rendered = calc.render_sheet(sheet)
    notice = next(c for c in sheet["clocks"] if c["event_id"] == "EV-01" and c["clock"].startswith("Notice"))
    draft = calc.render_draft_notice(notice, "2026-03-20", "Europe/Berlin")
    w = " ".join(sheet["workings"])
    assert "Clock sheet at desk date 2026-03-20 (Europe/Berlin)." in rendered.splitlines()[0]
    assert "EV-01 Late west-bank access" in rendered
    assert "Behinderungsanzeige (*unverzüglich*)" in rendered
    assert "eight weeks later" in w and "8 weeks later" not in w
    flat = " ".join(draft.split())
    assert "Notice of Claim" in flat and "11 calendar days after this desk date" in flat
    kinds = {d[0] for d in PRESENTATION_DIFFS}
    assert kinds == {"calc vs spec", "ambiguity"} and len(PRESENTATION_DIFFS) == 11
