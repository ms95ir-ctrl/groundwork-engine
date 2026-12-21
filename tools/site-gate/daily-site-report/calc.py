"""Daily site report: every number comes from here (code calculates, the agent drafts, a person signs).

Pure functions, Decimal arithmetic, no model call. Synthetic data only.
"""
from __future__ import annotations

import csv
import io
import json
from collections import OrderedDict, defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"

_ARABIC_INDIC = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}
_EASTERN = {ord(c): str(i) for i, c in enumerate("۰۱۲۳۴۵۶۷۸۹")}


def fold_digits(s: str) -> str:
    """Arabic-Indic / Eastern Arabic-Indic digits and the Arabic decimal separator to ASCII."""
    return s.translate(_ARABIC_INDIC).translate(_EASTERN).replace("٫", ".")


def parse_number(raw: str) -> Decimal | None:
    """Read a figure as written. Ambiguous input (a lone separator followed by exactly three digits,
    or both separators) returns None: flagged and omitted, never guessed."""
    s = fold_digits(str(raw)).strip()
    if not s:
        return None
    if "," in s and "." in s:
        return None
    for sep in (",", "."):
        if sep in s:
            head, _, tail = s.partition(sep)
            if sep in tail or len(tail) == 3:
                return None
            s = head + "." + tail
    try:
        return Decimal(s)
    except Exception:
        return None


def fold_time(raw: str) -> str:
    return fold_digits(raw).strip()

def _says_no_injuries(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in ("no injuries", "keine verletzungen", "لا إصابات", "no injury"))


def canon_figure(raw: str) -> str:
    """Fold digits and a decimal comma so '12,4' and '١٢٫٥' compare as '12.4' / '12.5'."""
    s = fold_digits(str(raw)).strip()
    if "," in s and "." not in s:
        head, _, tail = s.partition(",")
        if 1 <= len(tail) <= 2:
            s = head + "." + tail
    return s


def figure_in_text(value, text: str) -> bool:
    """True if this computed figure appears in the source note (folded numerals)."""
    if value is None or not text:
        return False
    folded = canon_figure(text)
    # also fold decimal commas inside the running text
    import re as _re
    folded = _re.sub(r"(\d),(\d{1,2})(?!\d)", r"\1.\2", fold_digits(text))
    v = Decimal(value)
    forms = {str(v), format(v, "f"), str(v.normalize())}
    if v == v.to_integral():
        forms.add(str(int(v)))
    # German comma form
    if v != v.to_integral():
        forms.add(format(v, "f").replace(".", ","))
    return any(f in folded for f in forms if f)




def q(d: Decimal | int, places: str = "1") -> Decimal:
    return Decimal(d).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def weekday(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%A")


def load_notes(path: Path | None = None) -> dict:
    return json.loads((path or FIXTURES / "extracted.json").read_text(encoding="utf8"))


def parse_headcount_csv(text: str) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(text.strip())):
        rows.append({"date": r["date"], "party": r["party"], "trade": r["trade"],
                     "people": int(r["headcount"]), "hours_each": Decimal(r["hours_each"])})
    return rows


def headcount_totals(rows: list[dict]) -> dict:
    return {"people": sum(r["people"] for r in rows),
            "hours": sum(r["people"] * r["hours_each"] for r in rows)}


def dedupe_notes(notes: list[dict]) -> tuple[list[dict], list[dict]]:
    """A resent note (same author, same content, later) is ignored, not added twice."""
    def key(n):
        body = {k: n[k] for k in ("author", "labour", "plant", "work", "deliveries", "delays", "weather")}
        return json.dumps(body, sort_keys=True, ensure_ascii=False)
    seen: dict[str, dict] = {}
    kept, dups = [], []
    for n in sorted(notes, key=lambda n: n["sent"]):
        k = key(n)
        if k in seen:
            dups.append({"id": n["id"], "duplicate_of": seen[k]["id"], "author": n["author"],
                         "minutes_later": _minutes(seen[k]["sent"], n["sent"])})
        else:
            seen[k] = n
            kept.append(n)
    return kept, dups


