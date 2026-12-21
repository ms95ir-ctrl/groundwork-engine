"""Programme quality check: all numbers and dates are computed here (code), never by a model.

DCMA-14-style thresholds are a RESEARCHED SUMMARY of secondary publishers (Deltek Acumen help,
a NASA cost-symposium deck, Bentley schedule API; accessed 2026-11-10). The paid DCMA manual
was not bought or opened. Thresholds are parameters, not contract rules.
"""
from __future__ import annotations

import csv
import io
import math
import pathlib
import re
from datetime import date

_HERE = pathlib.Path(__file__).parent
_ROOT = next(p for p in _HERE.parents if (p / "lib" / "cpm.py").exists())
import sys as _sys  # noqa: E402
if str(_ROOT) not in _sys.path:
    _sys.path.insert(0, str(_ROOT))
from lib import cpm  # noqa: E402  lib/cpm.py: ported from the earlier JS tools (cpm.js) (see its docstring)
from lib import xer  # noqa: E402  lib/xer.py: ported from the earlier JS tools (xer.js) (see its docstring)

PLAN_START = "2026-03-02"
KEY_DATE = "2026-05-29"
DISCLAIMER = ("The scheduling code is our own working-day calculation and is not verified "
              "against P6. Its dates are not a P6 report.")

# Default threshold set. cpt_days is 10 in the short demo; the JS checks default is 200.
DEFAULT_THRESHOLDS = {
    "thr_logic": 5, "thr_leads": 0, "thr_lags": 5, "thr_fs": 90, "thr_hard": 5,
    "thr_float": 44, "thr_dur": 44, "thr_lag_long": 44, "cpt_days": 10,
    # findings rules F (extra findings, outside the N-of-10 headline); parameters, not contract rules
    "thr_merge_preds": 3,    # an activity with this many predecessors or more is a merge hotspot
    "thr_sf": 0,             # start-to-finish links allowed
    "thr_redundant": 0,      # redundant links allowed
}
CSTR_CODES = {"MSO": "MS", "FNLT": "FB", "SNET": "SA", "FNET": "FA", "MFO": "MF", "SNLT": "SB"}
HARD = {"MSO", "MFO", "FNLT", "SNLT"}
_PRED = re.compile(r"^(.+?)(FS|SS|FF|SF)([+-]\d+)?$")


def load_csv(path) -> tuple[list[dict], list[dict]]:
    with open(path, newline="", encoding="utf-8") as fh:
        return parse_csv(fh)


def parse_csv(fh) -> tuple[list[dict], list[dict]]:
    """fh: any iterable of CSV lines (file or io.StringIO)."""
    acts, rels = [], []
    for row in csv.DictReader(fh):
        a = {"id": row["id"], "name": row["name"], "dur": int(row["dur_wd"])}
        if a["dur"] == 0:
            a.update(kind="ms", finMs=True)
        if row.get("constraint"):
            a["cstr"] = {"k": CSTR_CODES[row["constraint"]], "d": row["constraint_date"],
                         "hard": row["constraint"] in HARD, "code": row["constraint"]}
        acts.append(a)
        for p in filter(None, (row.get("predecessors") or "").split(";")):
            m = _PRED.match(p.strip())
            if not m:
                raise ValueError(f"bad predecessor {p!r} on {a['id']}")
            rels.append({"from": m.group(1), "to": a["id"], "type": m.group(2),
                         "lag": int(m.group(3) or 0)})
    return acts, rels


def pct(a: int, b: int) -> float:
    """Percent to one decimal, half up (same rounding as the JS original)."""
    return math.floor(1000 * a / b + 0.5) / 10 if b else 0


def _lag_txt(r):
    return f"{r['from']} {r['type']}{r['lag']:+d} {r['to']}" if r["lag"] else f"{r['from']} {r['type']} {r['to']}"


_CODE_FROM_K = {"MS": "MSO", "FB": "FNLT", "SA": "SNET", "FA": "FNET", "MF": "MFO", "SB": "SNLT", "SO": "SO", "FO": "FO", "AL": "ALAP"}


def _iso(n):
    return None if n is None else cpm.to_iso(n)


