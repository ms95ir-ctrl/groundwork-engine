"""Reproduces the synthetic demo of spec 02 (notice deadline tracking) exactly, and the fail-closed rules."""
import json
from pathlib import Path

from lib.common import load

calc = load("notice-deadline-tracking", "calc")
F = Path(__file__).parent / "fixtures"
PACKS = json.loads((F / "rule-packs.json").read_text())
EVENTS = calc.parse_events((F / "events.csv").read_text())
ALL = {e["event_id"] for e in EVENTS}


def sheet(confirmed=ALL, events=EVENTS, packs=PACKS):
    return calc.compute_sheet(events, packs, "2026-03-20", confirmed)


def by(s):
    return {(c["event_id"], c["clock"]): c for c in s["clocks"]}


def test_spec_demo_numbers():
    c = by(sheet())
    n = c[("EV-01", "Notice, 28 calendar days")]
    assert (n["deadline"], n["slack_days"], n["slack_text"], n["result"]) == ("2026-03-31", 11, "11 calendar days remaining", "Calculated")
    p = c[("EV-01", "Fully detailed claim, 84 calendar days")]
    assert (p["deadline"], p["slack_days"], p["slack_text"]) == ("2026-05-26", 67, "67 calendar days remaining")
    e = c[("EV-02", "Compensation-event notice, 8 weeks")]
    assert (e["deadline"], e["slack_days"]) == ("2026-03-03", -17)
    assert e["slack_text"] == "17 calendar days after the coded deadline"
    assert e["result"] == "Calculated — past the coded deadline"
    for ev in ("EV-03", "EV-04"):
        x = [v for k, v in c.items() if k[0] == ev]
        assert len(x) == 1 and x[0]["deadline"] is None and x[0]["slack_text"] == "not calculated"
        assert x[0]["result"] == "No fixed day count in the rule pack"
    assert len(c) == 5


def test_84_is_not_28_plus_84_and_weekday():
    s = sheet()
    w = " ".join(s["workings"])
    assert "84-day clock is not 28 plus 84" in w
    assert "was a Tuesday; eight weeks later is Tuesday 2026-03-03" in w
    assert "does not say the compensation event is lost" in w


def test_fail_closed_unconfirmed():
    s = sheet(confirmed=set())
    assert all(c["deadline"] is None and c["status"] == "not_calculated" for c in s["clocks"])
    assert all("not person-confirmed" in c["reason"] for c in s["clocks"])
    assert calc.compute_sheet(EVENTS, PACKS, "2026-03-20", None)["clocks"][0]["deadline"] is None


def test_fail_closed_partial_confirmation():
    c = by(sheet(confirmed={"EV-01"}))
    assert c[("EV-01", "Notice, 28 calendar days")]["deadline"] == "2026-03-31"
    assert c[("EV-02", "Compensation-event notice, 8 weeks")]["deadline"] is None


def test_fail_closed_inferred_missing_pack_and_units():
    ev = dict(EVENTS[0], awareness_stated_in="")
    assert sheet(events=[ev])["clocks"][0]["reason"].startswith("awareness date not stated")
    ev = dict(EVENTS[0], rule_pack="NOT-LOADED")
    assert sheet(events=[ev])["clocks"][0]["reason"] == "rule pack not loaded or not named"
    bad = {"X": dict(PACKS["FIDIC-2017-20.2-lab-v1"], unit="working_day")}
    assert sheet(events=[dict(EVENTS[0], rule_pack="X")], packs=bad)["clocks"][0]["reason"].startswith("unit 'working_day'")
    bad = {"X": dict(PACKS["FIDIC-2017-20.2-lab-v1"], rollover="next_working_day")}
    assert "roll-over" in sheet(events=[dict(EVENTS[0], rule_pack="X")], packs=bad)["clocks"][0]["reason"]
    assert sheet(events=[dict(EVENTS[0], awareness_date="03/03/2026")])["clocks"][0]["deadline"] is None