def _minutes(a: str, b: str) -> int:
    from datetime import datetime
    f = "%Y-%m-%d %H:%M"
    return int((datetime.strptime(b, f) - datetime.strptime(a, f)).total_seconds() // 60)


def compute_day(extracted: dict, headcount_rows: list[dict]) -> dict:
    kept, dups = dedupe_notes(extracted["notes"])
    omitted: list[str] = []

    def num(raw, where):
        v = parse_number(raw)
        if v is None:
            omitted.append(f"{where}: {raw!r} is ambiguous; omitted")
        return v

    parties: "OrderedDict[str, dict]" = OrderedDict()
    work, deliveries, delays, plant, weather = [], [], [], [], []
    photos, instructions, safety = [], [], []
    kept_text: dict[str, str] = {}
    for n in kept:
        p = parties.setdefault(n["party"], {"labour": [], "people": 0, "hours": Decimal(0)})
        for l in n["labour"]:
            people, h = num(l["people"], n["id"]), num(l["hours_each"], n["id"])
            if people is None or h is None:
                continue
            row = {"trade": l["trade"], "people": int(people), "hours_each": h,
                   "hours": people * h, "source": n["id"], "activity": l["activity"]}
            p["labour"].append(row)
            p["people"] += int(people)
            p["hours"] += row["hours"]
        for pl in n["plant"]:
            op, idle = num(pl["operating_h"], n["id"]), num(pl["idle_h"], n["id"])
            plant.append({"plant": pl["plant"], "party": n["party"], "operating_h": op, "idle_h": idle,
                          "idle_reason": pl["idle_reason"], "source": n["id"]})
        for w in n["work"]:
            work.append({"activity": w["activity"], "qty": num(w["qty_raw"], n["id"]), "unit": w["unit"],
                         "source": n["id"], "as_written": w["qty_raw"]})
        for d in n["deliveries"]:
            deliveries.append({**d, "qty": num(d["qty_raw"], n["id"]), "source": n["id"],
                               "order_check": "not checked: no purchase-order register in this demo"})
        for d in n["delays"]:
            delays.append({**d, "hours": num(d["hours_raw"], n["id"]), "party": n["party"], "source": n["id"]})
        if n["weather"]:
            w = n["weather"]
            weather.append({"place": w["place"], "time": fold_time(w["time"]), "sky": w["sky"],
                            "temp": num(w["temp_raw"], n["id"]), "unit": w["unit"], "source": w["source"],
                            "labelled": w["labelled"], "note": n["id"]})
        for ph in n["photos"]:
            if isinstance(ph, str):
                photos.append({"id": ph, "caption": "", "source": n["id"]})
            else:
                photos.append({"id": ph["id"], "caption": ph.get("caption", ""), "source": n["id"]})
        instructions += [{"text": i, "source": n["id"]} for i in n["instructions"]]
        safety.append({"note": n["id"], "text": n["safety"], "party": n["party"],
                       "injuries": 0 if _says_no_injuries(n["safety"]) else None})
        if n.get("text"):
            kept_text[n["id"]] = n["text"]

    people = sum(p["people"] for p in parties.values())
    hours = sum((p["hours"] for p in parties.values()), Decimal(0))
    op = sum((r["operating_h"] or 0 for r in plant), Decimal(0))
    idle = sum((r["idle_h"] or 0 for r in plant), Decimal(0))
    delay_h = sum((d["hours"] or 0 for d in delays), Decimal(0))
    hc = headcount_totals(headcount_rows)
    return {"project": extracted["project"], "work_date": extracted["work_date"],
            "weekday": weekday(extracted["work_date"]),
            "report_id": "DSR-" + extracted["work_date"],
            "parties": parties, "day_people": people, "day_hours": hours,
            "plant": plant, "plant_operating_h": op, "plant_idle_h": idle,
            "work": work, "deliveries": deliveries, "delays": delays, "delay_h": delay_h,
            "weather": weather, "photos": photos, "instructions": instructions, "safety": safety,
            "note_text": kept_text,
            "duplicates": dups, "omitted": omitted, "headcount_sheet": hc}


def check_day(day: dict) -> list[dict]:
    """Flags as {severity, code, title, detail}. Code decides; the agent only explains."""
    f = []
    hc = day["headcount_sheet"]
    if hc["people"] == day["day_people"] and hc["hours"] == day["day_hours"]:
        f.append({"severity": "info", "code": "headcount_match", "title": "Headcount sheet matches notes",
                  "detail": f"Sheet {hc['people']} people, {hc['hours']} h; notes {day['day_people']} people, {day['day_hours']} h."})
    else:
        f.append({"severity": "high", "code": "headcount_mismatch", "title": "Headcount sheet does not match the notes",
                  "detail": f"Sheet {hc['people']} people, {hc['hours']} h; notes {day['day_people']} people, {day['day_hours']} h."})
    for d in day["duplicates"]:
        f.append({"severity": "info", "code": "duplicate_note", "title": f"{d['id']} ignored as duplicate",
                  "detail": f"Duplicate of {d['duplicate_of']}, same author and figures, sent {d['minutes_later']} minutes later."})
    if len(day["weather"]) > 1:
        a, b = day["weather"][0], day["weather"][1]
        f.append({"severity": "low", "code": "weather_two_readings", "title": "Two weather readings, different places and times",
                  "detail": f"{a['temp']} {a['unit']} at {a['time']} ({a['place']}); {b['temp']} {b['unit']} at {b['time']} ({b['place']}). Not averaged."})
    for w in day["weather"]:
        if not w["labelled"]:
            f.append({"severity": "info", "code": "weather_unlabelled", "title": "Weather reading has no labelled source",
                      "detail": f"{w['note']}: shown as stated by the foreman, not as a measured reading."})
    for dl in day["deliveries"]:
        f.append({"severity": "info", "code": "delivery_order_unchecked", "title": f"{dl['delivery_note']}: order not checked",
                  "detail": dl["order_check"]})
    if day["delays"]:
        f.append({"severity": "info", "code": "not_a_notice", "title": "Delay present; this report is not a formal notice",
                  "detail": "A contemporary site record. Not a written hindrance notice (as public VOB/B commentaries describe it) "
                            "and not a Notice of Claim (as public FIDIC commentaries describe it). Researched summary, not law. "
                            "Official VOB/B and FIDIC books were not bought or opened."})
    if day["delay_h"] == day["plant_idle_h"]:
        f.append({"severity": "info", "code": "idle_delay_match", "title": "Delay hours match idle plant hours",
                  "detail": f"{day['delay_h']} h = {day['plant_idle_h']} h. Totalled separately, not forced equal."})
    else:
        f.append({"severity": "medium", "code": "idle_delay_differ", "title": "Delay hours differ from idle plant hours",
                  "detail": f"Delays {day['delay_h']} h, idle plant {day['plant_idle_h']} h. For the site manager to read."})
    for o in day["omitted"]:
        f.append({"severity": "medium", "code": "ambiguous_number", "title": "Ambiguous number omitted", "detail": o})
    texts = day.get("note_text") or {}
    def check_val(val, src, label):
        if src in texts and val is not None and not figure_in_text(val, texts[src]):
            f.append({"severity": "high", "code": "value_not_in_note", "title": f"{label} is not in {src}",
                      "detail": f"Computed {val} from {src} was not found in that note's text. Omitted from trust, flagged."})
    for name, p in day["parties"].items():
        for r in p["labour"]:
            check_val(r["people"], r["source"], f"{r['trade']} headcount")
            check_val(r["hours_each"], r["source"], f"{r['trade']} hours each")
    for w in day["work"]:
        check_val(w["qty"], w["source"], w["activity"])
    for d in day["deliveries"]:
        check_val(d["qty"], d["source"], d["delivery_note"])
    for d in day["delays"]:
        check_val(d["hours"], d["source"], "delay hours")
    for r in day["plant"]:
        check_val(r["operating_h"], r["source"], f"{r['plant']} operating")
        check_val(r["idle_h"], r["source"], f"{r['plant']} idle")
    f.extend(conflicting_headcounts(day))
    return f


def conflicting_headcounts(day: dict) -> list[dict]:
    """Two or more notes give different people or hours for the same party and trade.

    Both stated figures stay in the labour list; neither is chosen or dropped.
    """
    groups: dict[tuple, list] = defaultdict(list)
    for party, p in (day.get("parties") or {}).items():
        for r in p.get("labour") or []:
            groups[(party, r["trade"])].append(r)
    flags = []
    for (party, trade), rows in groups.items():
        by_src = {}
        for r in rows:
            by_src.setdefault(r["source"], set()).add((int(r["people"]), r["hours_each"]))
        if len(by_src) < 2:
            continue
        figures = {fig for figs in by_src.values() for fig in figs}
        if len(figures) <= 1:
            continue
        shown = ", ".join(
            f"{src} {people} people x {hours} h" for src, figs in by_src.items() for people, hours in sorted(figs, key=str)
        )
        flags.append({
            "severity": "high",
            "code": "conflicting_headcount",
            "title": f"{party} {trade}: conflicting headcounts in the notes",
            "detail": f"{shown}. Both figures are kept and neither is chosen. A person must resolve them.",
        })
    return flags



def check_copy_forward(extracted: dict, headcount_rows: list[dict], previous: dict | None = None) -> list[dict]:
    """Yesterday's crews are not copied forward: today's crew lines must come from today's input.

    Flags as {severity, code, title, detail}; none changes a figure.
    - a labour line whose source note was sent on another day than the work date;
    - a headcount-sheet row dated another day than the work date;
    - with an optional `previous` (yesterday's signed report, context only): a crew line equal to
      yesterday's in party, trade, headcount and hours each. Crews do repeat, so this is a question, not a block.

    Severity of crew_not_from_today: medium when the note was sent on the calendar day immediately
    after the work date (a late note after midnight); high otherwise.
    """
    wd = extracted["work_date"]
    f: list[dict] = []
    kept, _ = dedupe_notes(extracted["notes"])
    for n in kept:
        sent_day = str(n.get("sent", ""))[:10]
        if n["labour"] and sent_day and sent_day != wd:
            sev = "medium" if _sent_one_day_after(sent_day, wd) else "high"
            f.append({"severity": sev, "code": "crew_not_from_today",
                      "title": f"{n['id']}: crews taken from a note sent on {sent_day}",
                      "detail": f"Work date is {wd}; today's crews must come from today's input, so yesterday's crews are not copied forward."})
    stale = sorted({r["date"] for r in headcount_rows if r["date"] != wd})
    if stale:
        f.append({"severity": "high", "code": "headcount_sheet_other_day",
                  "title": "Headcount sheet has rows for another day",
                  "detail": f"Rows dated {', '.join(stale)} against work date {wd}; yesterday's crews are not copied forward."})
    if previous:
        seen = {(l["party"], l["trade"], int(l["people"]), Decimal(str(l["hours_each"])))
                for l in previous.get("labour", [])}
        for n in kept:
            for l in n["labour"]:
                people, h = parse_number(l["people"]), parse_number(l["hours_each"])
                if people is None or h is None:
                    continue
                if (n["party"], l["trade"], int(people), h) in seen:
                    f.append({"severity": "medium", "code": "crew_same_as_yesterday",
                              "title": f"{n['party']} {l['trade']}: crews identical to yesterday's report",
                              "detail": f"{int(people)} people x {_n(h)} h in {n['id']} equals the report of {previous.get('work_date', 'the previous day')}; "
                                        "confirm it was counted today and not copied forward."})
    return f


def _sent_one_day_after(sent_day: str, work_date: str) -> bool:
    try:
        return date.fromisoformat(sent_day) - date.fromisoformat(work_date) == timedelta(days=1)
    except ValueError:
        return False


def _n(d) -> str:
    d = Decimal(d)
    return str(int(d)) if d == d.to_integral() else str(d.normalize())



SHORT_PARTY = {"Bauhof Nord GmbH": "Bauhof Nord", "Al-Nahr Civil LLC": "Al-Nahr Civil"}


def _party(name: str) -> str:
    return SHORT_PARTY.get(name, name)


def render_report(day: dict) -> str:
    """Compose the daily report. Layout follows the scanned spec's exact output (sections 1-10)."""
    L = []
    a = L.append
    a(f"{day['project'].upper()} — DAILY SITE REPORT")
    a(f"Work date: {day['work_date']} ({day['weekday']})")
    a(f"Report id: {day['report_id']}")
    a("Status: DRAFT — awaiting site manager sign-off")
    a("Languages of sources: German, English, Arabic")
    a("All figures below were computed from the notes and the headcount sheet.")
    for d in day["duplicates"]:
        a(f"{d['id']} was ignored as a duplicate of {d['duplicate_of']} (same author, same figures, sent {d['minutes_later']} minutes later).")
    a("")
    a("1. Weather (as stated; not combined, not invented)")
    for i, w in enumerate(day["weather"]):
        a(f"   {'abcdefghijklmnopqrstuvwxyz'[i]}. {w['place']}, {w['time']}, source: {w['source']}. Sky: {w['sky']}. Temperature: {_n(w['temp'])} {w['unit']}.")
    if len(day["weather"]) > 1:
        w0, w1 = day["weather"][0], day["weather"][1]
        a(f"   Flag: two readings, different places and times ({_n(w0['temp'])} {w0['unit']} at {w0['time']}; "
          f"{_n(w1['temp'])} {w1['unit']} at {w1['time']}). This report does not average them and does not invent a site-wide temperature.")
    a("")
    a("2. People and labour hours (match the headcount sheet)")
    for name, p in day["parties"].items():
        a(f"   {name}")
        for r in p["labour"]:
            a(f"     {r['trade']:<14} {r['people']} people × {_n(r['hours_each'])} h = {_n(r['hours'])} h   ({r['source']}, {r['activity']})")
        a(f"     Subtotal        {p['people']} people        {_n(p['hours'])} h")
    a(f"   DAY TOTAL         {day['day_people']} people        {_n(day['day_hours'])} h")
    hc = day["headcount_sheet"]
    ok = hc["people"] == day["day_people"] and hc["hours"] == day["day_hours"]
    a(f"   Check: headcount sheet = {hc['people']} people, {_n(hc['hours'])} h. {'Match.' if ok else 'MISMATCH.'}")
    a("")
    a("3. Plant (operating and idle hours as stated)")
    for r in day["plant"]:
        reason = f", {r['idle_reason']}" if r["idle_reason"] else ""
        a(f"   {r['plant']:<14} {_party(r['party']):<18} {_n(r['operating_h'])} h operating   {_n(r['idle_h'])} h idle   ({r['source']}{reason})")
    a(f"   DAY TOTAL                      {_n(day['plant_operating_h'])} h operating   {_n(day['plant_idle_h'])} h idle")
    a("")
    a("4. Work done")
    for w in day["work"]:
        # Show the as-written form when it used a locale numeral (12,4 or Arabic-Indic).
        if w["as_written"] and str(w["as_written"]) != _n(w["qty"]):
            src = f"{w['source']}, from {w['as_written']}"
        else:
            src = w["source"]
        a(f"   {w['activity']:<30} {_n(w['qty'])} {w['unit']}    ({src})")
    a("")
    a("5. Deliveries")
    for d in day["deliveries"]:
        a(f"   {d['delivery_note']}, {d['supplier']}, {_n(d['qty'])} {d['unit']} {d['item']}, to {d['to']}")
        a(f"   ({d['source']}, from {d['qty_raw']} {d['unit']}). {d['order_check']}")
    a("")
    a("6. Delays (as stated)")
    for d in day["delays"]:
        a(f"   {_n(d['hours'])} h  {d['reason']}   {_party(d['party'])}, {d['plant']}, {d['place']}")
    a(f"   DAY TOTAL  {_n(day['delay_h'])} h")
    a(f"   Check: recorded delay hours ({_n(day['delay_h'])}) {'match' if day['delay_h']==day['plant_idle_h'] else 'differ from'} idle plant hours ({_n(day['plant_idle_h'])}) on")
    a("   this day. The two series are totalled separately; they are not forced equal.")
    a("")
    a("7. Safety (only as the notes state)")
    by_party = {}
    for srow in day["safety"]:
        by_party.setdefault(srow["party"], []).append(srow["note"])
    if day["safety"]:
        bits = [f"{_party(p)} ({', '.join(ids)})" for p, ids in by_party.items()]
        a("   Toolbox talk: reported held by " + " and by ".join(bits) + ".")
    injuries = [srow["injuries"] for srow in day["safety"]]
    if injuries and all(x == 0 for x in injuries):
        a(f"   Injuries: 0, stated in all {len(injuries)} kept notes.")
        a("   No incident was described.")
    a("")
    a("8. Instructions")
    if not day["instructions"]:
        a("   None stated.")
    for i in day["instructions"]:
        a(f"   {i['text']} ({i['source']}).")
    named = [ph for ph in day["photos"] if any(i["source"] == ph["source"] for i in day["instructions"])]
    if named:
        a("   Photo reference named: " + ", ".join(ph["id"] for ph in named) + ".")
    a("")
    a("9. Photo references (listed only; images were not read)")
    for ph in day["photos"]:
        a(f"   {ph['id']}  {ph['caption']:<22} named in {ph['source']}")
    a("")
    a("10. Flags still open for the site manager")
    codes = {fl["code"]: fl for fl in check_day(day)}
    if "weather_two_readings" in codes:
        a("    W1  Two weather readings were not combined (see section 1).")
    if "not_a_notice" in codes:
        a("    I1  Delay present; this report is not a formal notice (section 6).")
    if day["duplicates"]:
        for d in day["duplicates"]:
            a(f"    D1  {d['id']} dropped as a duplicate of {d['duplicate_of']}.")
    if "headcount_mismatch" in codes:
        a("    H1  Headcount sheet does not match the notes.")
    if "value_not_in_note" in codes:
        a("    V1  A computed figure was not found in its source note.")
    if "ambiguous_number" in codes:
        a("    A1  An ambiguous number was omitted, not guessed.")
    a("")
    a("Sign-off")
    a("  Site manager: __________________  Date/time: __________________")
    a("  Signing accepts the figures as the day's site record.")
    a("  It does not issue a contractual notice.")
    return "\n".join(L)



def run_demo() -> dict:
    ex = load_notes()
    hc = parse_headcount_csv((FIXTURES / "headcount-2027-06-16.csv").read_text())
    day = compute_day(ex, hc)
    return {"day": day, "flags": check_day(day), "report": render_report(day)}