def normalise_input(csv_text=None, xer_text=None, path=None, name=None, plan_start=None) -> dict:
    """ONE input normaliser for the tool: a CSV (demo format) or an XER export becomes the same thing.

    Returns {name, format, acts, rels, model, plan_start, data_date, key_date_hint, notes}. `acts`/`rels` are the plain
    lists the checks read; `model` is the lib/cpm.py model the schedule runs on (for XER this is lib/xer.py's model with its
    own calendars; for CSV a Monday-Friday calendar). `notes` are lib/xer.py's nrm.* notes (empty for CSV).
    """
    if path and not (csv_text or xer_text):
        txt = pathlib.Path(path).read_text(encoding="utf-8-sig")
        if str(path).lower().endswith(".xer"):
            xer_text = txt
        else:
            csv_text = txt
    if xer_text:
        model = xer.to_model(xer.parse_xer(xer_text))
        keep = {a["i"] for a in model["acts"] if a["kind"] != "loe"}
        acts = []
        for a in model["acts"]:
            if a["i"] not in keep:
                continue
            d = {"id": a["code"], "name": a["name"], "dur": a["dur"], "status": a["status"], "rem": a["rem"],
                 "as": _iso(a["as"]), "af": _iso(a["af"]), "stored": a["stored"], "nrsrc": a["nrsrc"]}
            if a["kind"] == "ms":
                d.update(kind="ms", finMs=a["finMs"])
            k = a["cstr"]
            if k:
                d["cstr"] = {"k": k["k"], "d": _iso(k["d"]), "hard": bool(k["hard"]), "code": _CODE_FROM_K.get(k["k"], k["k"])}
            acts.append(d)
        rels = [{"from": model["acts"][r["from"]]["code"], "to": model["acts"][r["to"]]["code"], "type": r["type"], "lag": r["lag"]}
                for r in model["rels"] if r["from"] in keep and r["to"] in keep]
        hint = None
        fb = [a["cstr"]["d"] for a in acts if a.get("kind") == "ms" and a.get("cstr") and a["cstr"]["k"] == "FB"]
        if fb:
            hint = min(fb)
        elif model["planEnd"] is not None:
            hint = _iso(model["planEnd"])
        return {"name": name or "submitted-programme.xer", "format": "xer", "acts": acts, "rels": rels, "model": model,
                "plan_start": _iso(model["planStart"]), "data_date": _iso(model["dataDate"]) or _iso(model["planStart"]),
                "key_date_hint": hint, "notes": model["notes"]}
    if csv_text is None:
        raise ValueError("no programme given: pass csv_text, xer_text or path")
    acts, rels = parse_csv(io.StringIO(csv_text))
    start = plan_start or PLAN_START  # a CSV has no project start of its own: the run input may give one
    model = cpm.build_model(acts, rels, start)
    return {"name": name or "submitted-programme.csv", "format": "csv", "acts": acts, "rels": rels, "model": model,
            "plan_start": start, "data_date": start, "key_date_hint": None, "notes": []}


def schedule(acts, rels, plan_start, delay_days=None, model=None):
    """Run lib/cpm.py. Returns R[id] = {es, ef, tf, ...} with datetime.date values, fin, and the driving path.

    The path is the driving chain ending at the LAST activity (in network order) that finishes on the project
    finish day, so a finish milestone sitting on its predecessor's finish day is included, as in the spec demo.
    (cpm.longest_path() would stop at the predecessor on a tie; see lib/test_cpm.py.)
    """
    from datetime import date, timedelta
    model = model or cpm.build_model(acts, rels, plan_start)
    idx = {a["id"]: model["byCode"][a["id"]]["i"] for a in acts}
    opts = {"delay": {idx[k]: v for k, v in (delay_days or {}).items()}} if delay_days else {}
    r = cpm.run(model, opts)
    if "error" in r:
        return r
    day = lambda n: date(1970, 1, 1) + timedelta(days=int(n))
    R = {}
    for a in acts:
        i = idx[a["id"]]
        R[a["id"]] = {"es": day(r["es"][i]), "ef": day(r["ef"][i]), "tf": r["tf"][i], "drv": r["drv"][i]}
    last = [i for i in r["order"] if r["ef"][i] == r["fin"] and not r["off"][i] and not r["loe"][i]][-1]
    path = [model["acts"][i]["code"] for i in cpm.chain_to(r, last)]
    return {"R": R, "fin": day(r["fin"]), "fin_n": r["fin"], "path": path, "cal": model["defCal"], "start_n": r["start"]}


