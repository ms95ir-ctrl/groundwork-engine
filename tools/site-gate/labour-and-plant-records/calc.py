"""Labour and plant register: hours are count x hours_each or as stated; no 8-hour default is ever applied."""
from __future__ import annotations

import csv
import io
from collections import OrderedDict
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import date, timedelta
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
SHORT = {"Bauhof Nord GmbH": "Bauhof Nord", "Al-Nahr Civil LLC": "Al-Nahr Civil"}
UNIT = {"m2": "m²", "m": "m", "m3": "m³"}
# Demo lexicon (fictional project). Unknown names are kept as written and flagged, never dropped.
KNOWN_TRADES = {"Steel fixers", "Carpenters", "Miners", "Fitters"}
KNOWN_PLANTS = {"Mobile crane", "MTBM", "Concrete pump"}



def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text.strip())))



def hours_from(raw, unit: str | None = None) -> D:
    """Interpret a time quantity. Default unit is hours; `min` / `minutes` is converted (÷ 60)."""
    v = D(str(raw).strip())
    u = (unit or "h").strip().lower()
    if u in {"min", "mins", "minute", "minutes"}:
        return v / D(60)
    return v


def _minutes_past_midnight(raw: str) -> int:
    hh, mm = raw.strip().split(":")
    return int(hh) * 60 + int(mm)


def split_shift(date_str: str, start: str, end: str) -> list[tuple[str, D]]:
    """Hours on each calendar date for a shift. An end clock at or before the start crosses midnight."""
    a, b = _minutes_past_midnight(start), _minutes_past_midnight(end)
    if b > a:
        return [(date_str, (D(b) - D(a)) / D(60))]
    first = (D(24 * 60) - D(a)) / D(60)
    second = D(b) / D(60)
    nxt = (date.fromisoformat(date_str) + timedelta(days=1)).isoformat()
    return [(date_str, first), (nxt, second)]


def expand_labour_rows(labour) -> tuple[list[dict], list[dict]]:
    """Split a row with start/end that crosses midnight into one row per calendar date.

    Hours for each part come from split_shift (code), not from a guessed hours_each on one date.
    Rows without both start and end are left unchanged.
    """
    out, splits = [], []
    for r in labour:
        start = (r.get("start") or r.get("shift_start") or "").strip()
        end = (r.get("end") or r.get("shift_end") or "").strip()
        if not (start and end):
            out.append(r)
            continue
        parts = split_shift(r["date"], start, end)
        if len(parts) > 1:
            splits.append({"source": r, "parts": parts})
        for d, h in parts:
            nr = dict(r)
            nr["date"] = d
            nr["hours_each"] = str(h)
            nr["hours_unit"] = "h"
            out.append(nr)
    return out, splits


