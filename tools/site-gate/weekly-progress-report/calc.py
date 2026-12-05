"""Weekly progress report: all totals, variances and percentages are computed here, never by a model."""
from __future__ import annotations

import csv
import io
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import date
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"

# plan activity -> signed-daily column (the demo's mapping; ASSUMPTION recorded in the catalog YAML)
ACTIVITY_COLUMN = {"Rebar soffit": "rebar_m2", "Pipe jacking": "jacking_m", "Concrete": "concrete_m3"}
UNIT = {"m2": "m²", "m": "m", "m3": "m³"}

def canon_unit(u: str) -> str:
    """m² and m2 are the same unit; m and m² are not."""
    if not u:
        return ""
    s = u.strip().replace("²", "2").replace("³", "3").replace(" ", "").replace("^", "")
    s = s.lower()
    aliases = {"m2": "m2", "sqm": "m2", "sq.m": "m2", "m3": "m3", "cum": "m3",
               "m": "m", "lm": "m", "lin.m": "m", "linm": "m"}
    return aliases.get(s, s)


def display_unit(u: str) -> str:
    return UNIT.get(u, UNIT.get(canon_unit(u), u))


COLUMN_UNIT_FIELD = {"rebar_m2": "rebar_unit", "jacking_m": "jacking_unit", "concrete_m3": "concrete_unit"}



def rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text.strip())))


def _signed_at(row: dict) -> str:
    return (row.get("signed_at") or row.get("signed_date") or "").strip()


def latest_signed_dailies(daily_rows) -> tuple[list[dict], list[dict]]:
    """One signed row per date: the latest signed_at, or the last row in file if none.

    Earlier signed versions are not added into the week totals. Returned as
    (chosen_rows, amended) where amended lists dates that had more than one signed row.
    """
    signed = [r for r in daily_rows if r["signed"].lower() == "yes"]
    by_date: dict[str, list] = {}
    order: list[str] = []
    for r in signed:
        if r["date"] not in by_date:
            order.append(r["date"])
            by_date[r["date"]] = []
        by_date[r["date"]].append(r)
    chosen, amended = [], []
    for d in order:
        grp = by_date[d]
        if any(_signed_at(r) for r in grp):
            pick = max(grp, key=lambda r: _signed_at(r))
        else:
            pick = grp[-1]
        chosen.append(pick)
        if len(grp) > 1:
            amended.append({"date": d, "versions": grp, "used": pick})
    return chosen, amended


def _signed_date(row: dict):
    raw = _signed_at(row)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def pct(actual: D, plan: D) -> D:
    return (actual / plan * 100).quantize(D("0.1"), rounding=ROUND_HALF_UP)