EXTRA_NOTE = ("Additional checks, reported separately from the spec's 10 (they are not in the 'N of 10 checks failed' headline). "
              "Invalid dates (limit 0) and CPLI (at least 0.95) follow the DCMA-style convention: a researched summary of public "
              "secondary sources (DCMA-EA PAM 200.1 pamphlet text, SOMA and Humphreys guides, Deltek help). "
              "The paid DCMA manual was not bought. Not contract rules.")
NOT_RUN = [
    {"id": "resources", "why": "needs a resource table in the file; the spec demo has none (assumption in the catalog)"},
    {"id": "missed_tasks", "why": "needs baseline finish dates and progress; the spec demo has neither (assumption in the catalog)"},
    {"id": "bei", "why": "needs baseline finish dates and progress; the spec demo has neither (assumption in the catalog)"},
]


def invalid_dates(acts, data_date: str) -> dict:
    """DCMA-style invalid dates: an actual start/finish after the data date, an actual finish before its start, or a
    forecast date stored in the file that lies before the data date on an incomplete activity. Limit 0 (count)."""
    dd = cpm.pd(data_date)
    future, backwards, past = [], [], []
    for a in acts:
        s_, f_ = cpm.pd(a.get("as")) if a.get("as") else None, cpm.pd(a.get("af")) if a.get("af") else None
        if (s_ is not None and s_ > dd) or (f_ is not None and f_ > dd):
            future.append(a["id"])
        if s_ is not None and f_ is not None and f_ < s_:
            backwards.append(a["id"])
        st = a.get("stored") or {}
        if a.get("status") != "cp":
            if a.get("status") == "ns" and st.get("es") is not None and st["es"] < dd:
                past.append(a["id"])
            elif st.get("ef") is not None and st["ef"] < dd:
                past.append(a["id"])
    ids = list(dict.fromkeys(future + backwards + past))
    text = (f"{len(ids)} activities have an invalid date against the data date {data_date}: {len(future)} actual date(s) after it, "
            f"{len(backwards)} actual finish before its start, {len(past)} forecast date(s) stored in the file before it; limit 0."
            + (" " + ", ".join(ids) + "." if ids else ""))
    return {"id": "invalid_dates", "title": "Invalid dates", "value": len(ids), "unit": "", "limit": 0,
            "status": "pass" if not ids else "fail", "text": text, "ids": ids}


def cpli(res, data_date: str, plan_start: str, key_date, limit: float = 0.95) -> dict:
    """Critical path length index = (CPL + TF) / CPL. CPL = working days from the data date (or plan start if later) to
    the project finish; TF = working days between the forecast finish and the key date (negative when late), else the
    float of the finishing activity. At least 0.95 expected."""
    cal, fin_n = res["cal"], res["fin_n"]
    start_n = max(cpm.pd(data_date), cpm.pd(plan_start))
    cpl = cal.cnt(fin_n + 1) - cal.cnt(cal.next(start_n))
    if key_date:
        tf = cal.cnt(cal.prev(cpm.pd(key_date)) + 1) - cal.cnt(fin_n + 1)
        tf_src = f"between the forecast finish and the key date {key_date}"
    else:
        tf = res["R"][res["path"][-1]]["tf"]
        tf_src = f"of {res['path'][-1]}"
    if cpl <= 0 or (isinstance(tf, float) and math.isnan(tf)):
        return {"id": "cpli", "title": "Critical path length index", "value": None, "unit": "", "limit": limit,
                "status": "n/a", "text": "Not applicable: no remaining critical path length.", "ids": []}
    v = math.floor((cpl + tf) / cpl * 100 + 0.5) / 100
    text = (f"Critical path length {cpl} working days from {cpm.to_iso(cal.next(start_n))} to {res['fin'].isoformat()}; total float "
            f"{tf_src} is {tf} working days; CPLI = ({cpl} {'+' if tf >= 0 else '-'} {abs(tf)}) / {cpl} = {v:.2f}; at least {limit:.2f} expected.")
    return {"id": "cpli", "title": "Critical path length index", "value": v, "unit": "", "limit": limit,
            "status": "pass" if v >= limit else "fail", "text": text, "ids": [res["path"][-1]]}