def test_check_render_disclaimers():
    s = sheet()
    chk = calc.check_sheet(s, PACKS)
    assert chk["replay_matches"] and len(chk["not_calculated"]) == 2
    out = calc.render_sheet(s)
    assert "not a legal determination" in out and "Example dates" in out
    d = calc.render_draft_notice(by(s)[("EV-01", "Notice, 28 calendar days")], "2026-03-20", "Europe/Berlin")
    flat = d.replace("\n", " ")
    assert "31 March 2026" in d and "Notice of Claim" in d and "after this desk date" in d and "not a legal determination" in flat and "not sent" in d



SPEC_HEADER = ("Clock sheet at desk date 2026-03-20 (Europe/Berlin). "
               "Calculator version: `notice-clock-lab-0.1`. "
               "Every date is an aid for the director, not a legal determination.")
SPEC_ROWS = [
    "| EV-01 Late west-bank access | FIDIC-2017-20.2-lab-v1 | 2026-03-03 (C-061) | Notice, 28 calendar days | 2026-03-31 | 11 calendar days remaining | Calculated |",
    "| EV-01 Late west-bank access | FIDIC-2017-20.2-lab-v1 | 2026-03-03 (C-061) | Fully detailed claim, 84 calendar days | 2026-05-26 | 67 calendar days remaining | Calculated |",
    "| EV-02 Unforeseen ground at pit 3 | NEC4-ECC-61.3-lab-v1 | 2026-01-06 (SITE-017) | Compensation-event notice, 8 weeks | 2026-03-03 | 17 calendar days after the coded deadline | Calculated — past the coded deadline |",
    "| EV-03 Missing setting-out | VOB-B-2016-para6-lab-v1 | 2026-03-18 (C-070) | Behinderungsanzeige (*unverzüglich*) | not calculated | not calculated | No fixed day count in the rule pack |",
    "| EV-04 Delayed parapet drawing | JCT-SBC-2.27-lab-v1 | 2026-03-10 (MOM-018) | Delay notice (forthwith / when reasonably apparent) | not calculated | not calculated | No fixed day count in the rule pack |",
]
SPEC_WORKINGS = [
    "- EV-01 notice: 2026-03-03 plus 28 calendar days, event day not counted, no roll-over = 2026-03-31. Slack: 2026-03-31 minus 2026-03-20 = 11 days.",
    "- EV-01 particulars: 2026-03-03 plus 84 calendar days, same rule = 2026-05-26. Slack: 2026-05-26 minus 2026-03-20 = 67 days. The 84-day clock is not 28 plus 84.",
    "- EV-02: 2026-01-06 was a Tuesday; eight weeks later is Tuesday 2026-03-03. Desk date 2026-03-20 is 17 days later. The sheet does not say the compensation event is lost.",
]
SPEC_DRAFT_LINES = [
    "Notice of Claim, for the director's decision only.",
    "Event: late access to the west bank, as recorded in our letter C-061",
    "of 3 March 2026, which is the stated awareness date.",
    "the coded notice deadline is 31 March 2026, which is 11 calendar days",
    "after this desk date. This figure is an aid. It is not a legal",
    "determination.",
]


def test_exact_output_wording_matches_spec():
    """Clock sheet, workings and EV-01 draft match the spec Exact output wording (numbers already locked)."""
    s = sheet()
    out = calc.render_sheet(s)
    assert out.splitlines()[0] == SPEC_HEADER
    assert "not a legal determination" in out and "Example dates" in out
    assert "not a finding that a claim is lost or time-barred" in out
    for row in SPEC_ROWS + SPEC_WORKINGS:
        assert row in out, row
    d = calc.render_draft_notice(by(s)[("EV-01", "Notice, 28 calendar days")], "2026-03-20", "Europe/Berlin")
    for line in SPEC_DRAFT_LINES:
        assert line in d, line
    assert "11 calendar days remaining" not in d
