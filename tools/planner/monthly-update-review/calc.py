"""Monthly programme update review: working-day CPM, update comparison and duration-weighted earned schedule.

Pure Python, no model calls. Convention (spec, Synthetic demo): Mon-Fri calendar, no holidays; a duration of D
working days occupies D inclusive slots; a zero-duration milestone after an FS predecessor sits on the
predecessor's finish day; FS lag 0 lets the successor start the next working day; remaining work of an
in-progress activity restarts on the first workday on or after data date + 1 (retained logic).

These dates are Groundwork's working-day recalculation. They are not a P6 F9 reprint, the engine is not verified
against P6, and no date here is a contractual or legal determination or an award of time.
ASSUMPTIONs are listed in catalog/planner/monthly-update-review.yaml.
"""
from __future__ import annotations

import csv
import io
import math
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
import sys
from pathlib import Path

_ROOT = next(q for q in Path(__file__).resolve().parents if (q / "lib" / "cpm.py").exists())
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from lib import cpm  # noqa: E402  (working-day CPM, ported from the earlier JS tools (cpm.js))
from lib import earned_schedule as les  # noqa: E402  (earned schedule, port of 02-tools/core.js)

CALCULATOR_VERSION = "monthly-update-lab-0.1"
DISCLAIMER = ("These dates are Groundwork's working-day recalculation (Monday to Friday, no holidays), not a P6 F9 reprint; "
              "the calculation is not verified against P6. Not an award of time and not a contractual or legal determination.")
EXAMPLE_LABEL = ("Example dates: all dates in this output are synthetic example dates from the fictional Northgate "
                 "Pumping Station demo (March to June 2026), not real events.")
CALENDAR_NOTE = ("Calendar-reading note: the comparison uses the lab Monday–Friday calendar with no public holidays. No project calendar was read from a file; hours-versus-days, exceptions and multiple calendars are not applied.")
SPI_NOTE = "SPI(t) and SV(t) are time-performance measures against the baseline. They are not a CPM finish forecast and not a finish date."

_EPOCH = date(1970, 1, 5)  # a Monday


class ModelError(ValueError):
    pass


# ---- calendar -------------------------------------------------------------------------------
def d(s) -> date:
    return date.fromisoformat(str(s).strip())


def is_wd(x: date) -> bool:
    return x.weekday() < 5


def nxt(x: date) -> date:
    while not is_wd(x):
        x += timedelta(days=1)
    return x


def prv(x: date) -> date:
    while not is_wd(x):
        x -= timedelta(days=1)
    return x