RULES_NOTE = ("Findings rules F, reported separately from the spec's 10 (not in the 'N of 10 checks failed' headline). "
              "Merge hotspots, start-to-finish links and redundant links are common schedule-review practice, a researched "
              "summary of public secondary sources (Deltek Acumen help, SOMA and Humphreys guides); they are not part of the "
              "DCMA 14-point list as we read it, the paid DCMA manual was not bought, and no limit here is a contract rule.")


def _rule(rid, title, value, unit, limit, fail, text, ids, severity):
    return {"id": rid, "rule": "qc." + rid, "title": title, "value": value, "unit": unit, "limit": limit,
            "status": "fail" if fail else "pass", "text": text, "ids": ids, "severity": severity}


def merge_hotspots(acts, rels, limit: int) -> dict:
    """Incomplete activities with at least `limit` distinct predecessor activities."""
    inc = {a["id"] for a in acts if a.get("status") != "cp"}
    preds: dict[str, set] = {}
    for r in rels:
        preds.setdefault(r["to"], set()).add(r["from"])
    hot = sorted(((i, len(p)) for i, p in preds.items() if i in inc and len(p) >= limit), key=lambda x: (-x[1], x[0]))
    text = (f"{len(hot)} {'activity has' if len(hot) == 1 else 'activities have'} {limit} or more predecessors (merge hotspots): "
            + ("; ".join(f"{i} ({n})" for i, n in hot) if hot else "none") + ". A merge point is a place where a late "
            "predecessor can delay the activity; review its logic.")
    return _rule("merge_hotspot", "Merge hotspots", len(hot), "", 0, bool(hot), text, [i for i, _ in hot], "low")


def sf_links(rels, limit: int) -> dict:
    """Start-to-finish relationships (the successor finishes when the predecessor starts)."""
    sf = [r for r in rels if r["type"] == "SF"]
    text = (f"{len(sf)} start-to-finish {'relationship' if len(sf) == 1 else 'relationships'}; limit {limit}. "
            + ("; ".join(_lag_txt(r) for r in sf) if sf else "none") + ".")
    return _rule("sf_links", "Start-to-finish links", len(sf), "", limit, len(sf) > limit, text,
                 [f"{r['from']}→{r['to']}" for r in sf], "medium")


def redundant_links(acts, rels, limit: int) -> dict:
    """A finish-to-start link p->s is redundant when s is already driven after p through another chain of finish-to-start
    links (each with a lag of 0 or more) whose lags add up to at least this link's lag. Parallel duplicate links are
    not examined."""
    fs = [r for r in rels if r["type"] == "FS" and r["lag"] >= 0]
    out: dict[str, list] = {}
    for r in fs:
        out.setdefault(r["from"], []).append(r)
    def longest_to(node, target, seen):
        """Largest total lag over FS chains node -> target (at least one link); None if there is no chain."""
        res = None
        for r in out.get(node, []):
            if r["to"] in seen:
                continue
            if r["to"] == target:
                cand = r["lag"]
            else:
                sub = longest_to(r["to"], target, seen | {node})
                cand = None if sub is None else r["lag"] + sub
            if cand is not None and (res is None or cand > res):
                res = cand
        return res

    red = []
    for e in fs:
        alt = None
        for r in out.get(e["from"], []):
            if r is e or r["to"] == e["to"]:     # not the link itself, not a parallel link: need an intermediate activity
                continue
            sub = longest_to(r["to"], e["to"], {e["from"]})
            if sub is not None and (alt is None or r["lag"] + sub > alt):
                alt = r["lag"] + sub
        if alt is not None and alt >= e["lag"]:
            red.append(e)
    text = (f"{len(red)} redundant {'link' if len(red) == 1 else 'links'}; limit {limit}. "
            + ("; ".join(_lag_txt(r) for r in red) if red else "none") + ". A redundant link adds clutter without changing the dates.")
    return _rule("redundant_links", "Redundant links", len(red), "", limit, len(red) > limit, text,
                 [f"{r['from']}→{r['to']}" for r in red], "low")