def r2(x: D) -> D:
    return x.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def compute_register(labour, plant, quantities, delay_hours: int | None = None, delay_by_day: dict | None = None,
                     known_trades=None, known_plants=None) -> dict:
    """known_trades / known_plants: the project's own trade and plant lists (default: the demo's)."""
    trades_ok = set(known_trades) if known_trades else KNOWN_TRADES
    plants_ok = set(known_plants) if known_plants else KNOWN_PLANTS
    labour, midnight_shifts = expand_labour_rows(labour)
    missing = []
    unknown_trades, unknown_plants = [], []
    labour_by_key = {}
    by_trade: "OrderedDict[tuple, dict]" = OrderedDict()
    by_activity: "OrderedDict[str, D]" = OrderedDict()
    by_party_day: dict[str, dict[str, D]] = {}
    people_day: dict[str, int] = {}
    for r in labour:
        if r["hours_each"] in ("", None) or r["people"] in ("", None):
            missing.append(r)          # flagged, left empty, never defaulted to 8 h
            continue
        n, h = int(r["people"]), hours_from(r["hours_each"], r.get("hours_unit"))
        if r["trade"] not in trades_ok:
            unknown_trades.append(r)
        k = (r["trade"], r["party"], r["activity"])
        t = by_trade.setdefault(k, {"trade": r["trade"], "party": r["party"], "activity": r["activity"],
                                    "people_days": 0, "hours": D(0), "hours_each_set": set(),
                                    "people_by_date": OrderedDict()})
        t["people_days"] += n
        t["hours"] += n * h
        t["hours_each_set"].add(h)
        t["people_by_date"][r["date"]] = t["people_by_date"].get(r["date"], 0) + n
        labour_by_key[(r["date"], r["party"], r["trade"])] = labour_by_key.get((r["date"], r["party"], r["trade"]), D(0)) + n * h
        by_activity[r["activity"]] = by_activity.get(r["activity"], D(0)) + n * h
        by_party_day.setdefault(r["party"], {})
        by_party_day[r["party"]][r["date"]] = by_party_day[r["party"]].get(r["date"], D(0)) + n * h
        people_day[r["date"]] = people_day.get(r["date"], 0) + n
    days = sorted(people_day)
    week_hours = sum((t["hours"] for t in by_trade.values()), D(0))
    day_hours = {d: sum((v.get(d, D(0)) for v in by_party_day.values()), D(0)) for d in days}
    party_hours = {p: sum(v.values(), D(0)) for p, v in by_party_day.items()}
    pdays = sum(people_day.values())

    by_plant: "OrderedDict[tuple, dict]" = OrderedDict()
    by_pact: "OrderedDict[str, dict]" = OrderedDict()
    for r in plant:
        op, idle = hours_from(r["operating_h"], r.get("operating_unit")), hours_from(r["idle_h"], r.get("idle_unit"))
        if r["plant"] not in plants_ok:
            unknown_plants.append(r)
        k = (r["plant"], r["party"], r["activity"])
        p = by_plant.setdefault(k, {"plant": r["plant"], "party": r["party"], "activity": r["activity"],
                                    "operating": D(0), "idle": D(0), "reasons": [],
                                    "operating_by_day": OrderedDict(), "idle_by_day": OrderedDict()})
        p["operating"] += op
        p["idle"] += idle
        p["operating_by_day"][r["date"]] = p["operating_by_day"].get(r["date"], D(0)) + op
        p["idle_by_day"][r["date"]] = p["idle_by_day"].get(r["date"], D(0)) + idle
        if idle > 0:
            p["reasons"].append({"date": r["date"], "hours": idle, "reason": r["idle_reason"]})
        a = by_pact.setdefault(r["activity"], {"operating": D(0), "idle": D(0)})
        a["operating"] += op
        a["idle"] += idle
    plant_op = sum((p["operating"] for p in by_plant.values()), D(0))
    plant_idle = sum((p["idle"] for p in by_plant.values()), D(0))

    rates = []
    for qrow in quantities:
        hrs = by_activity.get(qrow["activity"])
        qty = D(qrow["actual_qty"])
        rates.append({"activity": qrow["activity"], "hours": hrs, "qty": qty, "unit": qrow["unit"],
                      "rate": r2(hrs / qty) if hrs is not None and qty else None})
    out = {"by_trade": list(by_trade.values()), "by_activity": dict(by_activity), "by_party_day": by_party_day,
            "days": days, "people_by_day": people_day, "people_days": pdays, "day_hours": day_hours,
            "party_hours": party_hours, "week_hours": week_hours,
            "avg_headcount": (D(pdays) / len(days)).quantize(D("0.1"), rounding=ROUND_HALF_UP),
            "peak_headcount": max(people_day.values()), "peak_day": max(people_day, key=people_day.get),
            "by_plant": list(by_plant.values()), "by_plant_activity": dict(by_pact),
            "plant_operating": plant_op, "plant_idle": plant_idle,
            "delay_hours": (sum(delay_by_day.values()) if delay_hours is None and delay_by_day else delay_hours),
            "delay_by_day": delay_by_day or {},
            "rates": rates, "missing_hours_rows": missing,
            "unknown_trades": unknown_trades, "unknown_plants": unknown_plants, "labour_by_key": labour_by_key,
            "register_id": "LPR-" + _isoweek(days[0]) if days else "LPR-unknown",
            "period": (days[0], days[-1]) if days else ("", "")}
    if midnight_shifts:
        out["midnight_shifts"] = midnight_shifts  # omitted when empty so the demo transcript stays unchanged
    return out