def compute_week(plan_rows, daily_rows, photo_rows, extra_quantities=None, stated_totals=None) -> dict:
    signed, amended_days = latest_signed_dailies(daily_rows)
    unsigned = [r["date"] for r in daily_rows if r["signed"].lower() != "yes"]
    # missing working days Mon-Fri inside the plan window
    start, end = plan_rows[0]["period_start"], plan_rows[0]["period_end"]
    have = {r["date"] for r in signed}
    missing = []
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    for i in range((d1 - d0).days + 1):
        d = date.fromordinal(d0.toordinal() + i)
        if d.weekday() < 5 and d.isoformat() not in have and d.isoformat() not in unsigned:
            missing.append(d.isoformat())

    # Quantity lines: the wide demo CSV, plus any extra (activity, date, qty, unit) rows.
    # A day's unit defaults to the plan unit when the optional *_unit column is absent.
    plan_by_act = {p["activity"]: p for p in plan_rows}
    lines = []
    for r in signed:
        for act, col in ACTIVITY_COLUMN.items():
            if col not in r or r[col] in ("", None):
                continue
            unit_col = COLUMN_UNIT_FIELD[col]
            default_unit = plan_by_act[act]["unit"] if act in plan_by_act else ""
            unit = (r.get(unit_col) or "").strip() or default_unit
            lines.append({"date": r["date"], "activity": act, "qty": D(r[col]), "unit": unit})
    for e in extra_quantities or []:
        lines.append({"date": e["date"], "activity": e["activity"], "qty": D(e["qty"]), "unit": e["unit"]})

    mismatches, unplanned = [], []
    progress = []
    for p in plan_rows:
        by_day = []
        contributing = []
        for r in signed:
            day_lines = [L for L in lines if L["date"] == r["date"] and L["activity"] == p["activity"]]
            day_ok = []
            for L in day_lines:
                if canon_unit(L["unit"]) != canon_unit(p["unit"]):
                    mismatches.append({**L, "plan_unit": p["unit"]})
                else:
                    day_ok.append(L)
            if day_ok:
                qty = sum((L["qty"] for L in day_ok), D(0))
                by_day.append(qty)
                contributing.extend(day_ok)
            else:
                by_day.append(None)  # excluded (mismatch or no line); not added to the comparison
        if not contributing:
            progress.append({"activity": p["activity"], "zone": p["zone"], "plan": D(p["planned_qty"]), "actual": None,
                             "unit": p["unit"], "variance": None, "pct": None, "by_day": by_day})
            continue
        actual = sum((L["qty"] for L in contributing), D(0))
        plan = D(p["planned_qty"])
        progress.append({"activity": p["activity"], "zone": p["zone"], "plan": plan, "actual": actual, "unit": p["unit"],
                         "variance": actual - plan, "pct": pct(actual, plan), "by_day": by_day})
    for L in lines:
        if L["activity"] not in plan_by_act:
            unplanned.append(L)
    people = [int(r["people"]) for r in signed]
    labour = [int(r["labour_h"]) for r in signed]
    idle = sum(int(r["plant_idle_h"]) for r in signed)
    delay = sum(int(r["delay_h"]) for r in signed)
    peak = max(people)
    peak_days = [r["date"] for r in signed if int(r["people"]) == peak]
    t = {
        "labour_h": sum(labour), "people_by_day": people, "people_days": sum(people),
        "avg_headcount": (D(sum(people)) / len(people)).quantize(D("0.1"), rounding=ROUND_HALF_UP),
        "peak_headcount": peak, "peak_dates": peak_days,
        "avg_labour_h": (D(sum(labour)) / len(labour)).quantize(D("0.1"), rounding=ROUND_HALF_UP),
        "plant_operating_h": sum(int(r["plant_op_h"]) for r in signed), "plant_idle_h": idle, "delay_h": delay,
        "days": [r["date"] for r in signed],
    }
    delays = [{"date": r["date"], "hours": int(r["delay_h"]), "notes": r["delay_notes"]} for r in signed if int(r["delay_h"]) > 0]
    photos = [{"date": p["date"], "photo_id": p["photo_id"], "caption": p["caption_as_filed"], "named_in": p["named_in"]} for p in photo_rows]
    # every photo must be named on a signed daily of the window
    signed_ids = {"DSR-" + d for d in have}
    photo_issues = [p["photo_id"] for p in photos if p["named_in"] not in signed_ids]
    out = {"period": (start, end), "report_id": "WPR-" + _isoweek(start), "progress": progress, "totals": t,
            "delays": delays, "photos": photos, "photo_issues": photo_issues,
            "unsigned_days": unsigned, "missing_days": missing,
            "unit_mismatches": mismatches, "unplanned": unplanned,
            "daily_rows": signed, "stated_totals": stated_totals}
    if amended_days:
        out["amended_days"] = amended_days  # omitted when empty so the demo transcript stays unchanged
    return out


def _isoweek(iso: str) -> str:
    y, w, _ = date.fromisoformat(iso).isocalendar()
    return f"{y}-W{w:02d}"


