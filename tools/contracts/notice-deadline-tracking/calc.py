"""Notice deadline tracking: deterministic date maths. No model calls.

Fail closed: no deadline unless (1) a person confirmed the awareness date, (2) the date is stated in a
source (not inferred), (3) the named authored rule pack is loaded and numeric, (4) unit, period type and
roll-over are ones this calculator implements. Anything else is `not calculated` with the reason.

Lab first-day rule (authored in the spec, a lab choice, not a finding about any contract):
the start day is not counted; n calendar days / n weeks end on start + n days / n*7 days; no roll-over.
A computed deadline is an aid for a person, never a legal determination.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date, timedelta

CALCULATOR_VERSION = "notice-clock-lab-0.1"
NC = "not calculated"
DISCLAIMER = ("Every date is an aid for the director, not a legal determination. It is computed in code from an "
              "authored lab rule pack, not from the contract text, and it is not a finding that a claim is "
              "lost or time-barred.")
EXAMPLE_LABEL = ("Example dates: all dates in this output are synthetic example dates from the fictional demo "
                 "project (March 2026 demo), not real events.")
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SUPPORTED_UNITS = {"calendar_day", "calendar_week"}
WEEK_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
              7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
# Exact output short Event labels (events.csv keeps the longer source descriptions).
DISPLAY_NAME = {
    "EV-01": "Late west-bank access",
    "EV-02": "Unforeseen ground at pit 3",
    "EV-03": "Missing setting-out",
    "EV-04": "Delayed parapet drawing",
}


def source_id(src: str) -> str:
    """Letter or minutes id only: 'C-061 (2026-03-03)' / 'MOM-018 item 3.1 (2026-03-10)' -> C-061 / MOM-018."""
    import re
    m = re.match(r"([A-Za-z0-9-]+)", (src or "").strip())
    return m.group(1) if m else (src or "")


def start_stated(start_iso, src: str) -> str:
    sid = source_id(src)
    if not start_iso:
        return f"{NC} ({sid})" if sid else NC
    return f"{start_iso} ({sid})" if sid else start_iso


def display_name(event: dict) -> str:
    return DISPLAY_NAME.get(event["event_id"], event["description"])


def parse_events(text: str) -> list[dict]:
    return [dict(r) for r in csv.DictReader(io.StringIO(text.strip()))]


def _iso(s):
    try:
        return date.fromisoformat(str(s).strip())
    except (ValueError, TypeError):
        return None


def _result_text(slack: int) -> tuple[str, str]:
    if slack >= 0:
        return f"{slack} calendar days remaining", "Calculated"
    return f"{-slack} calendar days after the coded deadline", "Calculated — past the coded deadline"


def _nc(event, pack_id, label, reason, start=None, source=None):
    return {"event_id": event["event_id"], "description": event["description"],
            "display_name": display_name(event), "rule_pack": pack_id,
            "start": start, "start_source": source, "start_stated": start_stated(start, source or ""),
            "clock": label, "period_days": None,
            "deadline": None, "slack_days": None, "slack_text": NC, "result": reason,
            "status": "not_calculated", "reason": reason}


def _clock_defs(pack: dict):
    """-> list of (label, days) or None for non-numeric obligation."""
    if "notice_days" in pack:
        out = [(f"Notice, {pack['notice_days']} calendar days", int(pack["notice_days"]))]
        if "particulars_days" in pack:
            out.append((f"Fully detailed claim, {pack['particulars_days']} calendar days", int(pack["particulars_days"])))
        return out
    if "notice_weeks" in pack:
        w = int(pack["notice_weeks"])
        return [(f"Compensation-event notice, {w} weeks", w * 7)]
    return None


def compute_clock(event: dict, pack_id: str, pack: dict | None, label: str, days: int | None,
                  desk: date, confirmed: bool) -> dict:
    start = _iso(event.get("awareness_date"))
    src = event.get("awareness_stated_in") or ""
    s_iso = start.isoformat() if start else None
    if not confirmed:
        return _nc(event, pack_id, label, "awareness date not person-confirmed", s_iso, src)
    if not src.strip():
        return _nc(event, pack_id, label, "awareness date not stated in a source (inferred dates are not used)", s_iso, src)
    if start is None:
        return _nc(event, pack_id, label, "awareness date missing or not a valid ISO date", None, src)
    if pack is None:
        return _nc(event, pack_id, label, "rule pack not loaded or not named", s_iso, src)
    if days is None:
        return _nc(event, pack_id, label, "No fixed day count in the rule pack", s_iso, src)
    if pack.get("unit") not in SUPPORTED_UNITS:
        return _nc(event, pack_id, label, f"unit {pack.get('unit')!r} has no lab definition", s_iso, src)
    if pack.get("period_type") != "event_exclusive":
        return _nc(event, pack_id, label, "period type not implemented", s_iso, src)
    if pack.get("rollover") != "none":
        return _nc(event, pack_id, label, "roll-over rule not implemented", s_iso, src)
    deadline = start + timedelta(days=days)
    slack = (deadline - desk).days
    slack_text, result = _result_text(slack)
    return {"event_id": event["event_id"], "description": event["description"],
            "display_name": display_name(event), "rule_pack": pack_id,
            "start": s_iso, "start_source": src, "start_stated": start_stated(s_iso, src),
            "clock": label, "period_days": days,
            "deadline": deadline.isoformat(), "slack_days": slack, "slack_text": slack_text,
            "result": result, "status": "past_coded_deadline" if slack < 0 else "calculated", "reason": None}


def compute_sheet(events: list[dict], packs: dict, desk_date: str, confirmed_events: set | None,
                  example_dates: bool = True, timezone: str = "Europe/Berlin") -> dict:
    """confirmed_events: ids of events whose awareness date a person confirmed. None/empty => nothing calculated."""
    desk = _iso(desk_date)
    if desk is None:
        raise ValueError("desk_date must be ISO")
    confirmed_events = confirmed_events or set()
    clocks = []
    for ev in events:
        pid = ev.get("rule_pack", "")
        pack = packs.get(pid)
        ok = ev["event_id"] in confirmed_events
        defs = _clock_defs(pack) if pack else None
        if pack is None:
            clocks.append(compute_clock(ev, pid, None, "Clock (no rule pack)", None, desk, ok))
        elif defs is None:
            label = {"unverzueglich_written_notice": "Behinderungsanzeige (*unverzüglich*)",
                     "forthwith_when_delay_reasonably_apparent": "Delay notice (forthwith / when reasonably apparent)"
                     }.get(pack.get("obligation"), "Obligation without a day count")
            clocks.append(compute_clock(ev, pid, pack, label, None, desk, ok))
        else:
            for label, d in defs:
                clocks.append(compute_clock(ev, pid, pack, label, d, desk, ok))
    return {"calculator_version": CALCULATOR_VERSION, "desk_date": desk_date, "timezone": timezone,
            "example_dates": example_dates,
            "clocks": clocks, "workings": workings(clocks, packs, desk_date),
            "disclaimer": DISCLAIMER, "example_label": EXAMPLE_LABEL if example_dates else ""}


def workings(clocks: list[dict], packs: dict, desk_date: str) -> list[str]:
    out = []
    for c in clocks:
        if c["status"] == "not_calculated":
            continue
        start = _iso(c["start"])
        kind = "notice" if c["clock"].startswith(("Notice", "Compensation")) else "particulars"
        n = c["period_days"]
        if c["clock"].startswith("Compensation"):
            weeks = n // 7
            weeks_s = WEEK_WORDS.get(weeks, str(weeks))
            out.append(f"{c['event_id']}: {c['start']} was a {WEEKDAYS[start.weekday()]}; {weeks_s} weeks later is "
                       f"{WEEKDAYS[(start + timedelta(days=n)).weekday()]} {c['deadline']}. Desk date {desk_date} is "
                       f"{abs(c['slack_days'])} days {'later' if c['slack_days'] < 0 else 'earlier'}."
                       + (" The sheet does not say the compensation event is lost." if c["slack_days"] < 0 else ""))
        elif kind == "particulars":
            out.append(f"{c['event_id']} particulars: {c['start']} plus {n} calendar days, same rule = "
                       f"{c['deadline']}. Slack: {c['deadline']} minus {desk_date} = {c['slack_days']} days. "
                       "The 84-day clock is not 28 plus 84.")
        else:
            out.append(f"{c['event_id']} {kind}: {c['start']} plus {n} calendar days, event day not counted, no roll-over = "
                       f"{c['deadline']}. Slack: {c['deadline']} minus {desk_date} = {c['slack_days']} days.")
    return out


def check_sheet(sheet: dict, packs: dict) -> dict:
    """Replay each count with ordinals (independent of timedelta) and list what stayed not calculated."""
    desk = _iso(sheet["desk_date"]).toordinal()
    bad = []
    for c in sheet["clocks"]:
        if c["deadline"]:
            exp = _iso(c["start"]).toordinal() + c["period_days"]
            if exp != _iso(c["deadline"]).toordinal() or exp - desk != c["slack_days"]:
                bad.append(f"{c['event_id']} {c['clock']}")
    return {"replay_matches": not bad, "replay_differences": bad,
            "start_dates": {c["event_id"]: c["start_source"] for c in sheet["clocks"]},
            "rule_packs": sorted({c["rule_pack"] for c in sheet["clocks"]}),
            "calculator_version": sheet["calculator_version"],
            "not_calculated": [f"{c['event_id']} {c['clock']}: {c['reason']}" for c in sheet["clocks"] if c["status"] == "not_calculated"]}


def render_sheet(sheet: dict) -> str:
    tz = sheet.get("timezone") or "Europe/Berlin"
    header = (f"Clock sheet at desk date {sheet['desk_date']} ({tz}). "
              f"Calculator version: `{sheet['calculator_version']}`. "
              "Every date is an aid for the director, not a legal determination.")
    L = [header]
    extra = sheet.get("disclaimer") or ""
    first = "Every date is an aid for the director, not a legal determination."
    if extra.startswith(first):
        extra = extra[len(first):].strip()
    if extra:
        L.append(extra)
    if sheet.get("example_dates"):
        L.append(sheet.get("example_label") or EXAMPLE_LABEL)
    L += ["", "| Event | Rule pack | Start (stated) | Clock | Deadline | Slack at desk date | Result |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for c in sheet["clocks"]:
        ev = f"{c['event_id']} {c.get('display_name') or c['description']}"
        start = c.get("start_stated") or start_stated(c.get("start"), c.get("start_source") or "")
        L.append(f"| {ev} | {c['rule_pack']} | {start} | "
                 f"{c['clock']} | {c['deadline'] or NC} | {c['slack_text']} | {c['result']} |")
    L += ["", "Coded workings (locked in the output):"] + [f"- {w}" for w in sheet["workings"]]
    return "\n".join(L)


def render_draft_notice(clock: dict, desk_date: str, tz: str, contractor="Northspan Civil Ltd",
                        project="Willow Brook Culvert (WB-CUL-01)", employer="Riverside Lab Authority") -> str:
    """Code template used when the agent draft fails the figure check, and for non-numeric obligations."""
    from datetime import date as _d
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
              "October", "November", "December"]

    def ld(s):
        d = _d.fromisoformat(s)
        return f"{d.day} {months[d.month - 1]} {d.year}"
    head = (f"{contractor}  —  {project}  [fictional]\nDraft notice  |  not sent  |  desk date {desk_date} ({tz})\n\n"
            f"To: the Engineer, {employer}\n\n")
    if clock.get("deadline") and str(clock.get("clock", "")).startswith("Notice"):
        sid = source_id(clock.get("start_source") or "")
        body = (f"Notice of Claim, for the director's decision only.\n"
                f"Event: {clock['description'].lower()}, as recorded in our letter {sid}\n"
                f"of {ld(clock['start'])}, which is the stated awareness date.\n"
                f"Lab clock ({clock['rule_pack']}, {CALCULATOR_VERSION}):\n"
                f"the coded notice deadline is {ld(clock['deadline'])}, which is {clock['slack_days']} calendar days\n"
                f"after this desk date. This figure is an aid. It is not a legal\n"
                f"determination.\n")
    elif clock.get("deadline"):
        body = (f"Notice of Claim, for the director's decision only.\n"
                f"Event {clock['event_id']}: {clock['description'].lower()}, stated awareness date "
                f"{ld(clock['start']) if clock['start'] else NC} ({source_id(clock.get('start_source') or '')}).\n"
                f"Lab clock ({clock['rule_pack']}, {CALCULATOR_VERSION}): {clock['clock']}; the coded deadline is "
                f"{ld(clock['deadline'])}, which is {clock['slack_days']} calendar days after this desk date. "
                "This figure is an aid. It is not a legal determination.\n")
    else:
        body = (f"Notice, for the director's decision only.\n"
                f"Event {clock['event_id']}: {clock['description'].lower()}, stated awareness date "
                f"{ld(clock['start']) if clock['start'] else NC} ({clock['start_source']}).\n"
                f"Lab clock ({clock['rule_pack']}, {CALCULATOR_VERSION}): {clock['clock']}: {NC} — {clock['reason']}. "
                "No deadline is stated. This is an aid. It is not a legal determination.\n")
    return head + body + "\nWe will issue this notice only if the director decides to send it.\n"


# ---- findings rules (5 Dec, brief F): computed in code; a deadline is an aid, never a legal determination ----
RULES = {  # code -> (severity, title); mirrored in catalog/contracts/notice-deadline-tracking.yaml findings_rules (a test keeps them equal)
    "NT-AWARENESS-FUTURE": ("high", "Awareness date is after the desk date"),
    "NT-AWARENESS-AFTER-SOURCE": ("medium", "Awareness date is later than the cited source's own date"),
    "NT-DEADLINE-WEEKEND": ("info", "Coded deadline falls on a weekend"),
    "NT-PARTICULARS-OPEN": ("medium", "Notice clock has passed; the detailed-claim clock is still running"),
    "NT-DUPLICATE-EVENT": ("low", "Possible duplicate event"),
    "NT-NOTICE-STATUS-UNCLEAR": ("low", "Notice status is not yes or no"),
    "NT-RULE-PACK-NOT-LOADED": ("medium", "Event names a rule pack that is not loaded"),
}
_SRC_DATE = re.compile(r"\((\d{4}-\d{2}-\d{2})\)")


def _hit(code: str, detail: str, ids: list[str]) -> dict:
    sev, title = RULES[code]
    return {"code": code, "severity": sev, "title": title, "detail": detail, "ids": ids}


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def rule_findings(events: list[dict], packs: dict, sheet: dict, desk_date: str) -> list[dict]:
    """One hit per rule that fires, listing event ids. Dates and day counts come from code (sheet, calendar), never a model."""
    desk = _iso(desk_date)
    hits = []
    ids = lambda xs: [e["event_id"] for e in xs]
    future = [(e, d) for e in events if (d := _iso(e.get("awareness_date"))) and desk and d > desk]
    if future:
        hits.append(_hit("NT-AWARENESS-FUTURE", "; ".join(f"{e['event_id']}: {d}" for e, d in future)
                         + f", after the desk date {desk_date}. Check the date or the desk date; no clock should start in the future.",
                         ids([e for e, _ in future])))
    late = []
    for e in events:
        a, m = _iso(e.get("awareness_date")), _SRC_DATE.search(e.get("awareness_stated_in") or "")
        s = _iso(m.group(1)) if m else None
        if a and s and a > s:
            late.append((e, a, s))
    if late:
        hits.append(_hit("NT-AWARENESS-AFTER-SOURCE", "; ".join(f"{e['event_id']}: awareness {a}, cited source dated {s}" for e, a, s in late)
                         + ". A source cannot state an awareness date later than its own date; a person checks both.", ids([e for e, _, _ in late])))
    clocks = sheet.get("clocks", [])
    wk = [c for c in clocks if c.get("deadline") and (_iso(c["deadline"]) or date(2000, 1, 3)).weekday() >= 5]
    if wk:
        hits.append(_hit("NT-DEADLINE-WEEKEND", "; ".join(f"{c['event_id']} {c['clock']}: {c['deadline']} is a {WEEKDAYS[_iso(c['deadline']).weekday()]}" for c in wk)
                         + ". The lab rule has no roll-over, so the date is not moved. A person checks the contract's own rule.",
                         sorted({c["event_id"] for c in wk})))
    open_ev = []
    for eid in dict.fromkeys(c["event_id"] for c in clocks):
        mine = [c for c in clocks if c["event_id"] == eid]
        notice = [c for c in mine if c["clock"].startswith(("Notice", "Compensation")) and c["status"] == "past_coded_deadline"]
        part = [c for c in mine if c["clock"].startswith("Fully detailed") and c["status"] == "calculated"]
        if notice and part:
            open_ev.append((eid, notice[0]["deadline"], part[0]["deadline"]))
    if open_ev:
        hits.append(_hit("NT-PARTICULARS-OPEN", "; ".join(f"{e}: notice clock coded {n}, detailed-claim clock coded {p}" for e, n, p in open_ev)
                         + ". Not a finding that anything is lost; take advice.", [e for e, _, _ in open_ev]))
    dup, seen = [], {}
    for e in events:
        for key in (("id", e["event_id"]), ("awareness", (e.get("awareness_date"), e.get("rule_pack"))), ("text", _norm(e.get("description")))):
            if key[1] in (None, "", (None, None)) or (key[0] == "awareness" and not key[1][0]):
                continue
            if key in seen and seen[key] is not e:
                dup.append((seen[key]["event_id"], e["event_id"], {"id": "same event id", "awareness": "same awareness date and rule pack", "text": "same description"}[key[0]]))
            seen.setdefault(key, e)
    if dup:
        hits.append(_hit("NT-DUPLICATE-EVENT", "; ".join(f"{a} and {b} ({why})" for a, b, why in dict.fromkeys(dup)) + ". Check before two clocks are tracked.",
                         sorted({i for a, b, _ in dup for i in (a, b)})))
    unclear = [e for e in events if str(e.get("notice_already_sent", "")).strip().lower() not in ("yes", "no")]
    if unclear:
        hits.append(_hit("NT-NOTICE-STATUS-UNCLEAR", "; ".join(f"{e['event_id']}: '{e.get('notice_already_sent', '')}'" for e in unclear)
                         + ". Only yes or no is read; anything else is not treated as sent.", ids(unclear)))
    nopack = [e for e in events if not str(e.get("rule_pack") or "").strip() or e.get("rule_pack") not in packs]
    if nopack:
        hits.append(_hit("NT-RULE-PACK-NOT-LOADED", "; ".join(f"{e['event_id']}: '{e.get('rule_pack') or ''}'" for e in nopack)
                         + ". No clock is calculated for these events.", ids(nopack)))
    return hits