def rule_checks(acts, rels, TH) -> list[dict]:
    return [merge_hotspots(acts, rels, TH["thr_merge_preds"]), sf_links(rels, TH["thr_sf"]),
            redundant_links(acts, rels, TH["thr_redundant"])]


def quality_check(acts, rels, thresholds=None, plan_start=PLAN_START, key_date=KEY_DATE, model=None, data_date=None) -> dict:
    TH = dict(DEFAULT_THRESHOLDS, **(thresholds or {}))
    res = schedule(acts, rels, plan_start, model=model)
    if "error" in res:
        return {"error": res["error"], "loop": res["loop"], "disclaimer": DISCLAIMER}
    R = res["R"]
    incomplete = [a for a in acts if a.get("status") != "cp"]
    n = len(incomplete)
    inc = {a["id"] for a in incomplete}
    incoming = {a["id"]: [] for a in acts}
    outgoing = {a["id"]: [] for a in acts}
    for r in rels:
        incoming[r["to"]].append(r)
        outgoing[r["from"]].append(r)

    no_pred_all = [a for a in incomplete if not incoming[a["id"]]]
    no_succ_all = [a for a in incomplete if not outgoing[a["id"]]]
    first = last = None
    for a in no_pred_all:
        if first is None or R[a["id"]]["es"] < R[first["id"]]["es"]:
            first = a
    for a in no_succ_all:
        if last is None or R[a["id"]]["ef"] > R[last["id"]]["ef"]:
            last = a
    no_pred = [a for a in no_pred_all if a is not first]
    no_succ = [a for a in no_succ_all if a is not last]
    miss = list(dict.fromkeys([a["id"] for a in no_pred] + [a["id"] for a in no_succ]))  # unique

    leads = [r for r in rels if r["lag"] < 0]
    lags = [r for r in rels if r["lag"] > 0]
    long_lags = [r for r in lags if r["lag"] > TH["thr_lag_long"]]
    not_fs = [r for r in rels if r["type"] != "FS"]
    fs_share = pct(len(rels) - len(not_fs), len(rels))
    hard = [a for a in incomplete if a.get("cstr", {}).get("hard")]
    contractual = [a for a in hard if a.get("kind") == "ms" or re.search(r"completion|handover|key date", a["name"], re.I)]
    other_hard = [a for a in hard if a not in contractual]
    hc_pct = pct(len(other_hard), n)
    high_float = [a for a in incomplete if R[a["id"]]["tf"] > TH["thr_float"]]
    neg_float = [a for a in incomplete if R[a["id"]]["tf"] < 0]
    high_dur = [a for a in incomplete if a.get("kind") != "ms" and a["dur"] > TH["thr_dur"]]

    checks: list[dict] = []

    def add(cid, title, value, unit, limit, ok, text, ids):
        checks.append({"id": cid, "title": title, "value": value, "unit": unit, "limit": limit,
                       "status": "pass" if ok else "fail", "text": text, "ids": ids})

    logic_pct = pct(len(miss), n)
    add("logic_missing", "Missing logic", logic_pct, "%", TH["thr_logic"], logic_pct <= TH["thr_logic"],
        f"{len(miss)} of {n} incomplete activities ({logic_pct:g}%) miss a predecessor ({len(no_pred)}) or a "
        f"successor ({len(no_succ)}); limit {TH['thr_logic']}%. Natural open start {first['id'] if first else 'n/a'} "
        f"and natural open finish {last['id'] if last else 'n/a'} are excluded.", miss)
    add("open_ends", "Open ends (not the project finish)", len(no_succ), "", 0, not no_succ,
        f"{len(no_succ)} activities have no successor although they are not the project finish: "
        f"{', '.join(a['id'] for a in no_succ)}.", [a["id"] for a in no_succ])
    add("leads", "Leads (negative lags)", len(leads), "", TH["thr_leads"], len(leads) <= TH["thr_leads"],
        f"{len(leads)} relationship has a lead (negative lag); limit {TH['thr_leads']}. "
        + "; ".join(_lag_txt(r) for r in leads) + "." if len(leads) == 1 else
        f"{len(leads)} relationships have a lead (negative lag); limit {TH['thr_leads']}. "
        + "; ".join(_lag_txt(r) for r in leads) + ".", [f"{r['from']}→{r['to']}" for r in leads])
    lag_pct = pct(len(lags), len(rels))
    add("lags", "Lags", lag_pct, "%", TH["thr_lags"], lag_pct <= TH["thr_lags"],
        f"{len(lags)} of {len(rels)} relationships ({lag_pct:g}%) have a lag, {len(long_lags)} of them longer than "
        f"{TH['thr_lag_long']} working days; limit {TH['thr_lags']}%. " + "; ".join(_lag_txt(r) for r in lags) + ".",
        [f"{r['from']}→{r['to']}" for r in lags])
    add("rel_types", "Finish-to-start share", fs_share, "%", TH["thr_fs"], fs_share >= TH["thr_fs"],
        f"{fs_share:g}% of relationships are finish-to-start (non-FS: {len(not_fs)} of {len(rels)}); at least "
        f"{TH['thr_fs']}% expected. Non-FS: " + "; ".join(f"{r['from']} {r['type']} {r['to']}" for r in not_fs) + ".",
        [f"{r['from']}→{r['to']}" for r in not_fs])
    add("hard_constraints", "Hard constraints (non-contractual share)", hc_pct, "%", TH["thr_hard"], hc_pct <= TH["thr_hard"],
        f"{len(hard)} hard constraints ({len(contractual)} {'looks' if len(contractual) == 1 else 'look'} contractual: {', '.join(a['id'] for a in contractual)}; "
        f"{len(other_hard)} {'does' if len(other_hard) == 1 else 'do'} not: " + "; ".join(f"{a['id']} {a['cstr']['k']} {a['cstr']['d']}" for a in other_hard)
        + f"). Non-contractual hard constraints are {hc_pct:g}% of incomplete activities; limit {TH['thr_hard']}%.",
        [a["id"] for a in hard])
    hf_pct = pct(len(high_float), n)
    add("high_float", "High total float", hf_pct, "%", 5, hf_pct <= 5,
        f"{len(high_float)} of {n} incomplete activities ({hf_pct:g}%) have total float above {TH['thr_float']} "
        f"working days; limit 5%. " + "; ".join(f"{a['id']} TF={R[a['id']]['tf']}" for a in high_float) + ".",
        [a["id"] for a in high_float])
    add("negative_float", "Negative total float", len(neg_float), "", 0, not neg_float,
        f"{len(neg_float)} incomplete activities have negative total float: "
        + "; ".join(f"{a['id']} TF={R[a['id']]['tf']}" for a in neg_float) + ".", [a["id"] for a in neg_float])
    hd_pct = pct(len(high_dur), n)
    add("high_duration", "High duration", hd_pct, "%", 5, hd_pct <= 5,
        f"{len(high_dur)} {'activity' if len(high_dur) == 1 else 'activities'} ({hd_pct:g}%) {'has' if len(high_dur) == 1 else 'have'} a duration above {TH['thr_dur']} working days; limit 5%. "
        + "; ".join(f"{a['id']} {a['dur']} wd" for a in high_dur) + ".", [a["id"] for a in high_dur])

    path = [i for i in res["path"] if (lambda a: a.get("status") != "cp" and a.get("kind") != "ms")(next(x for x in acts if x["id"] == i))]
    cpt = None
    if path:
        t, days = path[0], TH["cpt_days"]
        r2 = schedule(acts, rels, plan_start, {t: days}, model=model)
        moved = cpm.wd_diff(res["cal"], res["fin_n"], r2["fin_n"])
        ok = abs(moved - days) <= 1
        cpt = {"activity": t, "delay": days, "moved": moved, "new_finish": r2["fin"].isoformat(), "ok": ok}
        why = ("as expected" if ok else "the path does not carry the delay through")
        text = (f"Adding {days} working days to {t} moved the project finish from {res['fin'].isoformat()} to "
                f"{r2['fin'].isoformat()} ({moved} working days; {why}).")
        pinned = [a for a in acts if a.get("cstr", {}).get("code") == "MSO"]
        if not ok and pinned:
            text += (f" The Must-Start-On on {pinned[0]['id']} pins the remaining dates, so a delay upstream of that "
                     "constraint does not move the finish — which is the point of the test.")
        add("critical_path_test", "Critical path test", moved, "wd", days, ok, text, [t])

    failed = [c for c in checks if c["status"] == "fail"]
    fin = res["fin"]
    dd_iso = data_date or plan_start
    extras = [invalid_dates(acts, dd_iso), cpli(res, dd_iso, plan_start, key_date)]
    rules_f = rule_checks(acts, rels, TH)
    return {
        "recomputed_finish": fin.isoformat(),
        "key_date": key_date,
        "margin_calendar_days": (date.fromisoformat(key_date) - fin).days if key_date else None,
        "longest_path": res["path"],
        "checks": checks,
        "failed": len(failed),
        "tested": len(checks),
        "headline": f"{len(failed)} of {len(checks)} checks failed. Recommend: return.",
        "open_start": first["id"] if first else None,
        "open_finish": last["id"] if last else None,
        "float": {a["id"]: R[a["id"]]["tf"] for a in acts},
        "critical_path_test": cpt,
        "draft_comments": [{"n": i + 1, "check": c["id"], "ids": c["ids"], "topic": c["title"]}
                           for i, c in enumerate(failed)],
        "extra_checks": extras,
        "extra_failed": sum(1 for c in extras if c["status"] == "fail"),
        "extra_note": EXTRA_NOTE,
        "extra_not_run": NOT_RUN,
        "rule_checks": rules_f,
        "rule_failed": sum(1 for c in rules_f if c["status"] == "fail"),
        "rules_note": RULES_NOTE,
        "thresholds": TH,
        "threshold_note": "DCMA-14-style defaults: a researched summary of secondary sources (Deltek, NASA deck, "
                          "Bentley), accessed 2026-11-10. The paid DCMA manual was not bought. Review conventions, "
                          "not contract rules.",
        "disclaimer": DISCLAIMER,
    }