def check_week(w: dict) -> list[dict]:
    f = []
    t = w["totals"]
    for d in w["unsigned_days"] + w["missing_days"]:
        f.append({"severity": "high", "code": "day_missing_or_unsigned", "title": f"{d}: no signed daily",
                  "detail": "Not filled from memory or from another day; not in the totals."})
    for p in w["progress"]:
        if p["actual"] is None:
            f.append({"severity": "medium", "code": "plan_line_no_actual", "title": f"{p['activity']}: no actual",
                      "detail": "Plan item with no daily quantity."})
        elif p["variance"] < 0:
            f.append({"severity": "medium", "code": "behind_plan", "title": f"{p['activity']} behind plan",
                      "detail": f"{p['actual']} against {p['plan']} {display_unit(p['unit'])} ({p['pct']} % of plan)."})
    for m in w.get("unit_mismatches") or []:
        f.append({"severity": "high", "code": "unit_mismatch",
                  "title": f"{m['date']} {m['activity']}: unit mismatch ({m['unit']} vs plan {m['plan_unit']})",
                  "detail": "Flagged and not added into the plan comparison."})
    for u in w.get("unplanned") or []:
        f.append({"severity": "medium", "code": "actual_no_plan_line",
                  "title": f"{u['date']} {u['activity']}: actual with no plan line",
                  "detail": f"{u['qty']} {u['unit']} is not on the week plan and is not added to a plan comparison."})
    if t["plant_idle_h"] == t["delay_h"]:
        f.append({"severity": "info", "code": "idle_delay_match", "title": "Idle and delay hours match this week",
                  "detail": f"{t['plant_idle_h']} = {t['delay_h']}. Both are shown so a future week that disagrees stays visible."})
    else:
        f.append({"severity": "medium", "code": "idle_delay_differ", "title": "Idle and delay hours differ",
                  "detail": f"Idle {t['plant_idle_h']} h, delay {t['delay_h']} h. For the project manager to read, not to correct."})
    if w["delays"]:
        f.append({"severity": "info", "code": "not_a_notice", "title": "Delays present; this report is not a formal notice",
                  "detail": "Progress summary from signed daily records. Not a written hindrance notice (as public VOB/B commentaries describe it) "
                            "and not a Notice of Claim (as public FIDIC commentaries describe it). Researched summary, not law. "
                            "Official VOB/B and FIDIC books were not bought or opened."})
    for pid in w["photo_issues"]:
        f.append({"severity": "medium", "code": "photo_not_on_daily", "title": f"{pid} not named on a signed daily", "detail": ""})
    period_end = date.fromisoformat(w["period"][1])
    for a in w.get("amended_days") or []:
        used = a["used"]
        f.append({
            "severity": "high",
            "code": "daily_amended",
            "title": f"{a['date']}: {len(a['versions'])} signed versions of the same daily",
            "detail": "The later signed version is used in the totals; earlier versions are not added. "
                      "A person should confirm the amendment.",
        })
        used_day = _signed_date(used)
        if used_day is not None and used_day > period_end:
            f.append({
                "severity": "medium",
                "code": "signed_after_week_closed",
                "title": f"{a['date']}: later version signed after the week closed",
                "detail": f"Signed at {_signed_at(used)}; week ended {w['period'][1]}. The later version is still the one in the totals.",
            })
    diffs = _stated_total_mismatches(w)
    if diffs:
        f.append({"severity": "high", "code": "arithmetic_mismatch",
                  "title": "Arithmetic mismatch after a stale cache",
                  "detail": "Carried or cached totals in the pack do not match a re-total of the source rows "
                            "(a daily may have been edited after a stale cache). "
                            "The recomputed figures are used; the cached figures are not. " + "; ".join(diffs)})
    return f


def _as_d(x):
    return D(str(x))


def _stated_total_mismatches(w: dict) -> list[str]:
    """Compare optional previously-stated weekly totals against the recomputed ones."""
    stated = w.get("stated_totals") or w.get("cached_totals")
    if not stated:
        return []
    t = w["totals"]
    diffs = []
    for key in ("labour_h", "plant_operating_h", "plant_idle_h", "delay_h", "people_days"):
        if key in stated and _as_d(stated[key]) != _as_d(t[key]):
            diffs.append(f"{key}: cached {stated[key]} vs recomputed {t[key]}")
    actuals = stated.get("actuals") or {}
    for p in w["progress"]:
        if p["activity"] in actuals and p["actual"] is not None and _as_d(actuals[p["activity"]]) != _as_d(p["actual"]):
            diffs.append(f"{p['activity']}: cached {actuals[p['activity']]} vs recomputed {p['actual']}")
    return diffs


def _s(d: D) -> str:
    return f"{d:+}" if d != 0 else "0.0"


def _wd(iso: str, long: bool = False) -> str:
    d = date.fromisoformat(iso)
    short = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    full = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    return (full if long else short)[d.weekday()]


def _month(iso: str) -> str:
    return (None, "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December")[date.fromisoformat(iso).month]


def _day_label(iso: str) -> str:
    return f"{_wd(iso)} {date.fromisoformat(iso).day}"


def _word(n: int) -> str:
    words = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five",
             6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
    return words.get(n, str(n))


def _zone_short(z: str) -> str:
    return {"Shaft 4": "S4", "Drive 4": "D4", "Column A1": "Col. A1"}.get(z, z)