def _isoweek(iso: str) -> str:
    y, w, _ = date.fromisoformat(iso).isocalendar()
    return f"{y}-W{w:02d}"


def compare_hours_sheet(reg: dict, sheet_rows: list[dict]) -> list[dict]:
    """A contractor hours sheet is a check only. The signed daily wins on a mismatch."""
    flags = []
    # sheet rows: date, party, trade, people, hours_each
    from collections import defaultdict
    sheet = defaultdict(lambda: D(0))
    for r in sheet_rows:
        if r.get("hours_each") in ("", None):
            continue
        sheet[(r["date"], r["party"], r["trade"])] += int(r["people"]) * D(r["hours_each"])
    # rebuild register keys by date/party/trade from... we don't keep per-day trade hours in by_trade.
    # Accept an optional side-by-side: caller passes signed daily labour rows too? Simpler: compare week trade totals
    # if the sheet has date-level rows, we need the source labour. Store labour_by_key on the register.
    src = reg.get("labour_by_key") or {}
    for key, sh in sheet.items():
        daily_h = src.get(key)
        if daily_h is None:
            flags.append({"severity": "medium", "code": "hours_sheet_disagrees",
                          "title": f"{key[0]} {key[2]}: hours sheet has no matching signed daily row",
                          "detail": f"Sheet {sh} h. The signed daily wins; the sheet is not merged."})
        elif daily_h != sh:
            flags.append({"severity": "medium", "code": "hours_sheet_disagrees",
                          "title": f"{key[0]} {key[2]}: hours sheet disagrees with the signed daily",
                          "detail": f"Sheet {sh} h vs signed daily {daily_h} h. The daily wins until a human reopens that day."})
    return flags

def check_register(reg: dict, weekly_totals: dict | None = None, hours_sheet=None) -> list[dict]:
    f = []
    for r in reg["missing_hours_rows"]:
        f.append({"severity": "high", "code": "missing_hours", "title": f"{r['date']} {r['trade']}: hours missing",
                  "detail": "Flagged and left empty. No standard shift applied."})
    if reg["delay_hours"] is not None:
        if reg["delay_hours"] == reg["plant_idle"]:
            f.append({"severity": "info", "code": "idle_delay_match", "title": "Idle and delay hours match this week",
                      "detail": f"{reg['delay_hours']} = {reg['plant_idle']}. Both stay visible."})
        else:
            f.append({"severity": "medium", "code": "idle_delay_differ", "title": "Idle and delay hours differ",
                      "detail": f"Delay {reg['delay_hours']} h, idle plant {reg['plant_idle']} h."})
    if weekly_totals:
        ok = (reg["week_hours"] == weekly_totals["labour_h"] and reg["plant_operating"] == weekly_totals["plant_operating_h"]
              and reg["plant_idle"] == weekly_totals["plant_idle_h"])
        if ok:
            f.append({"severity": "info", "code": "agrees_with_weekly", "title": "Register agrees with weekly progress totals",
                      "detail": f"Labour {reg['week_hours']} h and plant {reg['plant_operating']} + {reg['plant_idle']} h."})
        else:
            f.append({"severity": "high", "code": "weekly_mismatch", "title": "Register disagrees with weekly progress totals",
                      "detail": f"Register labour {reg['week_hours']} h vs weekly {weekly_totals['labour_h']} h."})
    for r in reg.get("unknown_trades") or []:
        f.append({"severity": "medium", "code": "unknown_trade",
                  "title": f"{r['date']} {r['trade']}: unknown trade, kept as written",
                  "detail": "Not dropped. Confirm the lexicon alias or send the row back."})
    for r in reg.get("unknown_plants") or []:
        f.append({"severity": "medium", "code": "unknown_plant",
                  "title": f"{r['date']} {r['plant']}: unknown plant, kept as written",
                  "detail": "Not dropped."})
    if hours_sheet:
        f.extend(compare_hours_sheet(reg, hours_sheet))
    for s in reg.get("midnight_shifts") or []:
        src = s["source"]
        parts = s["parts"]
        shown = ", ".join(f"{d} {h} h" for d, h in parts)
        f.append({
            "severity": "info",
            "code": "shift_crosses_midnight",
            "title": f"{src['date']} {src['trade']}: shift crosses midnight",
            "detail": f"{src.get('start') or src.get('shift_start')}–{src.get('end') or src.get('shift_end')} "
                      f"is split as {shown}. Hours are booked on each calendar date; they are not all kept on the start date.",
        })
    return f


