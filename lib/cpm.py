"""Working-day critical path method (CPM), ported to Python, one calendar per activity.

Source: ported from the earlier JS tools (cpm.js) in the old private Groundwork repository (GitHub), branch main.
  Git blob sha:  b7b48700b469b243ad09eba49f927ceabbd1e85e  (13,740 bytes; verified byte-for-byte)
  Last commit touching the file on main: 5220368c80853e7853cb20d899ef03c5a7fc8c5f
Calendar maths (makeCalendar, dow) come from the earlier JS tools (xer.js), blob 3da3f1a4c05555df7bc7dbd2a038c12dda4ce919.
JS tests: the earlier JS tools (run.js), blob 66074cce8e2573820ef476a636580c35f066067c (the "cpm:" cases are ported in
lib/test_cpm.py). Read-only copies of the sources used for this port: /workspace/cpm-port/.

Our own scheduling code, not verified against P6.

Same conventions as the JS:
- Dates are day numbers (days since 1970-01-01); an activity occupies workday slots of its own calendar:
  start = first slot, finish = last slot (inclusive, end of day). A zero-duration activity occupies one slot.
- FS: successor start >= pF+1 shifted by lag workdays of the lag calendar (the predecessor's calendar);
  SS: start >= pS shifted; FF: finish >= (pF+1 shifted) - 1; SF: finish >= pS shifted.
- Backward pass inverts these by binary search over predecessor slots.
- Total float = latest-finish slot minus early-finish slot; critical if tf <= threshold (default 0).

Port notes (deviations are listed here, none in the arithmetic):
- Model objects are plain dicts instead of JS objects, option bags are dicts, typed arrays are lists
  (tf/ff default to NaN as in the JS, so unscheduled or complete activities keep NaN float).
- Not ported: XER parsing and toModel (xer.js). `build_model` below is an addition that builds a model
  from simple activity/relationship dicts on one 5-day calendar, for tests and the planner tools.
- Not ported: checks.js, update.js and the other earlier JS modules.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Callable

DISCLAIMER = "Our own scheduling code, not verified against P6."

_EPOCH = date(1970, 1, 1)
NAN = float("nan")


# ---- day numbers ------------------------------------------------------------------------------------
def pd(s: str | None) -> int | None:
    """ISO date (or datetime) string -> day number."""
    if s is None:
        return None
    return (date.fromisoformat(str(s).strip()[:10]) - _EPOCH).days


def to_iso(d: int) -> str:
    return (_EPOCH + timedelta(days=int(d))).isoformat()


def dow(d: int) -> int:
    """0 = Sunday (1970-01-01 was a Thursday)."""
    return (d + 4) % 7


# ---- calendar (xer.js makeCalendar) -----------------------------------------------------------------
class Calendar:
    def __init__(self, week: list[float], base: int, span: int, exc: dict[int, float] | None = None,
                 id: Any = "_default", name: str = "Default 5-day week", hpd: float | None = None,
                 source: str = "assumed"):
        exc = exc or {}
        self.id, self.name, self.week, self.base, self.span, self.source = id, name, week, base, span, source
        self.exc = exc
        self._work = [0] * span
        self._cnt = [0] * (span + 1)
        dates: list[int] = []
        for i in range(span):
            d = base + i
            e = exc.get(d)
            h = e if e is not None else week[dow(d)]
            self._cnt[i] = len(dates)
            if h > 0:
                self._work[i] = 1
                dates.append(d)
        self._cnt[span] = len(dates)
        sum_h = n_w = 0
        for h in week:
            if h > 0:
                sum_h += h
                n_w += 1
        self.hpd = hpd or (math.floor(sum_h / n_w * 100 + 0.5) / 100 if n_w else 8)
        self.dates = dates
        self.nd = len(dates)
        self.end = base + span

    def cnt(self, d: int) -> int:
        """Workdays strictly before day d."""
        i = d - self.base
        return 0 if i <= 0 else self.nd if i >= self.span else self._cnt[i]

    def date(self, i: int) -> int:
        """The i-th workday (0-based), clamped."""
        if not self.nd:
            return self.base
        return self.dates[0 if i < 0 else self.nd - 1 if i >= self.nd else i]

    def next(self, d: int) -> int:
        return self.date(self.cnt(d))

    def prev(self, d: int) -> int:
        return self.date(self.cnt(d + 1) - 1)

    def is_work(self, d: int) -> bool:
        i = d - self.base
        return 0 <= i < self.span and self._work[i] == 1

    def wd_between(self, a: int, b: int) -> int:
        return self.cnt(b) - self.cnt(a)


def make_calendar(week, base, span, exc=None, **kw) -> Calendar:
    return Calendar(week, base, span, exc, **kw)


# ---- relationship maths -----------------------------------------------------------------------------
def _fs_b(B: int, lag: int, lc: Calendar) -> int:
    if not lag:
        return B
    c = lc.cnt(B)
    return lc.date(c + lag - 1) + 1 if lag > 0 else lc.date(c + lag)


def req_of(type_: str, lag: int, pS: int, pF: int, lc: Calendar) -> int:
    if type_ == "FS":
        return _fs_b(pF + 1, lag, lc)
    if type_ == "SS":
        return pS if lag == 0 else lc.date(lc.cnt(pS) + lag)
    if type_ == "FF":
        return _fs_b(pF + 1, lag, lc) - 1
    return pS if lag == 0 else lc.date(lc.cnt(pS) + lag)  # SF


def _is_start_type(t: str) -> bool:
    return t in ("FS", "SS")


def _is_fin_ms(a: dict) -> bool:
    return bool(a.get("finMs")) and a.get("kind") == "ms"


def _is_start_ms(a: dict) -> bool:
    return a.get("kind") == "ms" and not a.get("finMs")


def _find_loop(n: int, preds: list[list[dict]], done: list[int]) -> list[int]:
    cur = -1
    for i in range(n):
        if not done[i]:
            cur = i
            break
    seen: dict[int, int] = {}
    path: list[int] = []
    while cur >= 0 and cur not in seen:
        seen[cur] = len(path)
        path.append(cur)
        nx = -1
        for r in preds[cur]:
            if not done[r["from"]]:
                nx = r["from"]
                break
        cur = nx
    if cur < 0:
        return path[:8]
    return list(reversed(path[seen[cur]:]))


def _truthy_num(v) -> float:
    return v if v else 0


# ---- the run -----------------------------------------------------------------------------------------
def run(model: dict, opts: dict | None = None) -> dict:
    """opts: dataDate, mode ('retained'|'override'), threshold, durOverride {i: days}, durFn(i, startDay, len, cal)->len,
    calOverride {i: cal}, skip set, extraRels [{from,to,type,lag}], extra [{code,name,dur,cal,kind}],
    delay {i: days added to remaining duration}, useMustFinish, ddNext, ignoreProgress, floorStart {i: day}, floorFinish {i: day}.
    Returns a dict of lists (es, ef, ls, lf, tf, ff, crit, drv, L, fixed, resume, ...) or {error: 'loop_in_logic', ...}."""
    opts = opts or {}
    acts = model["acts"]
    n0 = len(acts)
    extra = opts.get("extra") or []
    n = n0 + len(extra)
    skip = opts.get("skip") or None

    def node(i):
        return acts[i] if i < n0 else extra[i - n0]

    dd = opts["dataDate"] if "dataDate" in opts else model.get("dataDate")
    mode = opts.get("mode") or "retained"
    thr = opts.get("threshold") or 0
    if "ddNext" in opts:
        dd_next = opts["ddNext"]
    elif model.get("ddNext") is not None:
        dd_next = model["ddNext"]
    else:
        dd_next = model.get("ddMin") is not None and model["ddMin"] >= 720
    dd_b = None if dd is None else dd + (1 if dd_next else 0)
    prog = not opts.get("ignoreProgress")
    plan_start = model.get("planStart")

    if opts.get("extraRels"):
        preds = [[] for _ in range(n)]
        succs = [[] for _ in range(n)]
        for r in model["rels"]:
            preds[r["to"]].append(r)
            succs[r["from"]].append(r)
        for r in opts["extraRels"]:
            preds[r["to"]].append(r)
            succs[r["from"]].append(r)
    else:
        preds, succs = [], []
        for i in range(n):
            a = node(i)
            preds.append(a.get("preds") or [])
            succs.append(a.get("succs") or [])

    cal: list[Calendar] = [None] * n  # type: ignore[list-item]
    loe = [0] * n
    off = [0] * n
    co = opts.get("calOverride")
    for i in range(n):
        a = node(i)
        cal[i] = (co.get(i) if co else None) or a.get("cal") or model["defCal"]
        loe[i] = 1 if a.get("kind") == "loe" else 0
        if skip and i in skip:
            off[i] = 1

    def st(i):
        a = node(i)
        return a["status"] if prog and a.get("status") else "ns"

    # topological order (edges out of LOE and from skipped nodes are ignored)
    deg = [0] * n
    order: list[int] = []
    q: list[int] = []

    def usable(r):
        return not loe[r["from"]] and not off[r["from"]] and not off[r["to"]]

    for i in range(n):
        if not off[i]:
            for r in preds[i]:
                if usable(r):
                    deg[i] += 1
    for i in range(n):
        if not off[i] and not deg[i]:
            q.append(i)
    h = 0
    while h < len(q):
        i = q[h]
        h += 1
        order.append(i)
        if loe[i]:
            continue
        for r in succs[i]:
            if not off[r["to"]] and usable(r):
                deg[r["to"]] -= 1
                if deg[r["to"]] == 0:
                    q.append(r["to"])
    live = sum(1 for i in range(n) if not off[i])
    if len(order) < live:
        done = [0] * n
        for i in order:
            done[i] = 1
        for i in range(n):
            if off[i]:
                done[i] = 1
        cyc = _find_loop(n, [[r for r in p if usable(r) and not off[i]] for i, p in enumerate(preds)], done)
        return {"error": "loop_in_logic", "loop": [node(i).get("code") for i in cyc], "involved": live - len(order)}

    es, ef, L, resume = [0] * n, [0] * n, [0] * n, [0] * n
    drv = [-1] * n
    ls, lf = [0] * n, [0] * n
    tf, ff = [NAN] * n, [NAN] * n
    crit, fixed = [0] * n, [0] * n

    def lag_cal(r):
        return cal[r["from"]]

    def pfin(i):
        return ef[i] - 1 if _is_start_ms(node(i)) else ef[i]

    lb_ns = max(plan_start if plan_start is not None else -1e9, dd_b if dd_b is not None else -1e9)
    floor_start, floor_finish = opts.get("floorStart"), opts.get("floorFinish")
    dur_override, delay, dur_fn = opts.get("durOverride"), opts.get("delay"), opts.get("durFn")

    for i in order:
        a, c, s = node(i), cal[i], st(i)
        if loe[i]:  # start from predecessors; finish set after the pass
            sr = lb_ns if lb_ns > -1e9 else (model.get("planStart") or 0)
            d = -1
            for r in preds[i]:
                if off[r["from"]]:
                    continue
                if _is_start_type(r["type"]):
                    v = req_of(r["type"], r["lag"], es[r["from"]], pfin(r["from"]), lag_cal(r))
                    if v > sr:
                        sr, d = v, r["from"]
            if s != "ns" and a.get("as") is not None:
                sr = a["as"]
            es[i] = c.next(sr)
            ef[i] = es[i]
            drv[i] = d
            L[i] = 1
            continue
        if s == "cp":
            es[i] = a["as"] if a.get("as") is not None else a.get("af")
            ef[i] = a["af"] if a.get("af") is not None else a.get("as")
            L[i] = 1
            fixed[i] = 1
            continue
        if dur_override and i in dur_override:
            ln = dur_override[i]
        else:
            ln = a["rem"] if s == "ip" else a["dur"]
        if a.get("kind") == "ms" or ln < 1:
            ln = 1
        if delay and i in delay:
            ln += delay[i]
        if s == "ip":
            r0 = c.next(dd_b) if dd_b is not None else c.next(a["as"])
            fr, d = -1e9, -1
            if mode == "retained":
                for r in preds[i]:
                    if off[r["from"]] or loe[r["from"]]:
                        continue
                    if r["type"] == "FS":
                        v = req_of("FS", r["lag"], es[r["from"]], pfin(r["from"]), lag_cal(r))
                        if v > r0:
                            r0, d = v, r["from"]
                    elif r["type"] == "FF":
                        v = req_of("FF", r["lag"], es[r["from"]], pfin(r["from"]), lag_cal(r))
                        if v > fr:
                            fr, d = v, r["from"]
            r0 = c.next(r0)
            k = c.cnt(r0) + ln - 1
            f = c.date(k)
            if floor_finish and i in floor_finish and floor_finish[i] > fr:
                fr = floor_finish[i]
            if fr > f:
                f = c.next(fr)
            if dur_fn:
                l2 = dur_fn(i, r0, ln, c)
                if l2 != ln:
                    f = c.date(c.cnt(r0) + l2 - 1)
            es[i], ef[i], resume[i], L[i], drv[i], fixed[i] = a["as"], f, r0, ln, d, 0
            continue
        if _is_fin_ms(a):  # P6 finish milestone: sits at the end of the day its predecessor finishes
            cand, d = -1e9, -1
            for r in preds[i]:
                if off[r["from"]] or loe[r["from"]]:
                    continue
                v = req_of(r["type"], r["lag"], es[r["from"]], pfin(r["from"]), lag_cal(r)) - (1 if r["type"] == "FS" else 0)
                if v > cand:
                    cand, d = v, r["from"]
            lb = c.next(lb_ns)
            f0 = c.next(cand) if cand > -1e8 else lb
            if f0 < lb:
                f0 = lb
            if floor_start and i in floor_start and floor_start[i] > f0:
                f0 = c.next(floor_start[i])
                d = -1
            k = a.get("cstr")
            if k and k.get("d") is not None:
                if k["k"] in ("MS", "MF"):
                    f0 = c.next(k["d"])
                elif k["k"] in ("SA", "SO", "FA", "FO"):
                    f0 = max(f0, c.next(k["d"]))
            es[i] = ef[i] = f0
            L[i] = 1
            drv[i] = d
            continue
        sr, fr, d = lb_ns, -1e9, -1
        for r in preds[i]:
            if off[r["from"]] or loe[r["from"]]:
                continue
            v = req_of(r["type"], r["lag"], es[r["from"]], pfin(r["from"]), lag_cal(r))
            if _is_start_type(r["type"]):
                if v > sr:
                    sr, d = v, r["from"]
            elif v > fr:
                fr, d = v, r["from"]
        if floor_start and i in floor_start and floor_start[i] > sr:
            sr = floor_start[i]
            d = -1
        k = a.get("cstr")
        if k and k.get("d") is not None:
            if k["k"] in ("SA", "SO"):
                sr = max(sr, k["d"])
            elif k["k"] == "MS":
                sr = k["d"]
        s0 = c.next(sr)
        if sr <= -1e8:
            s0 = c.next(plan_start or 0)
        if dur_fn:
            ln = dur_fn(i, s0, ln, c)
        f0 = c.date(c.cnt(s0) + ln - 1)
        if fr > -1e8:
            ff0 = c.next(fr)
            if ff0 > f0:
                f0 = ff0
                s0 = c.date(c.cnt(f0) - (ln - 1))
        if k and k.get("d") is not None:
            if k["k"] in ("FA", "FO"):
                if f0 < k["d"]:
                    f0 = c.next(k["d"])
                    s0 = c.date(c.cnt(f0) - (ln - 1))
            elif k["k"] == "MF":
                f0 = c.next(k["d"])
                s0 = c.date(c.cnt(f0) - (ln - 1))
        es[i], ef[i], L[i], drv[i] = s0, f0, ln, d

    fin, start = -1e9, 1e9
    for i in range(n):
        if not off[i] and not loe[i]:
            if ef[i] > fin:
                fin = ef[i]
            if es[i] < start:
                start = es[i]
    # LOE hammocks end with their successors or the project
    for i in order:
        if loe[i]:
            f = -1e9
            for r in succs[i]:
                if not off[r["to"]] and not loe[r["to"]]:
                    v = ef[r["to"]] if r["type"] in ("FF", "SF") else cal[i].prev(es[r["to"]] - 1)
                    if v > f:
                        f = v
            if f < -1e8:
                f = fin
            ef[i] = max(es[i], cal[i].prev(f))

    # backward pass
    D = model["mustFinish"] if opts.get("useMustFinish") and model.get("mustFinish") is not None else fin

    def lim(j, r, early):
        if _is_fin_ms(node(j)):
            return (ef[j] if early else lf[j]) + (1 if r["type"] == "FS" else 0)
        return es[j] if early else ls[j]

    def max_k(i, r, lim_s, lim_f):
        """Largest finish slot index of pred i such that relationship r is satisfied."""
        c, a, ln, is_ip, lc = cal[i], node(i), L[i], st(i) == "ip", cal[i]
        lo, hi, best = 0, c.nd - 1, 0
        start_type = _is_start_type(r["type"])
        while lo <= hi:
            mid = (lo + hi) >> 1
            f_d0 = c.dates[mid]
            f_d = f_d0 - 1 if _is_start_ms(a) else f_d0
            s_d = es[i] if is_ip else c.dates[max(0, mid - ln + 1)]
            rq = req_of(r["type"], r["lag"], s_d, f_d, lc)
            ok = rq <= lim_s if start_type else rq <= lim_f
            if ok:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        return best

    for h in range(len(order) - 1, -1, -1):
        i = order[h]
        if loe[i]:
            continue
        a, c, s = node(i), cal[i], st(i)
        if s == "cp":
            ls[i], lf[i] = es[i], ef[i]
            continue
        lf_k = c.cnt(c.prev(D) + 1) - 1
        ff_k = 1e9
        ln = L[i]
        for r in succs[i]:
            j = r["to"]
            if off[j] or loe[j] or st(j) == "cp":
                continue
            if s == "ip" and not (r["type"] in ("FS", "FF")):
                continue
            mk = max_k(i, r, lim(j, r, False), lf[j])
            if mk < lf_k:
                lf_k = mk
            me = max_k(i, r, lim(j, r, True), ef[j])
            if me < ff_k:
                ff_k = me
        k = a.get("cstr") if a else None
        if k and k.get("d") is not None:
            cd = c.prev(k["d"])
            ck = c.cnt(cd + 1) - 1
            if k["k"] in ("FB", "MF", "FO"):
                lf_k = min(lf_k, ck)
            elif k["k"] in ("SB", "MS", "SO"):
                lf_k = min(lf_k, ck + ln - 1)
        lf[i] = c.date(lf_k)
        ls[i] = c.date(lf_k - ln + 1)
        ef_k = c.cnt(c.prev(ef[i]) + 1) - 1
        tf[i] = lf_k - ef_k
        ff[i] = tf[i] if ff_k >= 1e9 else max(0, min(ff_k - ef_k, tf[i] if tf[i] >= 0 else 0))
        if not ff[i] and ff[i] != 0:  # NaN -> 0 (as in the JS)
            ff[i] = 0
        crit[i] = 1 if tf[i] <= thr else 0

    # ALAP: move to the end of free float (does not move successors)
    for i in range(n):
        a = node(i)
        if (not off[i] and not loe[i] and a.get("cstr") and a["cstr"].get("k") == "AL" and st(i) == "ns"
                and ff[i] > 0):
            c = cal[i]
            es[i] = c.date(c.cnt(es[i]) + int(ff[i]))
            ef[i] = c.date(c.cnt(ef[i]) + int(ff[i]))
            tf[i] -= ff[i]
            ff[i] = 0

    return {"n": n, "n0": n0, "order": order, "es": es, "ef": ef, "ls": ls, "lf": lf, "tf": tf, "ff": ff,
            "crit": crit, "drv": drv, "L": L, "fixed": fixed, "resume": resume, "fin": fin, "start": start,
            "dataDate": dd, "deadline": D, "mode": mode, "threshold": thr, "node": node, "cal": cal,
            "off": off, "loe": loe, "st": st}


def stored_floors(model: dict) -> dict:
    """Forecast dates stored in the file as lower bounds (JS storedFloors)."""
    fs, ff = {}, {}
    for a in model["acts"]:
        if a.get("kind") == "loe":
            continue
        stored = a.get("stored") or {}
        if a.get("status") == "ns" and stored.get("es") is not None:
            fs[a["i"]] = stored["es"]
        elif a.get("status") == "ip" and stored.get("ef") is not None:
            ff[a["i"]] = stored["ef"]
    return {"floorStart": fs, "floorFinish": ff}


def chain_to(res: dict, i: int) -> list[int]:
    """Driving chain back from activity i following the driving predecessor."""
    out: list[int] = []
    c, g = i, 0
    while c >= 0 and g < 100000:
        out.insert(0, c)
        c = res["drv"][c]
        g += 1
    return out


def longest_path(res: dict) -> list[int]:
    """Chain ending at the activity that finishes last (ties: the smallest index)."""
    b = -1
    for i in range(res["n"]):
        if not res["off"][i] and not res["loe"][i] and (b < 0 or res["ef"][i] > res["ef"][b]):
            b = i
    return [] if b < 0 else chain_to(res, b)


def wd_diff(cal: Calendar, a: int, b: int) -> int:
    """Working days between two day numbers, finish-to-finish (inclusive of the later day)."""
    return cal.cnt(b + 1) - cal.cnt(a + 1)


# ---- addition (not in the JS): a model from simple dicts ---------------------------------------------
def build_model(acts: list[dict], rels: list[dict], plan_start: str, data_date: str | None = None,
                week: list[float] | None = None, cal: Calendar | None = None,
                cals: dict | None = None, default_cal=None, dd_next: bool | None = None) -> dict:
    """Build a model on one calendar (default Mon-Fri, no holidays).

    acts: id, name, dur (days), optional kind ('task'|'ms'|'loe'), finMs, status ('ns'|'ip'|'cp'), rem, as, af
          (ISO strings), cstr {k, d (ISO)} with the JS kinds SO FO SA FA SB FB MS MF AL.
    rels: from, to (activity ids), type FS|SS|FF|SF, lag (days, may be negative).
    cals: optional {id: Calendar}; an activity may name one with "cal" (else default_cal / the one calendar).
    """
    ps = pd(plan_start)
    c = cal or Calendar(week or [0, 8, 8, 8, 8, 8, 0], ps - 400, 5000)
    if cals:
        c = cals[default_cal] if default_cal is not None else next(iter(cals.values()))
    model_acts: list[dict] = []
    by: dict[str, dict] = {}
    for i, a in enumerate(acts):
        st_ = a.get("status", "ns")
        k = a.get("cstr")
        m = {"i": i, "code": a["id"], "name": a.get("name", ""), "cal": (cals or {}).get(a.get("cal"), c), "kind": a.get("kind") or ("ms" if a["dur"] == 0 else "task"),
             "finMs": bool(a.get("finMs")), "dur": a["dur"], "rem": 0 if st_ == "cp" else a.get("rem", a["dur"]),
             "status": st_, "as": pd(a.get("as")), "af": pd(a.get("af")),
             "cstr": {"k": k["k"], "d": pd(k["d"]), "hard": bool(k.get("hard"))} if k else None,
             "preds": [], "succs": [], "stored": {}}
        model_acts.append(m)
        by[a["id"]] = m
    out_rels = []
    for r in rels:
        p, s = by[r["from"]], by[r["to"]]
        rel = {"from": p["i"], "to": s["i"], "type": r["type"], "lag": r.get("lag", 0)}
        p["succs"].append(rel)
        s["preds"].append(rel)
        out_rels.append(rel)
    return {"acts": model_acts, "rels": out_rels, "planStart": ps, "dataDate": pd(data_date),
            "ddNext": dd_next, "ddMin": None, "defCal": c, "mustFinish": None, "byCode": by}
