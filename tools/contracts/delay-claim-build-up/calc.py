"""Delay claim build-up: single-event time-impact (TIA-single-event-lab-v1) and cost sheet. No model calls.

Calendar lab-weekdays-no-holidays-v1: Mon-Fri working, no holidays loaded (lab choice, not a statement
about any German Land). Money is Decimal. The numbers are an aid for the claims lead, not an expert
determination and not a legal finding of entitlement.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

CALCULATOR_VERSION = "delay-case-lab-0.1"
CALENDAR = "lab-weekdays-no-holidays-v1"
METHOD = "TIA-single-event-lab-v1"
NC = "not calculated"
DISCLAIMER = ("Not an expert determination and not a legal finding of entitlement. Coded result for the claims "
              "lead's review, not for issue. Concurrency was not assessed.")
EXAMPLE_LABEL = ("Example dates: all dates in this output are synthetic example dates from the fictional demo "
                 "project (June 2026 demo), not real events.")


def _d(s) -> date:
    return date.fromisoformat(str(s).strip())


def is_wd(d: date) -> bool:
    return d.weekday() < 5


def next_wd(d: date) -> date:
    """First working day on or after d."""
    while not is_wd(d):
        d += timedelta(days=1)
    return d


def day_after_wd(d: date) -> date:
    return next_wd(d + timedelta(days=1))


def finish_after(start: date, n: int) -> date:
    """Finish date of n working days beginning on `start` (start must be a working day)."""
    assert is_wd(start) and n >= 1
    d, k = start, 1
    while k < n:
        d = day_after_wd(d)
        k += 1
    return d


def count_wd(a: date, b: date) -> int:
    """Working days from a through b inclusive."""
    n, d = 0, a
    while d <= b:
        n += is_wd(d)
        d += timedelta(days=1)
    return n


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
         11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen",
         18: "eighteen", 19: "nineteen", 20: "twenty"}


def word(n: int, cap: bool = False) -> str:
    w = WORDS.get(n, str(n))
    return w.capitalize() if cap else w


def wd_ranges(a: date, b: date, year: bool = False) -> str:
    """Working days a..b as the spec prints them: '1–5 and 8–12 June 2026', '15–19 June, 22–26 June, 29–30 June, 1–3 July'.
    Runs break at a weekend and at a month end."""
    days = [a + timedelta(days=i) for i in range((b - a).days + 1) if is_wd(a + timedelta(days=i))]
    groups: list[list[date]] = []
    for d_ in days:
        if groups and (d_ - groups[-1][-1]).days == 1 and d_.month == groups[-1][-1].month:
            groups[-1].append(d_)
        else:
            groups.append([d_])
    lab = lambda g: f"{g[0].day}" if len(g) == 1 else f"{g[0].day}–{g[-1].day}"
    months = {g[0].month for g in groups}
    if len(months) == 1 and len(groups) <= 2:
        out = " and ".join(lab(g) for g in groups) + f" {MONTHS[groups[0][0].month - 1]}"
    else:
        out = ", ".join(f"{lab(g)} {MONTHS[g[0].month - 1]}" for g in groups)
    return out + (f" {groups[-1][-1].year}" if year else "")


def day_month(d_: date) -> str:
    return f"{d_.day} {MONTHS[d_.month - 1]}"


def parse_csv(t: str) -> list[dict]:
    return [dict(r) for r in csv.DictReader(io.StringIO(t.strip()))]


def money(d: Decimal) -> str:
    return f"{d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def load_programme(text: str) -> list[dict]:
    acts = []
    for r in parse_csv(text):
        acts.append({"id": r["activity_id"], "name": r["name"], "dur": int(r["duration_wd"]),
                     "planned_start": _d(r["planned_start"]), "planned_finish": _d(r["planned_finish"]),
                     "preds": [p.strip() for p in (r.get("predecessor") or "").split(",") if p.strip()]})
    return acts


def schedule(acts: list[dict], withheld: str | None = None, release: date | None = None) -> dict:
    """Forward pass, finish-to-start, no lags. Root activities start at their planned start.
    The withheld activity may not start before `release`."""
    byid = {a["id"]: a for a in acts}
    out: dict[str, tuple[date, date]] = {}

    def go(aid):
        if aid in out:
            return out[aid]
        a = byid[aid]
        if a["preds"] and a["dur"] == 0:  # a finish milestone falls on the day its last predecessor ends (as P6 reads it)
            s = max(go(p)[1] for p in a["preds"])
        elif a["preds"]:
            s = max(day_after_wd(go(p)[1]) for p in a["preds"])
        else:
            s = next_wd(a["planned_start"])
        if aid == withheld and release and s < release:
            s = release
        out[aid] = (s, s) if a["dur"] == 0 else (s, finish_after(s, a["dur"]))  # a milestone takes no time
        return out[aid]
    for a in acts:
        go(a["id"])
    return out


def calculate_case(programme_csv: str, event: dict, cost_rates_csv: str, site_records_csv: str,
                   calendar_notes: list | None = None) -> dict:
    acts = load_programme(programme_csv)
    base = schedule(acts)
    base_ok = all(base[a["id"]] == (a["planned_start"], a["planned_finish"]) for a in acts)
    ws, wf = _d(event["window_start"]), _d(event["window_finish"])
    wid = event["withholds_activity"]
    target = next((a for a in acts if a["id"] == wid), None)
    window_wd = count_wd(ws, wf)
    res = {"calculator_version": CALCULATOR_VERSION, "calendar": CALENDAR, "method": METHOD,
           "disclaimer": DISCLAIMER, "baseline_replays_planned_dates": base_ok, "event_window_working_days": window_wd,
           "stated_in": list(event.get("stated_in", []))}
    if not base_ok or target is None or not (ws <= base[wid][0] <= wf):
        res["time_impact"] = {"status": NC, "reason": "baseline programme does not replay, activity unknown, or activity start is outside the event window"}
        res["cost_lines"] = []
        res["total_eur"] = None
        return res
    release = day_after_wd(wf)
    imp = schedule(acts, withheld=wid, release=release)
    planned_completion = max(f for _, f in base.values())
    new_completion = max(f for _, f in imp.values())
    eot = count_wd(planned_completion + timedelta(days=1), new_completion)
    span = (new_completion - planned_completion).days
    rows = []
    for a in acts:
        (ps, pf), (is_, if_) = base[a["id"]], imp[a["id"]]
        rows.append({"activity_id": a["id"], "name": a["name"], "duration_wd": a["dur"],
                     "planned_start": ps.isoformat(), "planned_finish": pf.isoformat(),
                     "impacted_start": is_.isoformat(), "impacted_finish": if_.isoformat(),
                     "changed": (ps, pf) != (is_, if_)})
    # cost
    rates = {r["item"]: r for r in parse_csv(cost_rates_csv)}
    lines = []
    prel = rates.get("Site preliminaries (time-related)")
    if prel and prel["rate_eur"].strip():
        amt = Decimal(prel["rate_eur"]) * eot
        lines.append({"line": "Time-related site preliminaries", "qty": f"{eot} wd", "rate": f"{money(Decimal(prel['rate_eur']))} /wd",
                      "amount_eur": money(amt), "_amt": amt, "basis": f"EOT × {prel['source']}"})
    else:
        lines.append({"line": "Time-related site preliminaries", "amount_eur": NC, "basis": "missing rate", "_amt": None})
    recs = [r for r in parse_csv(site_records_csv) if r["status"].lower().startswith("standing")]
    by_res: dict[str, list[date]] = {}
    for r in recs:
        d = _d(r["date"])
        if is_wd(d) and ws <= d <= wf:
            by_res.setdefault(r["resource"], []).append(d)
    for res_name, days in by_res.items():
        key = next((k for k in rates if k.startswith(res_name) and "standing" in k.lower()), None)
        if key and rates[key]["rate_eur"].strip():
            amt = Decimal(rates[key]["rate_eur"]) * len(days)
            months: dict[str, list[str]] = {}
            for x in sorted(days):  # '26, 27 and 29 May, 1 June': each day under its own month
                months.setdefault(x.strftime("%B"), []).append(str(x.day))
            dd = ", ".join((", ".join(v[:-1]) + " and " + v[-1] if len(v) > 1 else v[0]) + f" {m}" for m, v in months.items())
            lines.append({"line": key, "qty": f"{len(days)} wd", "rate": f"{money(Decimal(rates[key]['rate_eur']))} /wd",
                          "amount_eur": money(amt), "_amt": amt, "record_days": len(days), "window_days": count_wd(ws, wf),
                          "basis": f"{event.get('site_record_id', 'SITE-044')}, {dd} × {rates[key]['source']}"})
        else:
            lines.append({"line": f"{res_name} standing", "amount_eur": NC, "basis": "missing rate", "_amt": None})
    ho = rates.get("Head-office overhead")
    lines.append({"line": "Head-office overhead", "qty": "—", "rate": "not in file", "amount_eur": NC,
                  "basis": "missing rate" if (not ho or not ho["rate_eur"].strip()) else "pack does not support a coded line", "_amt": None})
    lines.append({"line": "Disruption", "qty": "—", "rate": "no records", "amount_eur": NC, "basis": "missing records", "_amt": None})
    total = sum((l["_amt"] for l in lines if l["_amt"] is not None), Decimal("0"))
    res.update({
        "time_impact": {"status": "calculated", "rows": rows, "release_date": release.isoformat(),
                        "planned_completion": planned_completion.isoformat(), "impacted_completion": new_completion.isoformat(),
                        "eot_working_days": eot, "calendar_span_days": span,
                        "span_note": "calendar span, not a second EOT"},
        "cost_lines": [{k: v for k, v in l.items() if k != "_amt"} for l in lines],
        "total_eur": money(total), "total_lines": [l["line"] for l in lines if l["_amt"] is not None],
    })
    notes = [f"{day_month(_d(x))} is a {_d(x).strftime('%A')} and is a working day in this lab calendar." for x in (calendar_notes or []) if is_wd(_d(x))]
    changed = [r for r in rows if r["changed"] and r["activity_id"] != wid]
    succ = []
    for r in changed:
        sa, fa = _d(r["impacted_start"]), _d(r["impacted_finish"])
        succ.append(f"Activity {r['activity_id']} starts on the next working day, {sa}, and {word(r['duration_wd'])} working days end on {fa} "
                    f"({wd_ranges(sa, fa)}).")
    t_start, t_fin = imp[wid]
    res["workings"] = [
        f"Event window {ws} to {wf} on this calendar is {window_wd} working days ({wd_ranges(ws, wf, year=True)}). " + " ".join(notes),
        f"Activity {wid} cannot start until {release}. {word(target['dur'], True)} working days from {day_month(t_start)} end on {t_fin} "
        f"({wd_ranges(t_start, t_fin)}).",
        *succ,
        f"Planned completion {planned_completion}, new completion {new_completion}. Calendar span: {span} calendar days. "
        f"EOT in the authored unit: {eot} working days ({wd_ranges(planned_completion + timedelta(days=1), new_completion)}). "
        f"The {span}-day span is not reported as the EOT.",
        " + ".join(l["amount_eur"] for l in res["cost_lines"] if l["amount_eur"] != NC) + f" = {money(total)} EUR.",
    ]
    res["workings"][0] = res["workings"][0].strip()
    return res



def weak_records(res: dict) -> list[str]:
    """A supporting record is weak when a cost line is not calculated because a quantity or rate
    is missing from the file. The check flags the line; it does not change a coded number.
    ASSUMPTION: 'weak record' in the spec Check step means a missing or incomplete supporting
    record for a cost line (the completeness list already shows the same items as missing)."""
    out = []
    for l in res.get("cost_lines") or []:
        if l.get("amount_eur") == NC:
            out.append(f"{l['line']}: {l.get('basis') or 'not calculated'}")
    return out


def check_case(res: dict, programme_csv: str) -> dict:
    ti = res["time_impact"]
    if ti["status"] != "calculated":
        return {"ok": False, "reason": ti.get("reason")}
    bad = []
    for r in ti["rows"]:
        if _d(r["impacted_finish"]) < _d(r["impacted_start"]) or _d(r["planned_finish"]) < _d(r["planned_start"]):
            bad.append(f"{r['activity_id']} finish precedes start")
        s, f = _d(r["impacted_start"]), _d(r["impacted_finish"])
        if count_wd(s, f) != r["duration_wd"] and not (r["duration_wd"] == 0 and s == f):  # a milestone: one date, no time
            bad.append(f"{r['activity_id']} working-day count does not replay")
    eot_replay = count_wd(_d(ti["planned_completion"]) + timedelta(days=1), _d(ti["impacted_completion"]))
    total_replay = sum((Decimal(l["amount_eur"].replace(",", "")) for l in res["cost_lines"] if l["amount_eur"] != NC), Decimal("0"))
    return {"ok": not bad and eot_replay == ti["eot_working_days"] and money(total_replay) == res["total_eur"],
            "working_day_counts_replay": not bad, "problems": bad, "eot_replay": eot_replay,
            "total_equals_sum_of_calculated_lines": money(total_replay) == res["total_eur"],
            "baseline_replays_planned_dates": res["baseline_replays_planned_dates"],
            "method": res["method"], "calendar": res["calendar"], "calculator_version": res["calculator_version"],
            "weak_records": weak_records(res)}


def completeness(res: dict, inputs: dict) -> list[tuple[str, str]]:
    prog = (inputs.get("programme_ref") or "").split(" ")[0]
    stated = ", ".join(x.split(" ")[0] for x in res.get("stated_in", []))
    plant = next((l for l in res["cost_lines"] if "standing" in l["line"] and l["amount_eur"] != NC), None)
    plant_s = (f"present ({plant['qty'].replace(' wd', '')} working days, {plant['line'].replace(' standing', '')})" if plant else "missing")
    ns = inputs.get("notice_status", "")
    notice = ("not assessed as a legal step; the notice workflow shows a draft only" if "draft" in ns.lower()
              else "not assessed as a legal step" + (f"; {ns}" if ns else ""))
    return [
        (f"Accepted programme {prog}".strip(), "present"),
        ("Event window in a source", f"present ({stated})"),
        ("Lab calendar", f"present (`{CALENDAR}`)"),
        ("Method pack", f"present (`{METHOD}`)"),
        ("Time-related preliminaries rate", "present" if res["cost_lines"] and res["cost_lines"][0]["amount_eur"] != NC else "missing"),
        ("Standing-plant record and rate", plant_s),
        ("Head-office overhead rate", "missing — cost line not calculated"),
        ("Disruption / productivity records", "missing — disruption not calculated"),
        ("Notice actually sent", notice),
        ("Concurrent delay", "not assessed (pack does not apply a concurrency rule)"),
    ]


def render_case(res: dict, inputs: dict, desk_date: str, tz: str, example_dates: bool = True) -> str:
    ti = res["time_impact"]
    L = [f"Delay case at desk date {desk_date} ({tz}). Calculator `{res['calculator_version']}`.", DISCLAIMER]
    if example_dates:
        L.append(EXAMPLE_LABEL)
    if ti["status"] != "calculated":
        return "\n".join(L + ["", f"Time impact: {NC} — {ti['reason']}"])
    L += ["", "Completeness list:", "", "| Item | Status |", "| --- | --- |"]
    L += [f"| {a} | {b} |" for a, b in completeness(res, inputs)]
    L += ["", "Time-impact result (calendar `" + res["calendar"] + "`):", "", "| Item | Planned | Impacted |", "| --- | --- | --- |"]
    for r in ti["rows"]:
        if r["changed"]:
            L.append(f"| {r['activity_id']} {r['name']} | {r['planned_start']} to {r['planned_finish']} ({r['duration_wd']} wd) | "
                     f"{r['impacted_start']} to {r['impacted_finish']} ({r['duration_wd']} wd) |")
    unchanged = ", ".join(r["activity_id"] for r in ti["rows"] if not r["changed"])
    L.append(f"| {unchanged} | unchanged | unchanged |")
    L.append(f"| Completion | {ti['planned_completion']} | {ti['impacted_completion']} |")
    L += ["", f"EOT: {ti['eot_working_days']} working days. Calendar span: {ti['calendar_span_days']} days ({ti['span_note']}).",
          "", "Cost sheet:", "", "| Line | Qty | Rate (EUR) | Amount (EUR) | Basis |", "| --- | --- | ---: | ---: | --- |"]
    for l in res["cost_lines"]:
        L.append(f"| {l['line']} | {l.get('qty', '—')} | {l.get('rate', '—')} | {l['amount_eur']} | {l['basis']} |")
    L.append(f"| **Calculated case total** |  |  | **{res['total_eur']}** | Sum of calculated lines only |")
    L += ["", "Coded workings (locked in the output):"] + [f"- {w}" for w in res["workings"]]
    return "\n".join(L)


# ---- findings rules (5 Dec, brief F): computed in code; no entitlement view, concurrency is flagged, not assessed ----
NOTICE_AGE_DAYS = 28  # ASSUMPTION: lab review threshold in calendar days, not a contractual period
RULES = {  # code -> (severity, title); mirrored in catalog/contracts/delay-claim-build-up.yaml findings_rules (a test keeps them equal)
    "DC-STANDING-OUTSIDE-WINDOW": ("medium", "Standing-plant record is outside the event window"),
    "DC-COST-WITHOUT-EOT": ("medium", "Cost lines are calculated but the event moves no completion date"),
    "DC-CONCURRENT-WORK-IN-WINDOW": ("medium", "Other work was scheduled in the event window"),
    "DC-NOTICE-NOT-SENT-AGED": ("medium", f"Notice is not recorded as sent more than {NOTICE_AGE_DAYS} days after the earliest source"),
}
_SRC_DATE = re.compile(r"\((\d{4}-\d{2}-\d{2})\)")


def _hit(code: str, detail: str) -> dict:
    sev, title = RULES[code]
    return {"code": code, "severity": sev, "title": title, "detail": detail}


def rule_findings(res: dict, event: dict, programme_csv: str, site_records_csv: str, notice_status: str, desk_date: str) -> list[dict]:
    """One hit per rule that fires. Needs a calculated time impact; otherwise nothing is flagged here (the tool already stops)."""
    ti = res.get("time_impact") or {}
    if ti.get("status") != "calculated":
        return []
    ws, wf = _d(event["window_start"]), _d(event["window_finish"])
    hits = []
    outside = []
    for r in parse_csv(site_records_csv):
        if r["status"].lower().startswith("standing"):
            d = _d(r["date"])
            if not (ws <= d <= wf) or not is_wd(d):
                outside.append(f"{r['resource']} {r['date']}" + ("" if is_wd(d) else f" ({d.strftime('%A')})"))
    if outside:
        hits.append(_hit("DC-STANDING-OUTSIDE-WINDOW", "; ".join(outside) + f" (event window {ws} to {wf}). These days are not priced."))
    eot = ti["eot_working_days"]
    priced = [l for l in res["cost_lines"] if l["amount_eur"] != NC and Decimal(l["amount_eur"].replace(",", "")) > 0]
    if eot == 0 and priced:
        hits.append(_hit("DC-COST-WITHOUT-EOT", "EOT is 0 working days, yet these lines are calculated: " + ", ".join(l["line"] for l in priced)
                         + ". Time-related cost without a completion impact needs a reason."))
    wid = event["withholds_activity"]
    busy = [r for r in ti["rows"] if r["activity_id"] != wid and not r["changed"]
            and _d(r["planned_start"]) <= wf and _d(r["planned_finish"]) >= ws]
    if busy:
        hits.append(_hit("DC-CONCURRENT-WORK-IN-WINDOW", "; ".join(f"{r['activity_id']} {r['name']} ({r['planned_start']} to {r['planned_finish']})" for r in busy)
                         + f" overlap the event window {ws} to {wf}. Concurrency is not assessed by this pack."))
    stated = [_d(m.group(1)) for s in event.get("stated_in", []) if (m := _SRC_DATE.search(s))]
    desk = _d(desk_date)
    ns = notice_status or ""
    sent = bool(re.search(r"\bsent\b", ns, re.I)) and not re.search(r"not sent|draft", ns, re.I)
    if stated and not sent and (desk - min(stated)).days > NOTICE_AGE_DAYS:
        hits.append(_hit("DC-NOTICE-NOT-SENT-AGED", f"Notice status '{ns or 'not given'}'; earliest source {min(stated)} is {(desk - min(stated)).days} days "
                         f"before the desk date {desk_date}. Check the notice clock in the notice workflow. Not a finding that anything is time-barred."))
    return hits