MINUS = "\u2212"
ELLIPSIS = "\u2026"
ZONE_SHORT = {"Shaft 4": "S4", "Drive 4": "D4", "Column A1": "Col. A1"}


def _var(d: D) -> str:
    if d > 0:
        return f"+{d}"
    if d < 0:
        return f"{MINUS}{abs(d)}"
    return f" {d}"


def _pad_unit(u: str, width: int = 2) -> str:
    return u + " " * max(0, width - len(u))


def _expand_party(name: str) -> str:
    name = name.strip()
    if name == "Al-Nahr":
        return "Al-Nahr Civil"
    return name


def _format_delay_notes(notes: str, *, party: bool = True, first_only: bool = False) -> str:
    import re
    parts = [p.strip() for p in notes.split(";") if p.strip()]
    if first_only:
        parts = parts[:1]
    out, trailing = [], None
    for part in parts:
        m = re.match(r"(.+?) idle (\d+) h (.+)$", part)
        if not m:
            out.append(part)
            continue
        plant, hours, rest = m.group(1), m.group(2), m.group(3)
        pm = re.match(r"(.+?) \(([^)]+)\)$", rest)
        if pm:
            reason, trailing = pm.group(1), _expand_party(pm.group(2))
        else:
            reason = rest
        if reason == "late mixer":
            out.append(f"{hours} h {plant}, late mixer")
        elif reason.startswith("waiting"):
            out.append(f"{hours} h {plant} {reason}")
        else:
            out.append(f"{hours} h {plant} idle {reason}")
    text = "; ".join(out)
    if party and trailing:
        text = f"{text} ({trailing})."
    elif text and not text.endswith("."):
        text += "."
    return text


def _fill(text: str, width: int = 64, indent: str = "   ", subsequent: str | None = None) -> list[str]:
    import textwrap
    return textwrap.wrap(text, width=width, initial_indent=indent,
                         subsequent_indent=indent if subsequent is None else subsequent,
                         break_long_words=False, break_on_hyphens=False)


def _narr_qty(qty, unit: str) -> str:
    """Whole linear metres print without a trailing .0 in the issues narrative (spec: '50 m plan')."""
    u = display_unit(unit)
    if canon_unit(unit) == "m" and qty == qty.to_integral_value():
        return f"{int(qty)} {u}"
    return f"{qty} {u}"


def _plus(vals) -> str:
    return "+".join(str(v) for v in vals)