def _s(party): return SHORT.get(party, party)


WD = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
TIMES = "\u00d7"


def _day_hdr(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{WD[d.weekday()]}{d.day}"


def _day_label(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{WD[d.weekday()]} {d.day}"


def _party_short(party: str) -> str:
    """First word of the short party name (Bauhof, Al-Nahr) for the day table."""
    return _s(party).split()[0]


def _activity_comma(name: str) -> str:
    import re
    return re.sub(r"\s+(Shaft|Drive|Column)\s+", r", \1 ", name)


def _activity_plant_short(name: str) -> str:
    """rebar Shaft 4 / jacking Drive 4 / concrete Col. A1"""
    import re
    s = _activity_comma(name)
    # first word lower, Column A1 -> Col. A1
    s = re.sub(r"\bColumn\b", "Col.", s)
    # drop the leading activity qualifier to the first word lowercased + rest after comma
    # 'Rebar soffit, Shaft 4' -> 'rebar Shaft 4'
    if ", " in s:
        head, tail = s.split(", ", 1)
        words = head.split()
        if words and words[0].lower() == "pipe" and len(words) > 1:
            word = words[1].lower()
        else:
            word = words[0].lower()
        return f"{word} {tail}"
    return s[0].lower() + s[1:]


def _rate_name(name: str) -> str:
    # 'Rebar soffit Shaft 4' -> 'Rebar soffit'
    import re
    return re.sub(r"\s+(Shaft|Drive|Column)\s+.*", "", name)


def _reason_short(reason: str) -> str:
    return {"waiting on rebar": "waiting on rebar",
            "waiting on segments": "segments",
            "wind": "wind",
            "late mixer": "late mixer"}.get(reason, reason)


def _trade_check(t: dict, days: list[str]) -> str:
    pbd = [t.get("people_by_date", {}).get(d, 0) for d in days]
    hours_set = t.get("hours_each_set") or set()
    h = int(next(iter(hours_set))) if len(hours_set) == 1 else None
    if h is not None and pbd and len(set(pbd)) == 1:
        n = pbd[0]
        return f"     {n} people {TIMES} {h} h {TIMES} {len(days)} days = {int(t['hours'])}"
    if h is not None:
        joined = "+".join(str(x) for x in pbd)
        return f"     ({joined}) people-days {TIMES} {h} h = {t['people_days']}{TIMES}{h} = {int(t['hours'])}"
    return f"     {t['people_days']} people-days = {int(t['hours'])} h"


def _share_of(activity: str, trades: list[dict]) -> str:
    rows = [t for t in trades if t["activity"] == activity]
    # If a trade name appears under more than one party in the register, qualify it.
    names = [t["trade"] for t in trades]
    bits = []
    for t in rows:
        label = t["trade"].lower()
        if names.count(t["trade"]) > 1:
            label = f"{label} ({_party_short(t['party'])})"
        bits.append(f"{label} {int(t['hours'])}")
    return " + ".join(bits)


def render_register(reg: dict, project: str = "Kronenbach Culvert", flags: list[dict] | None = None) -> str:
    """Compose the register in the Exact-output layout (headings, order, wording, tables)."""
    flags = flags if flags is not None else []
    codes = [f["code"] for f in flags]
    days = reg["days"]
    L = [f"{project.upper()} — LABOUR AND PLANT REGISTER",
         f"Period: {reg['period'][0]} to {reg['period'][1]}",
         f"Register id: {reg['register_id']}",
         "Status: DRAFT — awaiting site manager confirmation",
         f"Sources: labour and plant rows on signed dailies DSR-{days[0]} {chr(0x2026)} {days[-1][5:]}" if days else "Sources:",
         "All hours were computed as count × hours_each, or taken as",
         "stated operating / idle hours. No 8-hour default was applied",
         "by the tool (the source rows already stated the hours).",
         "", "1. Labour by trade", "",
         "   Trade (party)                         People-days   Hours"]
    for t in reg["by_trade"]:
        label = f"{t['trade']} ({_s(t['party'])})"
        L.append(f"   {label:<42}{t['people_days']:>6}{int(t['hours']):>8}")
        L.append(_trade_check(t, days))
    L.append(f"   {'WEEK LABOUR':<42}{reg['people_days']:>6}{int(reg['week_hours']):>8,}")

    week_h = int(reg["week_hours"])
    L += ["", "2. Labour by activity", "",
          f"   Activity                    Hours    Share of {week_h:,}"]
    for a, h in reg["by_activity"].items():
        L.append(f"   {_activity_comma(a):<28}{int(h):>5}    {_share_of(a, reg['by_trade'])}")
    act_sum = "+".join(str(int(h)) for h in reg["by_activity"].values())
    L.append(f"   {'WEEK LABOUR':<28}{week_h:>5,}    {act_sum} = {week_h:,}")

    hdr = "            " + "".join(f"{_day_hdr(d):<7}" for d in days) + "  Week"
    L += ["", "3. Labour by party and by day (hours)", "", hdr]
    for party, v in reg["by_party_day"].items():
        L.append(f"   {_party_short(party):<9}" + "".join(f"{int(v.get(d, 0)):>5}  " for d in days) + f"{int(reg['party_hours'][party]):>6}")
    L.append(f"   {'DAY TOTAL':<9}" + "".join(f"{int(reg['day_hours'][d]):>5}  " for d in days) + f"{week_h:>6,}")
    L += ["",
          f"   {'People':<9}{reg['people_by_day'][days[0]]:>4} " + "".join(f"{reg['people_by_day'][d]:>6} " for d in days[1:]) + f"{reg['people_days']:>7} people-days"]
    # people x 8 check — only when every day's hours = people * a common hours_each (demo: 8)
    peop = [reg["people_by_day"][d] for d in days]
    dhrs = [int(reg["day_hours"][d]) for d in days]
    if peop and all(h % p == 0 for p, h in zip(peop, dhrs) if p) and len({h // p for p, h in zip(peop, dhrs) if p}) == 1:
        each = dhrs[0] // peop[0]
        bits = ", ".join(f"{p}{TIMES}{each}={h}" for p, h in zip(peop, dhrs))
        L += [f"   Check: each day's hours = that day's people {TIMES} {each}, because",
              "   every source row for that day stated 8 hours each" if each == 8
              else f"   every source row for that day stated {each} hours each",
              f"   ({bits})."]
    peak = date.fromisoformat(reg["peak_day"]) if reg.get("peak_day") else None
    peak_wd = WD[peak.weekday()] if peak else ""
    # 'peak 31 (Friday).' — long weekday
    peak_long = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")[peak.weekday()] if peak else ""
    L.append(f"   Average headcount {reg['people_days']}/{len(days)} = {reg['avg_headcount']}; peak {reg['peak_headcount']} ({peak_long}).")
    if "agrees_with_weekly" in codes:
        L += [f"   Check against weekly progress report section 2: {week_h:,} h,",
              f"   peak {reg['peak_headcount']}, average {reg['avg_headcount']}. Match."]
    elif "weekly_mismatch" in codes:
        L += [f"   Check against weekly progress report section 2: {week_h:,} h,",
              f"   peak {reg['peak_headcount']}, average {reg['avg_headcount']}. Do not match."]
    else:
        L += [f"   Check against weekly progress report section 2: {week_h:,} h,",
              f"   peak {reg['peak_headcount']}, average {reg['avg_headcount']}."]


    L += ["", "4. Plant by item", "",
          "   Plant (party, activity)     Operating   Idle   Total   Idle reasons"]
    for p in reg["by_plant"]:
        L.append(f"   {p['plant']}")
        loc = f"{_party_short(p['party'])}, {_activity_plant_short(p['activity'])}"
        reasons = p["reasons"]
        reason_txts = [f"{_day_label(r['date'])}: {int(r['hours'])} h {_reason_short(r['reason'])}" for r in reasons]
        first = reason_txts[0] if reason_txts else ""
        line = f"     {loc:<28}{int(p['operating']):>7}{int(p['idle']):>7}{int(p['operating'] + p['idle']):>8}"
        if first:
            line = f"{line}   {first}"
            if len(reason_txts) > 1:
                line += ";"
        L.append(line)
        for extra in reason_txts[1:]:
            L.append(f"{'':>58}{extra}")
    L.append(f"   {'WEEK PLANT':<30}{int(reg['plant_operating']):>7}{int(reg['plant_idle']):>7}{int(reg['plant_operating'] + reg['plant_idle']):>8}")

    L += ["", "   Checks:"]
    # fill checks from operating_by_day
    names = {"Mobile crane": "crane", "MTBM": "MTBM", "Concrete pump": "pump"}
    check_lines = []
    idle_parts = []
    for p in reg["by_plant"]:
        label = names.get(p["plant"], p["plant"])
        ops = "+".join(str(int(p.get("operating_by_day", {}).get(d, 0))) for d in days) if p.get("operating_by_day") else str(int(p["operating"]))
        idle_rs = [int(r["hours"]) for r in p["reasons"]]
        idle_s = "+".join(str(x) for x in idle_rs) + f" = {int(p['idle'])} idle" if len(idle_rs) > 1 else f"{int(p['idle'])} idle"
        idle_txt = idle_s if idle_rs else f"{int(p['idle'])} idle"
        check_lines.append(f"{label:<5} {ops} = {int(p['operating'])} operating, {idle_txt}")
        if p["reasons"]:
            if len(idle_rs) > 1:
                idle_parts.append(f"{'+'.join(str(x) for x in idle_rs)} = {int(p['idle'])} idle")
            else:
                idle_parts.append(str(int(p["idle"])))
    # exact:
    # Checks: crane 7+8+8+8+8 = 39 operating, 1 idle
    #         MTBM  8+8+6+5+8 = 35 operating, 2+3 = 5 idle
    #         pump  8+8+6+8+6 = 36 operating, 2+2 = 4 idle
    #         39+35+36 = 110 operating; 1+5+4 = 10 idle; 110+10 = 120
    if check_lines:
        L[-1] = "   Checks: " + check_lines[0]
        for c in check_lines[1:]:
            L.append("           " + c)
        ops = "+".join(str(int(p["operating"])) for p in reg["by_plant"])
        idles = "+".join(str(int(p["idle"])) for p in reg["by_plant"])
        op_t, id_t = int(reg["plant_operating"]), int(reg["plant_idle"])
        L.append(f"           {ops} = {op_t} operating; {idles} = {id_t} idle; {op_t}+{id_t} = {op_t + id_t}")

    L += ["", "5. Plant by activity", "",
          "   Activity                  Operating   Idle   Total"]
    for a, v in reg["by_plant_activity"].items():
        L.append(f"   {_activity_comma(a):<28}{int(v['operating']):>7}{int(v['idle']):>7}{int(v['operating'] + v['idle']):>8}")
    L.append(f"   {'WEEK PLANT':<28}{int(reg['plant_operating']):>7}{int(reg['plant_idle']):>7}{int(reg['plant_operating'] + reg['plant_idle']):>8}")

    if reg["delay_hours"] is not None:
        dbd = reg.get("delay_by_day") or {}
        if dbd:
            series = "+".join(str(int(dbd.get(d, 0))) for d in days)
            delay_line = f"{series} = {int(reg['delay_hours'])}"
        else:
            delay_line = str(int(reg["delay_hours"]))
        L += ["", "6. Idle hours versus recorded delay hours", "",
              f"   Delay hours on the signed dailies this week: {delay_line}",
              f"   Idle plant hours this week: {int(reg['plant_idle'])}"]
        if "idle_delay_match" in codes or (reg["delay_hours"] == reg["plant_idle"] and "idle_delay_differ" not in codes):
            L += ["   Check: they match this week. Both series stay visible so a",
                  "   later week that disagrees is not hidden."]
        else:
            L += ["   Check: they differ this week. Both series stay visible so a",
                  "   disagreement is not hidden."]

    L += ["", "7. Hours per unit this window (computed, not a contract rate)", ""]
    for r in reg["rates"]:
        u = UNIT.get(r["unit"], r["unit"])  # any other unit (t, nr, ...) prints as given
        # 'Rebar soffit     400 labour h / 60.4 m²  = 6.62 h/m²'
        name = _rate_name(r["activity"])
        unit_pad = u + " " * max(0, 2 - len(u))
        L.append(f"   {name:<16} {int(r['hours'])} labour h / {r['qty']} {unit_pad}  = {r['rate']} h/{u}")
    L += ["   Rounding: two decimal places, half away from zero.",
          "   These rates describe this week only. They are not a BoQ rate",
          "   and not a production norm for a claim.",
          "", "8. Flags for the site manager"]
    if "idle_delay_match" in codes:
        L.append(f"   C1  Idle hours and delay hours match this week ({int(reg['delay_hours'])} = {int(reg['plant_idle'])}).")
    elif "idle_delay_differ" in codes:
        L.append(f"   C1  Idle hours and delay hours differ this week ({int(reg['delay_hours'])} vs {int(reg['plant_idle'])}).")
    if "agrees_with_weekly" in codes:
        L.append(f"   C2  Register labour {week_h:,} h and plant {int(reg['plant_operating'])} + {int(reg['plant_idle'])} h agree with")
        L.append("       the weekly progress totals from the same dailies.")
    elif "weekly_mismatch" in codes:
        L.append("   C2  Register totals do not agree with the weekly progress totals")
        L.append("       from the same dailies.")
    if "missing_hours" not in codes:
        L.append("   (No missing-hours flag in this demo: every labour row stated")
        L.append("   hours_each.)")
    else:
        L.append("   H1  One or more labour rows had no hours_each; those rows were left empty.")
    L += ["", "Confirmation",
          "  Site manager: __________________  Date/time: __________________",
          "  Confirming accepts this register as the hours record for the",
          "  period. It does not authorise payroll, name individual workers,",
          "  or issue a contractual notice."]
    return "\n".join(L)


WEEKLY_DAILIES = Path(__file__).parents[1] / "weekly-progress-report" / "fixtures" / "signed-dailies-2027-W24.csv"


def run_demo() -> dict:
    labour = rows((FIXTURES / "labour-rows-2027-W24.csv").read_text())
    plant = rows((FIXTURES / "plant-rows-2027-W24.csv").read_text())
    qty = rows((FIXTURES / "week-quantities-2027-W24.csv").read_text())
    delay_by_day = None
    delay = None
    weekly_totals = None
    if WEEKLY_DAILIES.exists():
        dailies = rows(WEEKLY_DAILIES.read_text())
        delay_by_day = {r["date"]: int(r["delay_h"]) for r in dailies}
        delay = sum(delay_by_day.values())
        # same signed dailies as the weekly tool; totals for C2
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from _load import load
        weekly = load("weekly-progress-report", "calc.py", "sg_weekly_calc")
        weekly_totals = weekly.compute_week(
            weekly.rows((weekly.FIXTURES / "week-plan-2027-W24.csv").read_text()),
            dailies,
            weekly.rows((weekly.FIXTURES / "photo-refs-2027-W24.csv").read_text()),
        )["totals"]
    reg = compute_register(labour, plant, qty, delay, delay_by_day=delay_by_day)
    flags = check_register(reg, weekly_totals)
    return {"register": reg, "flags": flags, "report": render_register(reg, flags=flags)}