def run_input(csv_text=None, xer_text=None, path=None, thresholds=None, key_date=None, name=None) -> dict:
    """Normalise a CSV or XER programme and run the check. Same function, same result shape for both."""
    n = normalise_input(csv_text=csv_text, xer_text=xer_text, path=path, name=name)
    kd = key_date or n["key_date_hint"] or (KEY_DATE if n["format"] == "csv" else None)
    out = quality_check(n["acts"], n["rels"], thresholds, plan_start=n["plan_start"], key_date=kd, model=n["model"],
                        data_date=n["data_date"])
    out["input"] = {"name": n["name"], "format": n["format"], "activities": len(n["acts"]), "relationships": len(n["rels"]),
                    "notes": [{"code": x["code"], "text": x["text"]} for x in n["notes"]]}
    return out


def run_fixture(path=None) -> dict:
    acts, rels = load_csv(path or _HERE / "fixtures" / "northgate-submitted-quality.csv")
    return quality_check(acts, rels)


_NUM = re.compile(r"\d+(?:\.\d+)?")


def unknown_figures(draft: str, *allowed_sources) -> list[str]:
    """Numbers in an agent draft that appear in none of the allowed sources (code result, input).

    Sources are strings or JSON-able objects. A model may only quote figures code produced.
    """
    import json
    allowed = set()
    for src in allowed_sources:
        allowed |= set(_NUM.findall(src if isinstance(src, str) else json.dumps(src, ensure_ascii=False, default=str)))
    return sorted({n for n in _NUM.findall(draft) if n not in allowed})