def render_report(w: dict, project: str = "Kronenbach Culvert") -> str:
    """Compose the weekly report in the Exact-output layout (headings, order, wording, tables)."""
    t = w["totals"]
    days = t["days"]
    n = len(days)
    first, last = days[0], days[-1]
    plan_file = f"week-plan-{_isoweek(w['period'][0])}.csv"
    rows = w.get("daily_rows") or []
    labour_by_day = [int(r["labour_h"]) for r in rows] or [t["labour_h"]]
    op_by_day = [int(r["plant_op_h"]) for r in rows]
    idle_by_day = [int(r["plant_idle_h"]) for r in rows]
    delay_by_day = [int(r["delay_h"]) for r in rows]

    L = [f"{project.upper()} — WEEKLY PROGRESS REPORT",
         f"Period: {w['period'][0]} to {w['period'][1]} (Monday–Friday)",
         f"Report id: {w['report_id']}",
         "Status: DRAFT — awaiting project manager edit and issue",
         f"Sources: {_word(n)} signed daily reports (DSR-{first} {ELLIPSIS} {last[5:]})",
         f"         and {plan_file}",
         "All totals and variances were computed from those files.",
         "", "1. Progress against the week plan", "",
         "   Activity            Plan     Actual    Variance   Of plan"]
    for p in w["progress"]:
        u = display_unit(p["unit"])
        label = f"{p['activity']}, {_zone_short(p['zone'])}"
        if p["actual"] is None:
            L.append(f"   {label:<20}{p['plan']} {_pad_unit(u)}  (no actual)")
            continue
        plan = f"{p['plan']} {_pad_unit(u)}"
        actual = f"{p['actual']} {_pad_unit(u)}"
        var = f"{_var(p['variance'])} {_pad_unit(u)}"
        L.append(f"   {label:<20}{plan:<9}{actual:<10}{var:<11}{p['pct']:>5} %")
    units = " / ".join(display_unit(p["unit"]) for p in w["progress"])
    L += ["", f"   Actuals by day ({units})"]
    def _act_cells(vals):
        # Exact output: col1 width 4, col2 width 6, then 3 spaces, col3 width 4
        c = [f"{(v if v is not None else 'excl.')}" for v in vals]
        if len(c) >= 3:
            return f"{c[0]:>4}{c[1]:>6}   {c[2]:>4}"
        return "  ".join(f"{x:>5}" for x in c)
    for i, d in enumerate(days):
        L.append(f"   {_day_label(d):<9}" + _act_cells([p['by_day'][i] for p in w['progress']]))
    L.append("   " + f"{'Week':<9}" + _act_cells([p['actual'] for p in w['progress']]))
    # Checks
    L += ["", "   Checks: " + _plus(p["by_day"][i] for i, _ in enumerate(days) if w["progress"][0]["by_day"][i] is not None
                                    for p in [w["progress"][0]]) + f" = {w['progress'][0]['actual']}"]
    # The first Checks line is wrong if I built it that way — fix below after loop
    # Rebuild checks properly: replace the last two lines
    L = L[:-1]
    checks = []
    for p in w["progress"]:
        parts = [str(q) for q in p["by_day"] if q is not None]
        if p["actual"] is None:
            continue
        checks.append(f"{'+'.join(parts)} = {p['actual']}")
    pcts = "; ".join(f"{p['actual']}/{p['plan']} = {p['pct']} %" for p in w["progress"] if p["actual"] is not None)
    L.append("   Checks: " + checks[0])
    for c in checks[1:]:
        L.append("           " + c)
    L.append("           " + pcts)
    L.append("           (percentages rounded to one decimal, half away from zero)")

    peak_iso = t["peak_dates"][0]
    peak_when = f"{_wd(peak_iso, long=True)} {date.fromisoformat(peak_iso).day} {_month(peak_iso)}"
    idle, delay = t["plant_idle_h"], t["delay_h"]
    L += ["", "2. Labour and plant this week (from the signed dailies)", "",
          f"   Labour hours     {_plus(labour_by_day)} = {t['labour_h']:,} h",
          f"   People by day    {', '.join(map(str, t['people_by_day']))}",
          f"   Average headcount {t['people_days']}/{n} = {t['avg_headcount']}",
          f"   Peak headcount    {t['peak_headcount']} ({peak_when})",
          f"   Average labour    {t['labour_h']:,}/{n} = {t['avg_labour_h']} h/day",
          f"   Plant operating   {_plus(op_by_day)} = {t['plant_operating_h']} h",
          f"   Plant idle        {_plus(idle_by_day)} = {idle} h",
          f"   Delay hours       {_plus(delay_by_day)} = {delay} h"]
    if idle == delay:
        L += ["   Check: this week, idle plant hours equal recorded delay hours",
              f"   ({idle} = {delay}). The two series are totalled separately."]
    else:
        L += [f"   Check: this week, idle plant hours and recorded delay hours differ",
              f"   ({idle} vs {delay}). The two series are totalled separately."]

    L += ["", "3. Issues (draft wording for the project manager to edit)", ""]
    L.extend(_compose_issues(w))

    L += ["", f"4. Photo references this week ({len(w['photos'])} items; listed only, not analysed)", ""]
    for p in w["photos"]:
        L.append(f"   {p['date']}  {p['photo_id']}  {p['caption']}")
    L += ["", "5. Flags for the project manager"]
    codes = [fl["code"] for fl in check_week(w)]
    if "not_a_notice" in codes:
        L.append("   I1  Delays present; this report is not a formal notice (section 3).")
    if "idle_delay_match" in codes:
        L.append("   C1  Idle hours and delay hours happen to match this week; both")
        L.append("       are shown so a future week that disagrees stays visible.")
    if "idle_delay_differ" in codes:
        L.append("   C1  Idle hours and delay hours differ this week; both are shown.")
    if "unit_mismatch" in codes:
        L.append("   U1  One or more daily quantities used a different unit from the plan and were left out of the comparison.")
    if "actual_no_plan_line" in codes:
        L.append("   P1  An actual quantity has no matching plan line.")
    L += ["", "Issue",
          "  Project manager: __________________  Date/time: __________________",
          "  Issuing accepts the computed tables and the edited narrative",
          "  as the week's progress report. It does not issue a contractual",
          "  notice and it does not alter the signed daily reports."]
    return "\n".join(L)