def idx(x: date) -> int:
    """Working-day slot of the first workday on or after x."""
    x = nxt(x)
    n = (x - _EPOCH).days
    return (n // 7) * 5 + n % 7


def at(i: int) -> date:
    w, r = divmod(i, 5)
    return _EPOCH + timedelta(days=w * 7 + r)


def _dec(x) -> Decimal:
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(str(x))


def r1(x) -> Decimal:
    return _dec(x).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def r2(x) -> Decimal:
    return _dec(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---- parsing --------------------------------------------------------------------------------
def _rows(text):
    return list(csv.DictReader(io.StringIO(text.strip())))


_PRED = re.compile(r"^\s*([A-Za-z0-9_.-]+?)(FS|SS|FF|SF)(?:([+-]\d+))?\s*$")


def parse_activities(text: str) -> list[dict]:
    acts = []
    for r in _rows(text):
        preds = []
        for p in [x for x in (r.get("predecessors") or "").split(";") if x.strip()]:
            m = _PRED.match(p)
            if not m:
                raise ModelError(f"cannot read predecessor {p!r} of {r['id']}")
            if m.group(2) != "FS" or m.group(3):
                raise ModelError(f"{r['id']}: only finish-to-start with no lag is implemented (got {p!r}); not calculated")
            preds.append(m.group(1))
        acts.append({"id": r["id"], "name": r["name"], "wbs": r["wbs"], "dur": int(r["dur_wd"]), "preds": preds,
                     "constraint": (r.get("constraint") or "").strip(), "constraint_date": (r.get("constraint_date") or "").strip(),
                     "milestone": int(r["dur_wd"]) == 0})
    return acts


def parse_progress(text: str | None) -> dict:
    out = {}
    for r in _rows(text) if text else []:
        out[r["id"]] = {"status": r["status"], "pct": r["pct"], "as": r["actual_start"] or None,
                        "af": r["actual_finish"] or None, "rem": int(r["remaining_wd"] or 0)}
    return out


def topo(acts) -> list[str]:
    ids = {a["id"] for a in acts}
    deg = {a["id"]: 0 for a in acts}
    succ = {a["id"]: [] for a in acts}
    for a in acts:
        for p in a["preds"]:
            if p not in ids:
                raise ModelError(f"{a['id']} has unknown predecessor {p}")
            deg[a["id"]] += 1
            succ[p].append(a["id"])
    q = [i for i in (a["id"] for a in acts) if deg[i] == 0]
    order = []
    while q:
        i = q.pop(0)
        order.append(i)
        for s in succ[i]:
            deg[s] -= 1
            if deg[s] == 0:
                q.append(s)
    if len(order) < len(acts):
        raise ModelError("logic loop among: " + ", ".join(sorted(ids - set(order))))
    return order


# ---- forecast: lib/cpm.py (forward + backward pass) -------------------------------------------------
def forecast(acts, prog, data_date, plan_start, key_date, key_id, threshold=0, logic_mode: str = "retained") -> dict:
    """Update-aware CPM through lib/cpm.py: completed activities keep their actual dates, in-progress ones resume
    after the data date with their remaining duration, the key milestone is a finish milestone, and the backward
    pass is anchored on the last working day before the key date. Finish-to-start logic, Mon-Fri, no holidays.
    Completed activities carry no float in lib/cpm (NaN); they are reported with float 0 and not critical."""
    topo(acts)  # loop / unknown predecessor -> ModelError before the library is called
    by = {a["id"]: a for a in acts}
    la = []
    for a in acts:
        p = prog.get(a["id"])
        x = {"id": a["id"], "name": a["name"], "dur": 0 if a["milestone"] else a["dur"], "finMs": bool(a["milestone"])}
        if p and p["status"] == "cp":
            x.update(status="cp", **{"as": p["as"], "af": p["af"]})
        elif p and p["status"] == "ip":
            x.update(status="ip", rem=p["rem"], **{"as": p["as"]})
        la.append(x)
    rels = [{"from": q, "to": a["id"], "type": "FS", "lag": 0} for a in acts for q in a["preds"]]
    model = cpm.build_model(la, rels, plan_start, data_date, dd_next=True)
    kd = d(key_date)
    model["mustFinish"] = cpm.pd(prv(kd).isoformat())
    r = cpm.run(model, {"useMustFinish": True, "threshold": threshold, "mode": logic_mode if logic_mode in ("retained", "override") else "retained"})
    if "error" in r:
        raise ModelError(f"CPM could not be calculated: {r['error']}")
    R: dict[str, dict] = {}
    for a in acts:
        i = model["byCode"][a["id"]]["i"]
        st = (prog.get(a["id"]) or {"status": "ns"})["status"]
        done = st == "cp"
        tf = r["tf"][i]
        R[a["id"]] = {"status": st, "es": idx(date.fromisoformat(cpm.to_iso(r["es"][i]))),
                      "ef": idx(date.fromisoformat(cpm.to_iso(r["ef"][i]))),
                      "tf": 0 if done else int(tf), "crit": False if done else bool(r["crit"][i])}
    key = R[key_id]
    return {"R": R, "order": topo(acts), "finish_idx": key["ef"], "finish": at(key["ef"]).isoformat(),
            "margin_cal": (kd - at(key["ef"])).days, "key_id": key_id}


# ---- earned schedule: lib/earned_schedule.py ---------------------------------------------------------
def earned_schedule(base_acts, base_R, prog, plan_start, data_date) -> dict:
    """Duration-weighted earned schedule through lib/earned_schedule.py. Baseline = the rev02 CPM (no progress).
    Percent complete per activity = (duration - remaining) / duration from the progress file (100 when completed)."""
    p0 = idx(d(plan_start))
    elapsed = idx(d(data_date)) - p0 + 1
    la = [{"id": a["id"], "d": 0 if a["milestone"] else a["dur"]} for a in base_acts]
    rels = [{"from": q, "to": a["id"], "type": "FS", "lag": 0} for a in base_acts for q in a["preds"]]
    pct = {}
    for a in base_acts:
        p = prog.get(a["id"])
        if p and not a["milestone"]:
            pct[a["id"]] = 100 if p["status"] == "cp" else (100 * (a["dur"] - p["rem"]) / a["dur"] if p["status"] == "ip" else 0)
    r = les.earned_schedule(la, les.schedule(la, rels), pct, elapsed)
    total = r["total"]
    return {"data_date": data_date, "elapsed_wd": elapsed, "planned_pct": str(r1(r["plannedPct"])),
            "earned_pct": str(r1(r["actualPct"])), "pv_units": round(r["plannedPct"] * total / 100),
            "ev_units": round(r["ev"]), "total_units": total,
            "es_wd": float(r2(r["es"])), "spi_t": float(r2(r["spit"])), "sv_t_wd": float(r2(r["svt"])),
            "weight": "duration (the demo file has no cost loading)", "note": SPI_NOTE}


# ---- inputs / checks -------------------------------------------------------------------------------------
def out_of_sequence(acts, prog) -> list[str]:
    bad = []
    for a in acts:
        p = prog.get(a["id"])
        if p and p["status"] in ("ip", "cp"):
            for pr in a["preds"]:
                q = prog.get(pr)
                if q is None or q["status"] != "cp" or (q["af"] and p["as"] and q["af"] > p["as"]):
                    bad.append(a["id"])
                    break
    return bad


def check_inputs(acts, progs: dict, data_dates: dict) -> dict:
    ids = {a["id"] for a in acts}
    missing, after_dd = [], []
    for name, pg in progs.items():
        for i, p in pg.items():
            if i not in ids:
                missing.append(f"{name}: progress row {i} is not in the logic file")
            for k in ("as", "af"):
                if p[k] and d(p[k]) > d(data_dates[name]):
                    after_dd.append(f"{name}: {i} has an actual {k} after the data date")
    try:
        topo(acts)
        loop = None
    except ModelError as e:
        loop = str(e)
    return {"missing_ids": missing, "logic_loop": loop, "actuals_after_data_date": after_dd,
            "out_of_sequence": {n: out_of_sequence(acts, pg) for n, pg in progs.items()},
            "calendar_note": CALENDAR_NOTE,
            "hours_vs_days_note": "Durations are read as working days; no hours-per-day conversion was needed."}


# ---- findings rules F: extra review rules, computed here, thresholds are inputs with these defaults -------------
DEFAULT_RULE_THRESHOLDS = {
    "thr_finish_move_wd": 5,    # forecast finish moved later by this many working days or more since last month
    "thr_dur_growth_wd": 1,     # duration grew by MORE than this many working days
    "thr_late_start_wd": 0,     # baseline start is this many working days before the data date or earlier
    "thr_missed_pct": 5,        # share of activities due to finish by the data date that are not complete (limit, %)
}
RULES_NOTE = ("Findings rules F: review conventions computed in code from the three files; thresholds are inputs with defaults. "
              "Missed tasks follow the usual schedule-review idea (baseline finish before the data date, not complete), "
              "a researched summary of public secondary sources (Deltek Acumen help, SOMA and Humphreys guides); the paid "
              "DCMA manual was not bought. None of these limits is a contract rule.")


def _wd(n) -> str:
    return f"{n} working {'day' if n == 1 else 'days'}"


def _rule(rid, title, value, unit, limit, fail, text, ids, severity):
    return {"id": rid, "rule": "monthly." + rid, "title": title, "value": value, "unit": unit, "limit": limit,
            "status": "fail" if fail else "pass", "text": text, "ids": ids, "severity": severity}


def rule_checks(acts, p3, p4, f2, f3, f4, dates, TH) -> list[dict]:
    dd4 = idx(d(dates["rev04_data_date"]))
    out = []
    # 1. forecast finish moved later since last month, by at least the threshold
    moved = f4["finish_idx"] - f3["finish_idx"]
    out.append(_rule("finish_movement", "Forecast finish movement", moved, "wd", TH["thr_finish_move_wd"],
                     moved >= TH["thr_finish_move_wd"],
                     f"The forecast finish of {f4['key_id']} moved {moved} working days "
                     f"({(at(f4['finish_idx']) - at(f3['finish_idx'])).days} calendar days) since last month, from {f3['finish']} to "
                     f"{f4['finish']}; flagged at {_wd(TH['thr_finish_move_wd'])} or more.", [f4["key_id"]], "high"))
    # 2. duration grew: in progress now (worked days to the data date + remaining) or completed since last month (actual days)
    grew = []
    for a in acts:
        if a["milestone"]:
            continue
        q, q3 = p4.get(a["id"]), p3.get(a["id"])
        if not q or not q["as"]:
            continue
        if q["status"] == "ip":
            implied = dd4 - idx(d(q["as"])) + 1 + q["rem"]
        elif q["status"] == "cp" and q["af"] and not (q3 and q3["status"] == "cp"):
            implied = idx(d(q["af"])) - idx(d(q["as"])) + 1
        else:
            continue
        if implied - a["dur"] > TH["thr_dur_growth_wd"]:
            grew.append((a["id"], a["dur"], implied))
    out.append(_rule("duration_grew", "Duration grew", len(grew), "", TH["thr_dur_growth_wd"], bool(grew),
                     f"{len(grew)} {'activity' if len(grew) == 1 else 'activities'} grew by more than {_wd(TH['thr_dur_growth_wd'])} "
                     "against the planned duration (worked days to the data date plus remaining for in-progress work, actual days for "
                     "work completed since last month): " + ("; ".join(f"{i} {o} to {n} wd (+{n - o})" for i, o, n in grew) if grew else "none") + ".",
                     [i for i, _, _ in grew], "medium"))
    # 3. should have started by the data date (baseline start), no actual start in this month's progress file
    late = []
    for a in acts:
        if a["milestone"]:
            continue
        q = p4.get(a["id"])
        if (not q or q["status"] == "ns" or not q["as"]) and f2["R"][a["id"]]["es"] <= dd4 - TH["thr_late_start_wd"]:
            late.append((a["id"], at(f2["R"][a["id"]]["es"]).isoformat()))
    out.append(_rule("not_started_late", "Missing actual start", len(late), "", 0, bool(late),
                     f"{len(late)} {'activity' if len(late) == 1 else 'activities'} should have started by the data date "
                     f"{dates['rev04_data_date']} on the baseline but {'has' if len(late) == 1 else 'have'} no actual start: "
                     + ("; ".join(f"{i} (baseline start {s})" for i, s in late) if late else "none") + ".", [i for i, _ in late], "medium"))
    # 4. missed tasks: baseline finish on or before the data date, not complete
    due = [a for a in acts if not a["milestone"] and f2["R"][a["id"]]["ef"] <= dd4]
    missed = [a for a in due if (p4.get(a["id"]) or {"status": "ns"})["status"] != "cp"]
    share = math.floor(1000 * len(missed) / len(due) + 0.5) / 10 if due else 0
    out.append(_rule("missed_tasks", "Missed tasks", share, "%", TH["thr_missed_pct"], share > TH["thr_missed_pct"],
                     f"{len(missed)} of {len(due)} activities due to finish by the data date on the baseline are not complete "
                     f"({share:g}%); limit {TH['thr_missed_pct']}%. " + ("; ".join(f"{a['id']} (baseline finish {at(f2['R'][a['id']]['ef']).isoformat()})" for a in missed) if missed else "none") + ".",
                     [a["id"] for a in missed], "medium"))
    return out


# ---- comparison ----------------------------------------------------------------------------------------------
def compare(activities_csv: str, rev03_csv: str, rev04_csv: str, dates: dict, threshold: int = 0,
            logic_mode: str = "retained", thresholds: dict | None = None) -> dict:
    acts = parse_activities(activities_csv)
    key = next(a for a in acts if a["constraint"] == "FNLT")
    key_date = dates.get("key_date") or key["constraint_date"]
    p3, p4 = parse_progress(rev03_csv), parse_progress(rev04_csv)
    mode = logic_mode if logic_mode in ("retained", "override") else "retained"
    f2 = forecast(acts, {}, None, dates["plan_start"], key_date, key["id"], threshold, "retained")
    f3 = forecast(acts, p3, dates["rev03_data_date"], dates["plan_start"], key_date, key["id"], threshold, mode)
    f4 = forecast(acts, p4, dates["rev04_data_date"], dates["plan_start"], key_date, key["id"], threshold, mode)
    base = f2["finish_idx"]
    files = {}
    for name, f, dd in (("rev02", f2, dates["plan_start"]), ("rev03", f3, dates["rev03_data_date"]), ("rev04", f4, dates["rev04_data_date"])):
        files[name] = {"data_date": dd, "forecast_finish": f["finish"],
                       "slip_vs_baseline_cal": (at(f["finish_idx"]) - at(base)).days, "slip_vs_baseline_wd": f["finish_idx"] - base,
                       "margin_to_key_date_cal": f["margin_cal"]}
    rows, wbs = [], {}
    for a in acts:
        r3, r4 = f3["R"][a["id"]], f4["R"][a["id"]]
        slip_c, slip_w = (at(r4["ef"]) - at(r3["ef"])).days, r4["ef"] - r3["ef"]
        rows.append({"id": a["id"], "name": a["name"], "wbs": a["wbs"], "status_now": r4["status"],
                     "earlier_ef": at(r3["ef"]).isoformat(), "this_ef": at(r4["ef"]).isoformat(),
                     "slip_cal": slip_c, "slip_wd": slip_w, "earlier_tf": r3["tf"], "this_tf": r4["tf"],
                     "crit_then": r3["crit"], "crit_now": r4["crit"]})
        if not a["milestone"]:
            w = wbs.setdefault(a["wbs"], {"wbs": a["wbs"], "slipped": 0, "activities": 0, "largest_slip_cal": 0, "largest_on": None})
            w["activities"] += 1
            w["slipped"] += slip_c > 0
            if slip_c > w["largest_slip_cal"]:
                w["largest_slip_cal"], w["largest_on"] = slip_c, a["id"]
    wbs_rows = [w for w in wbs.values() if w["slipped"] > 0]
    newly = [r["id"] for r in rows if r["crit_now"] and not r["crit_then"]]
    dropped = [r["id"] for r in rows if r["crit_then"] and not r["crit_now"] and r["status_now"] != "cp"]
    # driving path: walk back from the key milestone through the latest-finishing incomplete predecessor
    by = {a["id"]: a for a in acts}
    path, cur = [key["id"]], key["id"]
    while True:
        cands = [p for p in by[cur]["preds"] if f4["R"][p]["status"] != "cp"]
        if not cands:
            break
        cur = max(cands, key=lambda p: (f4["R"][p]["ef"], -by[cur]["preds"].index(p)))
        path.append(cur)
    path.reverse()
    rowby = {r["id"]: r for r in rows}
    path_rows = [{"id": i, "name": by[i]["name"], "earlier_ef": rowby[i]["earlier_ef"], "this_ef": rowby[i]["this_ef"],
                  "slip_cal": rowby[i]["slip_cal"]} for i in path]
    biggest = max((p for p in path_rows if p["id"] != key["id"]), key=lambda p: p["slip_cal"], default=None)
    es3 = earned_schedule(acts, f2["R"], p3, dates["plan_start"], dates["rev03_data_date"])
    es4 = earned_schedule(acts, f2["R"], p4, dates["plan_start"], dates["rev04_data_date"])
    r43 = {"cal": (at(f4["finish_idx"]) - at(f3["finish_idx"])).days, "wd": f4["finish_idx"] - f3["finish_idx"]}
    res = {"calculator_version": CALCULATOR_VERSION, "key_date": key_date, "key_milestone": key["id"], "key_name": key["name"],
           "logic_mode": logic_mode, "float_threshold": threshold, "files": files, "rev04_vs_rev03": r43,
           "only_in_one_file": [], "newly_critical": newly, "dropped_critical": dropped, "activities": rows,
           "slip_by_wbs": wbs_rows, "driving_path": path_rows, "largest_on_path": biggest,
           "earned_schedule": {"rev03": es3, "rev04": es4}, "disclaimer": DISCLAIMER}
    TH = dict(DEFAULT_RULE_THRESHOLDS, **(thresholds or {}))
    res["rule_checks"] = rule_checks(acts, p3, p4, f2, f3, f4, dates, TH)
    res["rule_thresholds"] = TH
    res["rules_note"] = RULES_NOTE
    big_wbs = max(wbs_rows, key=lambda w: w["slipped"], default=None)  # first in file order on a tie
    if biggest is not None:
        res["largest_on_path"]["remaining_wd_now"] = p4.get(biggest["id"], {}).get("rem", by[biggest["id"]]["dur"])
    res["main_wbs_for_new_slip"] = big_wbs["wbs"] if big_wbs else None
    return res


# ---- text -------------------------------------------------------------------------------------------------
def _n(x):
    return f"{x:g}" if isinstance(x, float) else str(x)


def narrative_text(res: dict) -> str:
    """Code-written narrative: the fixed fallback and the reference the agent draft is checked against."""
    f = res["files"]
    p = res["largest_on_path"]
    es = res["earned_schedule"]["rev04"]
    lm = f["rev03"]["forecast_finish"]
    path = " → ".join(x["id"] for x in res["driving_path"])
    if p is not None and p.get("slip_cal", 0) > 0:
        slip = (f"The largest slip on that path versus last month is {p['id']} {p['name']}, "
                f"{p['slip_cal']} calendar days (early finish moves from {p['earlier_ef']} to {p['this_ef']}; remaining duration {p['remaining_wd_now']} working days). "
                f"Most of the new slip sits in WBS {res['main_wbs_for_new_slip']}. ")
    else:
        slip = "There is no slip on the driving path versus last month. No WBS has new slip. "
    return (f"At the data date {f['rev04']['data_date']} the recalculated forecast for {res['key_name']} ({res['key_milestone']}) is "
            f"{f['rev04']['forecast_finish']}. That is {res['rev04_vs_rev03']['cal']} calendar days / {res['rev04_vs_rev03']['wd']} working days "
            f"later than last month's forecast of {lm}, and {f['rev04']['slip_vs_baseline_cal']} calendar days / "
            f"{f['rev04']['slip_vs_baseline_wd']} working days later than the baseline finish of {f['rev02']['forecast_finish']}. "
            f"The margin to the key date {res['key_date']} is {f['rev04']['margin_to_key_date_cal']} calendar days (late). "
            f"The driving path is {path}. {slip}Duration-weighted SPI(t) at this data date is "
            f"{_n(es['spi_t'])} and SV(t) is {_n(es['sv_t_wd'])} working days; those figures measure earned time against the baseline, "
            f"not the CPM finish. This comparison is not a determination of entitlement.")


def render_pack(res: dict, narrative: str, example_dates: bool = True) -> str:
    f = res["files"]
    L = [f"Monthly update review. Calculator `{res['calculator_version']}`.", res["disclaimer"]]
    if example_dates:
        L.append(EXAMPLE_LABEL)
    L += ["", f"Finish movement (key milestone {res['key_milestone']}, key date {res['key_date']}):", "",
          "| File | Data date | Forecast finish | Slip v baseline (cal d) | Slip v baseline (wd) | Margin to key date (cal d) |",
          "| --- | --- | --- | ---: | ---: | ---: |"]
    labels = {"rev02": "Rev 02 (baseline logic)", "rev03": "Rev 03 (last month)", "rev04": "Rev 04 (this month)"}
    for k in ("rev02", "rev03", "rev04"):
        x = f[k]
        L.append(f"| {labels[k]} | {x['data_date']} | {x['forecast_finish']} | {x['slip_vs_baseline_cal']} | {x['slip_vs_baseline_wd']} | {x['margin_to_key_date_cal']} |")
    L += ["", f"Rev 04 versus rev 03: +{res['rev04_vs_rev03']['cal']} calendar days, +{res['rev04_vs_rev03']['wd']} working days. "
          f"Newly critical: {', '.join(res['newly_critical']) or 'none'}. Dropped off the critical set while incomplete: {', '.join(res['dropped_critical']) or 'none'}.",
          "", "| ID | Name | Status now | Earlier EF | This EF | Slip (cal d) | Slip (wd) | Earlier TF | This TF | Crit then | Crit now |",
          "| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |"]
    for r in res["activities"]:
        L.append(f"| {r['id']} | {r['name']} | {r['status_now']} | {r['earlier_ef']} | {r['this_ef']} | {r['slip_cal']} | {r['slip_wd']} | "
                 f"{r['earlier_tf']} | {r['this_tf']} | {'Y' if r['crit_then'] else ''} | {'Y' if r['crit_now'] else ''} |")
    L += ["", "| WBS | Slipped | Activities | Largest slip (cal d) | Largest on |", "| --- | ---: | ---: | ---: | --- |"]
    L += [f"| {w['wbs']} | {w['slipped']} | {w['activities']} | {w['largest_slip_cal']} | {w['largest_on']} |" for w in res["slip_by_wbs"]]
    L += ["", "Driving path in rev 04 (slip against rev 03): " + " → ".join(f"{p['id']} (+{p['slip_cal']})" for p in res["driving_path"]),
          "", "Earned schedule (duration-weighted). " + SPI_NOTE, "",
          "| Data date | Elapsed (wd) | Planned % (PV) | Earned % (EV) | ES (wd) | SPI(t) | SV(t) (wd) |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for k in ("rev03", "rev04"):
        e = res["earned_schedule"][k]
        L.append(f"| {e['data_date']} | {e['elapsed_wd']} | {e['planned_pct']} | {e['earned_pct']} | {_n(e['es_wd'])} | {e['spi_t']:.2f} | {_n(e['sv_t_wd'])} |")
    L += ["", "Draft narrative (every figure is from the calculation above):", "", narrative]
    return "\n".join(L)
