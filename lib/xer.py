"""XER reader, calendar reader and normalised schedule model, ported to Python.

Source: ported from the earlier JS tools (xer.js) in the old private Groundwork repository (GitHub), branch main.
  Git blob sha: 3da3f1a4c05555df7bc7dbd2a038c12dda4ce919  (20,900 bytes; verified byte-for-byte)
JS tests: the earlier JS tools (run.js) (blob 66074cce8e2573820ef476a636580c35f066067c), the xer.js cases are restated in
lib/test_xer.py. Read-only copies of the sources used for this port: /workspace/cpm-port/.
The model it builds is what lib/cpm.py (ported from the earlier JS tools (cpm.js)) runs on.

Our own scheduling code, not verified against P6. The constraint mapping from P6 constraint codes has not been
checked against P6 itself (the JS says so too, note nrm.constraint_mapped).

Exports (as in the JS): parse_xer, serialise, to_model, parse_clndr, make_calendar, pd, ptime, to_iso, dow,
describe_week, HARD, CK, DAY, EXCEL0.

Port notes: JS objects are dicts, JS Maps/Sets are dicts/sets, JS `parseFloat` is emulated by `_num`, JS object key
order (integer-like keys first, ascending) is emulated where the JS iterates Object.values(cals). Errors that the JS
throws with code 'not_xer' are raised as XerError (.code == 'not_xer'). Calendar lives in lib/cpm.py (xer.js
makeCalendar). The data-date/ddNext logic and all notes (codes, params, texts, counts, examples) are ported.
"""
from __future__ import annotations

import math
import re
from datetime import date, timedelta

from lib import cpm
from lib.cpm import Calendar, make_calendar as _make_cal, pd as _pd_iso, to_iso, dow  # noqa: F401

DISCLAIMER = cpm.DISCLAIMER
DAY = 86400000
EXCEL0 = 25569
_MON = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_EPOCH = date(1970, 1, 1)


class XerError(Exception):
    def __init__(self, message, code="not_xer"):
        super().__init__(message)
        self.code = code


def _days(y: int, m: int, d: int) -> int:
    """Date.UTC(y, m-1, d)/DAY with JS month/day rollover."""
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return (date(y, m, 1) - _EPOCH).days + (d - 1)


def pd(s) -> int | None:
    if s is None:
        return None
    s = str(s).strip()
    m = re.match(r"^(\d{4})-(\d\d)-(\d\d)", s)
    if m:
        return _days(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"^(\d{1,2})-([A-Za-z]{3})-(\d{2,4})", s)
    if m and m[2].lower() in _MON:
        y = int(m[3])
        if y < 100:
            y += 2000
        return _days(y, _MON[m[2].lower()], int(m[1]))
    m = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})", s)
    if m:
        return _days(int(m[3]), int(m[2]), int(m[1]))
    return None


def ptime(s) -> int | None:
    m = re.search(r"(\d{1,2}):(\d\d)", str(s or ""))
    return int(m[1]) * 60 + int(m[2]) if m else None


_FLOAT = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)")


def _num(v):
    """JS num(): parseFloat, finite or None."""
    m = _FLOAT.match(str(v)) if v is not None else None
    if not m:
        return None
    n = float(m[1])
    return n if math.isfinite(n) else None


def _js_round(x: float) -> int:
    return math.floor(x + 0.5)


def _jsnum(x) -> str:
    """Number -> string the way JS prints it."""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x)


def _int_like(k) -> bool:
    return isinstance(k, str) and re.fullmatch(r"0|[1-9]\d{0,8}", k) is not None


def _js_order(keys):
    """Object.keys order: integer-like keys ascending, then the rest in insertion order."""
    keys = list(keys)
    ints = sorted((k for k in keys if _int_like(k)), key=int)
    return ints + [k for k in keys if not _int_like(k)]