def _compose_issues(w: dict) -> list[str]:
    import re
    t = w["totals"]
    n = len(t["days"])
    miss = w["unsigned_days"] + w["missing_days"]
    head = f"{_word(n).capitalize()} working days were signed; "
    head += "none are missing." if not miss else f"missing or unsigned: {', '.join(miss)}."
    sentences = [head]
    behind = [p for p in w["progress"] if p.get("variance") is not None and p["variance"] < 0]
    ahead = [p for p in w["progress"] if p.get("variance") is not None and p["variance"] > 0]
    exact = [p for p in w["progress"] if p.get("variance") == 0]
    extra = []
    for p in behind:
        u = display_unit(p["unit"])
        pairs = [(t["days"][i], q) for i, q in enumerate(p["by_day"]) if q is not None]
        short_date, short_qty = min(pairs, key=lambda x: x[1])
        dlong = f"{_wd(short_date, long=True)} {date.fromisoformat(short_date).day} {_month(short_date)}"
        delay = next((x for x in w["delays"] if x["date"] == short_date), None)
        with_txt = ""
        if delay:
            clause = _format_delay_notes(delay["notes"], party=False, first_only=True).rstrip(".")
            with_txt = f", with {clause}"
        extra.append(
            f"{p['activity']} finished the week {_narr_qty(abs(p['variance']), p['unit'])} short of the {_narr_qty(p['plan'], p['unit'])} plan "
            f"({_narr_qty(p['actual'], p['unit'])}, {p['pct']} %). {dlong} was the short day ({_narr_qty(short_qty, p['unit'])}){with_txt}."
        )
    for p in ahead:
        u = display_unit(p["unit"])
        extra.append(f"{p['activity']} was {_narr_qty(p['variance'], p['unit'])} over the {_narr_qty(p['plan'], p['unit'])} plan ({_narr_qty(p['actual'], p['unit'])}).")
    for p in exact:
        u = display_unit(p["unit"])
        extra.append(f"{p['activity']} met the {_narr_qty(p['plan'], p['unit'])} plan exactly.")
    if extra:
        sentences.append(" ".join(extra))
    lines = []
    for s in sentences:
        lines.extend(_fill(s, width=65))
    lines += ["", f"   Recorded delays, {t['delay_h']} h in all:"]
    for d in w["delays"]:
        item = f"- {_day_label(d['date'])}: {_format_delay_notes(d['notes'])}"
        wrapped = _fill(item, width=64, indent="   ", subsequent="     ")
        lines.extend(wrapped)
    late_h = late_d = wind_h = wind_d = 0
    for d in w["delays"]:
        hs = [int(h) for h in re.findall(r"idle (\d+) h late mixer", d["notes"])]
        if hs:
            late_d += 1
            late_h += sum(hs)
        hs = [int(h) for h in re.findall(r"idle (\d+) h in wind", d["notes"])]
        if hs:
            wind_d += 1
            wind_h += sum(hs)
    if late_d or wind_d:
        bits = []
        if late_d:
            bits.append(f"Late mixers appear on {_word(late_d)} day{'s' if late_d != 1 else ''} ({late_h} h combined).")
        if wind_d:
            bits.append(f"Wind idle is {_word(wind_d)} day{'s' if wind_d != 1 else ''} ({wind_h} h).")
        lines.extend(_fill(" ".join(bits), width=64))
    if w["delays"]:
        lines.append("")
        # Fixed legal wording; line breaks follow the Exact output (textwrap
        # would otherwise keep 'This' on the previous sentence).
        lines += [
            "   Info flag: this weekly report is a progress summary from signed",
            "   daily records. It is not a written hindrance notice (as public",
            "   VOB/B commentaries describe that notice) and not a Notice of",
            "   Claim (as public FIDIC commentaries describe that notice).",
            "   This tool did not search the project files for such a document.",
            "   Researched summary, not law. Official VOB/B and FIDIC books",
            "   were not bought or opened.",
        ]
    return lines


def run_demo() -> dict:
    plan = rows((FIXTURES / "week-plan-2027-W24.csv").read_text())
    daily = rows((FIXTURES / "signed-dailies-2027-W24.csv").read_text())
    photos = rows((FIXTURES / "photo-refs-2027-W24.csv").read_text())
    w = compute_week(plan, daily, photos)
    return {"week": w, "flags": check_week(w), "report": render_report(w)}