# ---------- XER text ----------
def parse_xer(text) -> dict:
    if not isinstance(text, str):
        raise XerError("not text")
    if text[:1] == "\ufeff":
        text = text[1:]
    lines = re.split(r"\r\n|\n|\r", text)
    header: list[str] = []
    tables: dict[str, dict] = {}
    order: list[str] = []
    cur = None
    saw_t = False
    for ln in lines:
        if not ln:
            continue
        if ln.startswith("ERMHDR"):
            header.extend(ln.split("\t")[1:])
            continue
        if ln[0] == "%":
            t = ln[:2]
            if t == "%T":
                name = re.sub(r"\t.*$", "", ln[3:]).strip()
                if name not in tables:
                    tables[name] = {"fields": [], "rows": []}
                cur = tables[name]
                if name not in order:
                    order.append(name)
                saw_t = True
            elif t == "%F" and cur is not None:
                cur["fields"] = ln.split("\t")[1:]
            elif t == "%R" and cur is not None:
                v = ln.split("\t")
                f = cur["fields"]
                cur["rows"].append({f[i]: (v[i + 1] if i + 1 < len(v) else "") for i in range(len(f))})
            elif t == "%E":
                cur = None
    if not saw_t or "TASK" not in tables:
        raise XerError("No %T TASK table found. Is this a Primavera P6 .xer export?")
    return {"header": header, "tables": tables, "order": order}


def serialise(p: dict) -> str:
    out = ["ERMHDR\t" + "\t".join(p.get("header") or [])]
    for n in p["order"]:
        t = p["tables"][n]
        out.append("%T\t" + n)
        out.append("%F\t" + "\t".join(t["fields"]))
        for r in t["rows"]:
            out.append("%R\t" + "\t".join("" if r.get(f) is None else str(r.get(f)) for f in t["fields"]))
    out.append("%E")
    return "\r\n".join(out) + "\r\n"


# ---------- calendars ----------
def parse_clndr(s) -> dict | None:
    s = str(s or "")
    if "DaysOfWeek" not in s:
        return None
    ex = s.find("Exceptions")
    a = s.find("DaysOfWeek")
    wk = s[a:ex if ex > a else len(s)]

    def hrs(t):
        h = 0.0
        for m in re.finditer(r"s\|(\d\d):(\d\d)\|f\|(\d\d):(\d\d)", t):
            x = (int(m[3]) * 60 + int(m[4])) - (int(m[1]) * 60 + int(m[2]))
            if x <= 0:
                x += 1440
            h += x / 60
        return h

    week = [0, 0, 0, 0, 0, 0, 0]
    parts = re.split(r"\(0\|\|([1-7])\(\)", wk)
    any_ = False
    for i in range(1, len(parts), 2):
        week[int(parts[i]) - 1] = hrs(parts[i + 1])
        any_ = True
    if not any_:
        return None
    exc: dict[int, float] = {}
    if ex >= 0:
        ps = re.split(r"\(d\|(\d+)\)", s[ex:])
        for i in range(1, len(ps), 2):
            exc[int(ps[i]) - EXCEL0] = hrs(ps[i + 1])
    return {"week": week, "exc": exc}


def make_calendar(d: dict, base: int, span: int) -> Calendar:
    """d: {id, name, week, exc (dict day->hours), source, hpd}. As xer.js makeCalendar."""
    cal = _make_cal(d["week"], base, span, d.get("exc") or {}, id=d.get("id"), name=d.get("name"),
                    hpd=d.get("hpd") or None, source=d.get("source", "assumed"))
    cal.excCount = len(d.get("exc") or {})
    cal.def_ = d
    return cal


_WDN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def describe_week(w) -> str:
    return " ".join(_WDN[i] for i, h in enumerate(w) if h > 0)


# ---------- model ----------
CK = {"CS_MSO": "SO", "CS_MEO": "FO", "CS_MSOA": "SA", "CS_MEOA": "FA", "CS_MSOB": "SB", "CS_MEOB": "FB",
      "CS_MANDSTART": "MS", "CS_MANDFIN": "MF", "CS_ALAP": "AL"}
HARD = {"SO": 1, "FO": 1, "SB": 1, "FB": 1, "MS": 1, "MF": 1}


def _note(code, params=None, text="", count=0, examples=None) -> dict:
    return {"code": code, "params": params or {}, "text": text, "count": count or 0, "examples": list(examples or [])[:12]}


def _oos_violation(a, p, r, tol) -> bool:
    t = r["type"]
    if t == "FS":
        if p["status"] != "cp":
            return True
        if a["as"] is None or p["af"] is None:
            return False
        return cpm.req_of("FS", r["lag"], p["as"] if p["as"] is not None else p["af"], p["af"], p["cal"]) - 1 - a["as"] > tol
    if t == "SS":
        if p["status"] == "ns":
            return True
        if a["as"] is None or p["as"] is None:
            return False
        return cpm.req_of("SS", r["lag"], p["as"], p["af"] if p["af"] is not None else p["as"], p["cal"]) - a["as"] > tol
    if t == "FF":
        if a["status"] != "cp":
            return False
        if p["status"] != "cp":
            return True
        if a["af"] is None or p["af"] is None:
            return False
        return cpm.req_of("FF", r["lag"], p["as"] if p["as"] is not None else p["af"], p["af"], p["cal"]) - a["af"] > tol
    return False


def to_model(parsed: dict, opts: dict | None = None) -> dict:
    opts = opts or {}
    T = parsed["tables"]
    notes: list[dict] = []
    tasks = T["TASK"]["rows"]
    projs = (T.get("PROJECT") or {}).get("rows") or []
    pid = opts.get("projId")
    if pid is None and projs:
        pid = next((r for r in projs if r.get("project_flag") == "Y"), projs[0])["proj_id"]
    proj = next((r for r in projs if r.get("proj_id") == pid), None) or (projs[0] if projs else {})
    rows_t = [r for r in tasks if not r.get("proj_id") or pid is None or r.get("proj_id") == pid]
    data_date = pd(proj.get("last_recalc_date")) if pd(proj.get("last_recalc_date")) is not None else (
        pd(proj.get("data_date")) if pd(proj.get("data_date")) is not None else None)
    dd_min = ptime(proj.get("last_recalc_date"))
    lo, hi = 10 ** 9, -10 ** 9

    def scan(v):
        nonlocal lo, hi
        d = pd(v)
        if d is not None:
            lo = min(lo, d)
            hi = max(hi, d)

    for r in rows_t:
        for k in ("act_start_date", "act_end_date", "target_start_date", "target_end_date", "early_start_date",
                  "early_end_date", "cstr_date"):
            scan(r.get(k))
    scan(proj.get("plan_start_date"))
    scan(proj.get("plan_end_date"))
    scan(proj.get("last_recalc_date"))
    if lo > hi:
        lo = pd("2026-01-01")
        hi = lo + 730
    base = lo - 400
    span = min(hi - lo + 400 + 365 * 9, 20000)
    # calendars
    cals: dict[str, Calendar] = {}
    n_read = n_fall = 0
    cal_rows = (T.get("CALENDAR") or {}).get("rows") or []
    for r in cal_rows:
        pc = None if opts.get("forceHours") else parse_clndr(r.get("clndr_data"))
        dh = _num(r.get("day_hr_cnt")) or 8
        wh = _num(r.get("week_hr_cnt")) or dh * 5
        if pc:
            d = {"id": r["clndr_id"], "name": r.get("clndr_name") or r["clndr_id"], "week": pc["week"], "exc": pc["exc"],
                 "source": "clndr_data", "hpd": _num(r.get("day_hr_cnt")) or None}
            n_read += 1
        else:
            nd = max(1, min(7, _js_round(wh / dh)))
            w = [0, 0, 0, 0, 0, 0, 0]
            if nd == 7:
                days = [0, 1, 2, 3, 4, 5, 6]
            elif nd == 6:
                days = [0, 1, 2, 3, 4, 6] if opts.get("region") == "uae" else [1, 2, 3, 4, 5, 6]
            elif nd == 5:
                days = [1, 2, 3, 4, 5]
            else:
                days = [1, 2, 3, 4, 5, 6, 0][:nd]
            for x in days:
                w[x] = dh
            d = {"id": r["clndr_id"], "name": r.get("clndr_name") or r["clndr_id"], "week": w, "exc": {},
                 "source": "day_hr_cnt", "hpd": dh}
            n_fall += 1
        cals[r["clndr_id"]] = make_calendar(d, base, span)
    if not cal_rows:
        cals["_default"] = make_calendar({"id": "_default", "name": "Default 5-day week", "week": [0, 8, 8, 8, 8, 8, 0],
                                          "exc": {}, "source": "assumed", "hpd": 8}, base, span)
        n_fall += 1
    default_row = next((r for r in cal_rows if r.get("default_flag") == "Y"), None) or (cal_rows[0] if cal_rows else {"clndr_id": "_default"})
    def_cal_id = proj.get("clndr_id") if (proj.get("clndr_id") and proj.get("clndr_id") in cals) else default_row["clndr_id"]
    def_cal = cals[def_cal_id]
    vals = [cals[k] for k in _js_order(cals.keys())]
    if n_read:
        rd = [c for c in vals if c.source == "clndr_data"]
        notes.append(_note("nrm.calendar_read", {"n": n_read, "names": [f"{c.name} ({describe_week(c.week)}, {_jsnum(c.hpd)} h, {c.excCount} exceptions)" for c in rd]},
                           f"{n_read} calendar(s) read from the working-time definitions: " + "; ".join(
                               f"{c.name} ({describe_week(c.week)}, {_jsnum(c.hpd)} h per day, {c.excCount} exceptions)" for c in rd) + ".", n_read))
    if n_fall:
        fb = [c for c in vals if c.source != "clndr_data"]
        notes.append(_note("nrm.calendar_fallback", {"n": n_fall, "names": [c.name for c in fb]},
                           f"{n_fall} calendar(s) have no detailed working-time definition; the week was derived from hours per day and per week ("
                           + "; ".join(f"{c.name}: {describe_week(c.week)}" for c in fb) + "). Holidays are not known for these.", n_fall))
    used = {r.get("clndr_id") for r in rows_t}
    if len(used) > 1 and len(cals) > 1:
        notes.append(_note("nrm.calendar_mixed", {"n": len(used)},
                           f"Activities use {len(used)} different calendars; each activity is scheduled on its own calendar and a lag uses the predecessor's calendar.", len(used)))

    wbs_rows = (T.get("PROJWBS") or {}).get("rows") or []
    wbs_map = {r["wbs_id"]: (r.get("wbs_short_name") or r.get("wbs_name") or r["wbs_id"]) for r in wbs_rows}
    wbs_full = {r["wbs_id"]: r for r in wbs_rows}

    def wbs_tags(i):
        t = []
        r, g = wbs_full.get(i), 0
        while r and g < 12:
            if r.get("wbs_short_name"):
                t.append(r["wbs_short_name"])
            if r.get("wbs_name"):
                t.append(r["wbs_name"])
            r = wbs_full.get(r.get("parent_wbs_id"))
            g += 1
        return t

    av_name = {r["actv_code_id"]: [x for x in (r.get("short_name"), r.get("actv_code_name")) if x]
               for r in ((T.get("ACTVCODE") or {}).get("rows") or [])}
    av_by_task: dict = {}
    for r in ((T.get("TASKACTV") or {}).get("rows") or []):
        av_by_task.setdefault(r["task_id"], []).extend(av_name.get(r.get("actv_code_id"), []))
    acts: list[dict] = []
    by_task: dict = {}
    by_code: dict = {}
    skip_wbs, loe, dupes, miss_cal, conflict, derived, unknown_cstr, cstr_mapped = [], [], [], [], [], [], [], []
    for r in rows_t:
        tt = r.get("task_type") or "TT_Task"
        code = r.get("task_code") or r.get("task_id")
        if tt == "TT_WBS":
            skip_wbs.append(code)
            continue
        kind = "loe" if tt == "TT_LOE" else "ms" if tt in ("TT_Mile", "TT_FinMile") else "task"
        cal = cals.get(r.get("clndr_id"))
        if not cal:
            cal = def_cal
            miss_cal.append(code)
        dur_h = _num(r.get("target_drtn_hr_cnt")) or 0
        hpd = cal.hpd or 8
        as_, af = pd(r.get("act_start_date")), pd(r.get("act_end_date"))
        derived_st = "cp" if af is not None else "ip" if as_ is not None else "ns"
        sc = r.get("status_code")
        code_st = {"TK_Complete": "cp", "TK_Active": "ip", "TK_NotStart": "ns"}.get(sc)
        if not code_st:
            derived.append(code)
        elif code_st != derived_st:
            conflict.append(code)
        rem_raw = r.get("remain_drtn_hr_cnt")
        rem_h = (0 if derived_st == "cp" else dur_h) if (rem_raw == "" or rem_raw is None) else (_num(rem_raw) or 0)
        ct = r.get("cstr_type")
        ck = CK.get(ct)
        cd = pd(r.get("cstr_date"))
        if ct and not ck:
            unknown_cstr.append(code)
        if ck and cd is None:
            ck = None
        if ck:
            cstr_mapped.append(code)
        a = {
            "i": len(acts), "code": code, "name": r.get("task_name") or "", "taskId": r.get("task_id"), "wbsId": r.get("wbs_id"),
            "wbs": wbs_map.get(r.get("wbs_id")) or r.get("wbs_id") or "", "cal": cal, "calId": cal.id, "kind": kind,
            "finMs": tt == "TT_FinMile", "type": tt, "durH": dur_h, "remH": rem_h,
            "dur": max(1, math.ceil(dur_h / hpd - 1e-9)) if dur_h > 0 else 0,
            "rem": max(1, math.ceil(rem_h / hpd - 1e-9)) if rem_h > 0 else 0,
            "status": derived_st, "statusCode": sc, "as": as_, "af": af, "pct": _num(r.get("phys_complete_pct")) or 0,
            "cstr": {"k": ck, "d": cd, "hard": bool(HARD.get(ck)), "type": ct} if ck else None,
            "preds": [], "succs": [], "nrsrc": 0, "tags": wbs_tags(r.get("wbs_id")) + av_by_task.get(r.get("task_id"), []),
            "stored": {"es": pd(r.get("early_start_date")), "ef": pd(r.get("early_end_date")), "ls": pd(r.get("late_start_date")),
                       "lf": pd(r.get("late_end_date")), "ts": pd(r.get("target_start_date")), "tf": pd(r.get("target_end_date")),
                       "tfh": _num(r.get("total_float_hr_cnt"))},
            "raw": r,
        }
        if a["status"] == "cp":
            a["rem"] = 0
        if code in by_code:
            dupes.append(code)
        else:
            by_code[code] = a
        by_task[r.get("task_id")] = a
        acts.append(a)
        if kind == "loe":
            loe.append(code)
    rs = (T.get("TASKRSRC") or {}).get("rows") or []
    rs_name = {r["rsrc_id"]: [x for x in (r.get("rsrc_short_name"), r.get("rsrc_name")) if x] for r in ((T.get("RSRC") or {}).get("rows") or [])}
    for r in rs:
        a = by_task.get(r.get("task_id"))
        if a:
            a["nrsrc"] += 1
            a["tags"].extend(rs_name.get(r.get("rsrc_id"), []))
    # relationships
    rels: list[dict] = []
    PT = {"PR_FS": "FS", "PR_SS": "SS", "PR_FF": "FF", "PR_SF": "SF"}
    dropped = non_int = bad_type = 0
    neg: list[str] = []
    for r in ((T.get("TASKPRED") or {}).get("rows") or []):
        s, p = by_task.get(r.get("task_id")), by_task.get(r.get("pred_task_id"))
        if not s or not p:
            dropped += 1
            continue
        if s is p:
            dropped += 1
            continue
        typ = PT.get(r.get("pred_type"))
        if not typ:
            bad_type += 1
            typ = "FS"
        lag_h = _num(r.get("lag_hr_cnt")) or 0
        hp = p["cal"].hpd or 8
        lag_f = lag_h / hp
        lag = _js_round(lag_f)
        if abs(lag_f - lag) > 1e-6:
            non_int += 1
        rel = {"from": p["i"], "to": s["i"], "type": typ, "lagH": lag_h, "lag": lag}
        if lag < 0:
            neg.append(p["code"] + " -> " + s["code"])
        p["succs"].append(rel)
        s["preds"].append(rel)
        rels.append(rel)
    if dropped:
        notes.append(_note("nrm.rel_dropped", {"n": dropped}, f"{dropped} relationship(s) point to a summary task, to a missing activity, or to the activity itself and are ignored.", dropped))
    if acts:
        hp_list = list(dict.fromkeys(a["cal"].hpd for a in acts))
        notes.append(_note("nrm.hours_to_days", {"n": len(acts), "hpd": hp_list},
                           "Durations and lags are stored in hours and were converted to working days with each activity's own calendar (hours per day: "
                           + ", ".join(_jsnum(h) for h in hp_list) + "); partial days are rounded up"
                           + (f"; {non_int} lag(s) were not whole days and were rounded" if non_int else "") + ".", len(acts)))
    if miss_cal:
        notes.append(_note("nrm.calendar_fallback", {"n": len(miss_cal), "missing": True}, f"{len(miss_cal)} activity(ies) have no valid calendar and use the project default.", len(miss_cal), miss_cal))
    if skip_wbs:
        notes.append(_note("nrm.wbs_skipped", {"n": len(skip_wbs)}, f"{len(skip_wbs)} WBS summary task(s) are not part of the network and are skipped.", len(skip_wbs), skip_wbs))
    if loe:
        notes.append(_note("nrm.loe_skipped", {"n": len(loe)}, f"{len(loe)} level-of-effort task(s) are scheduled as hammocks and carry no float; they are not part of the critical path.", len(loe), loe))
    if derived:
        notes.append(_note("nrm.status_derived", {"n": len(derived)}, f"Status was derived from the actual dates for {len(derived)} activity(ies) without a valid status code.", len(derived), derived))
    if conflict:
        notes.append(_note("nrm.status_conflict", {"n": len(conflict)}, f"{len(conflict)} activity(ies) have a status code that disagrees with their actual dates; the actual dates are used.", len(conflict), conflict))
    if dupes:
        notes.append(_note("nrm.ids_duplicate", {"n": len(dupes)}, f"{len(dupes)} activity ID(s) occur more than once; the first one is used when IDs are matched.", len(dupes), dupes))
    if neg:
        notes.append(_note("nrm.neg_lag", {"n": len(neg)}, f"{len(neg)} relationship(s) have a negative lag (lead); they are applied as written.", len(neg), neg))
    if cstr_mapped:
        notes.append(_note("nrm.constraint_mapped", {"n": len(cstr_mapped)}, f"{len(cstr_mapped)} constraint(s) were mapped from the P6 constraint codes. This mapping has not been checked against P6 itself.", len(cstr_mapped), cstr_mapped))
    if unknown_cstr:
        notes.append(_note("nrm.unknown_field", {"field": "cstr_type", "n": len(unknown_cstr)}, f"{len(unknown_cstr)} activity(ies) have a constraint code the engine does not know; they are ignored.", len(unknown_cstr), unknown_cstr))
    if bad_type:
        notes.append(_note("nrm.unknown_field", {"field": "pred_type", "n": bad_type}, f"{bad_type} relationship(s) have an unknown type and are treated as finish-to-start.", bad_type))

    # data date and progress consistency
    if data_date is None:
        m = -1e9
        for a in acts:
            if a["as"] is not None and a["as"] > m:
                m = a["as"]
            if a["af"] is not None and a["af"] > m:
                m = a["af"]
        if m > -1e9 and any(a["status"] != "ns" for a in acts):
            data_date = m
            notes.append(_note("nrm.dates_recalculated", {"reason": "no_data_date", "dataDate": to_iso(m)}, f"The file has no data date; the latest actual date ({to_iso(m)}) is used.", 1))
    dd_next = dd_min is not None and dd_min >= 720
    r_n = r_s = 0
    if data_date is not None:
        for a in acts:
            if a["status"] != "ip":
                continue
            rd = pd(a["raw"].get("restart_date"))
            if rd is None:
                continue
            if rd == data_date + 1 or (data_date < rd <= data_date + 3):
                r_n += 1
            elif rd == data_date:
                r_s += 1
    if r_n + r_s > 0:
        dd_next = r_n > r_s
    tol = opts["oosTolerance"] if opts.get("oosTolerance") is not None else 1
    after_dd: list[str] = []
    oos: list[str] = []
    if data_date is not None:
        for a in acts:
            if (a["as"] is not None and a["as"] > data_date) or (a["af"] is not None and a["af"] > data_date):
                after_dd.append(a["code"])
    for a in acts:
        if a["status"] == "ns" or a["kind"] == "loe" or (data_date is not None and a["as"] is not None and a["as"] > data_date):
            continue
        for r in a["preds"]:
            p = acts[r["from"]]
            if p["kind"] == "loe":
                continue
            if _oos_violation(a, p, r, tol):
                oos.append(a["code"])
                break
    if after_dd:
        notes.append(_note("nrm.actual_after_dd", {"n": len(after_dd), "dataDate": to_iso(data_date) if data_date is not None else None}, f"{len(after_dd)} activity(ies) have an actual date after the data date.", len(after_dd), after_dd))
    if oos:
        notes.append(_note("nrm.out_of_sequence", {"n": len(oos)}, f"{len(oos)} activity(ies) show progress although a predecessor has not finished (out of sequence).", len(oos), oos))
    stored = sum(1 for a in acts if a["stored"]["es"] is not None)
    return {
        "projId": pid, "name": proj.get("proj_short_name") or "", "dataDate": data_date, "ddMin": dd_min,
        "planStart": pd(proj.get("plan_start_date")), "planEnd": pd(proj.get("plan_end_date")), "mustFinish": pd(proj.get("plan_end_date")),
        "ddNext": dd_next, "cals": cals, "defCal": def_cal, "acts": acts, "byCode": by_code, "byTask": by_task, "rels": rels,
        "notes": notes, "base": base, "span": span, "hasStored": stored > 0, "hasResources": len(rs) > 0, "oosList": oos,
        "afterDD": after_dd, "skippedWbs": skip_wbs, "loeCodes": loe,
        "counts": {"tasks": len(rows_t), "network": sum(1 for a in acts if a["kind"] != "loe"), "loe": len(loe), "wbs": len(skip_wbs),
                   "rels": len(rels), "complete": sum(1 for a in acts if a["status"] == "cp"),
                   "active": sum(1 for a in acts if a["status"] == "ip"), "notStarted": sum(1 for a in acts if a["status"] == "ns")},
    }
