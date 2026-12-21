"""Earned schedule, ported from the earlier JS tools (02-tools/core.js).

JavaScript source (comment in core.js):

    Weighted by cost (a.w) when any activity carries a cost, otherwise by baseline
    duration. Cost is spread evenly over the activity's duration. base: schedule()
    result of the baseline. pct: {id: 0..100}. D: working days elapsed at the data date.

`schedule` is included because `earned_schedule`'s `base` argument is a schedule()
result (early starts and the baseline finish). It is a straight port of the same
file's CPM forward/backward pass, not a full replacement for a later lib/cpm.py.
Arithmetic uses IEEE floats, as in the JS, so the same inputs give the same figures.
"""
from __future__ import annotations

from typing import Any


class Rec:
    """One activity's dates in a schedule() result (JS `R[id]`)."""

    def __init__(self, **kw: Any):
        self.__dict__.update(kw)


class ScheduleResult:
    """JS `{R, order, fin, path}`."""

    def __init__(self, R: dict, order: list, fin, path: list):
        self.R, self.order, self.fin, self.path = R, order, fin, path


class ESResult(dict):
    """JS return object; attribute and item access both work (`.spit` or `['spit']`)."""

    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError as e:
            raise AttributeError(k) from e


def _get(a: Any, key: str, default=None):
    if isinstance(a, dict):
        return a[key] if key in a else default
    return getattr(a, key, default)


def schedule(acts, rels) -> ScheduleResult:
    """CPM forward/backward pass. Port of `schedule` in 02-tools/core.js (needed for `base`)."""
    A, inc, out = {}, {}, {}
    for a in acts:
        i = _get(a, "id")
        A[i] = a
        inc[i], out[i] = [], []
    for r in rels or []:
        frm, to = _get(r, "from"), _get(r, "to")
        if frm in A and to in A:
            inc[to].append(r)
            out[frm].append(r)
    deg, order = {}, []
    for a in acts:
        deg[_get(a, "id")] = len(inc[_get(a, "id")])
    q = [_get(a, "id") for a in acts if deg[_get(a, "id")] == 0]
    while q:
        i = q.pop(0)
        order.append(i)
        for r in out[i]:
            to = _get(r, "to")
            deg[to] -= 1
            if deg[to] == 0:
                q.append(to)
    if len(order) < len(acts):
        seen = set(order)
        names = [_get(a, "code") or _get(a, "id") for a in acts if _get(a, "id") not in seen][:6]
        raise ValueError("Logic loop involving: " + ", ".join(str(n) for n in names))

    R: dict[str, Rec] = {}
    for i in order:
        a = A[i]
        x = R[i] = Rec(id=i, d=_get(a, "d"), done=bool(_get(a, "done")), prog=False, es=0, ef=0, drv=None)
        if _get(a, "done"):
            x.es, x.ef = _get(a, "es"), _get(a, "ef")
            continue
        if _get(a, "fixedEs", None) is not None:
            x.prog = True
            x.es = _get(a, "fixedEs")
            resume = _get(a, "resume", None)
            x.ef = max(resume if resume is not None else x.es, x.es) + _get(a, "d")
            continue
        es = _get(a, "minEs") or 0
        for r in inc[i]:
            p = R[_get(r, "from")]
            typ, lag = _get(r, "type") or "FS", _get(r, "lag") or 0
            d = _get(a, "d")
            if typ == "SS":
                v = p.es + lag
            elif typ == "FF":
                v = p.ef + lag - d
            elif typ == "SF":
                v = p.es + lag - d
            else:
                v = p.ef + lag
            if v > es or (v == es and x.drv is None and v >= (_get(a, "minEs") or 0)):
                es = v
                x.drv = _get(r, "from")
        x.es = es
        x.ef = es + _get(a, "d")

    fin = 0
    for i in order:
        if R[i].ef > fin:
            fin = R[i].ef
    for i in reversed(order):
        a, x = A[i], R[i]
        if x.done:
            x.ls, x.lf, x.tf, x.crit = x.es, x.ef, 0, False
            continue
        lf = fin
        for r in out[i]:
            y = R[_get(r, "to")]
            if y.done or y.prog:
                continue
            typ, lag = _get(r, "type") or "FS", _get(r, "lag") or 0
            d = _get(a, "d")
            if typ == "SS":
                v = y.ls - lag + d
            elif typ == "FF":
                v = y.lf - lag
            elif typ == "SF":
                v = y.lf - lag + d
            else:
                v = y.ls - lag
            if v < lf:
                lf = v
        x.lf = lf
        x.ls = lf - _get(a, "d")
        x.tf = lf - x.ef
        x.crit = x.tf <= 0
    last = None
    for i in order:
        if (not R[i].done) and R[i].ef == fin:
            last = i
    path = []
    c = last
    while c:
        path.insert(0, c)
        c = R[c].drv
    return ScheduleResult(R, order, fin, path)


def earned_schedule(acts, base, pct, D) -> ESResult:
    """Port of `earnedSchedule(acts, base, pct, D)` in 02-tools/core.js."""
    def w_of(a):
        return _get(a, "w") or 0

    by_cost = any((w_of(a) or 0) > 0 for a in acts)
    fin = base.fin
    w = []
    for a in acts:
        aid = _get(a, "id")
        d = _get(a, "d")
        k = (w_of(a) or 0) if by_cost else d
        p = ((pct or {}).get(aid) or 0) / 100
        w.append({"d": d, "k": k, "es": base.R[aid].es, "p": p})
    total = sum(a["k"] for a in w) or 1

    def pv(t):
        s = 0.0
        for a in w:
            if a["d"]:
                s += a["k"] * min(1, max(0, (t - a["es"]) / a["d"]))
        return s

    ev = sum(a["k"] * a["p"] for a in w)
    if ev >= pv(fin):
        es = fin
    else:
        t = 0
        while t < fin and pv(t + 1) < ev:
            t += 1
        lo, hi = pv(t), pv(t + 1)
        es = t + ((ev - lo) / (hi - lo) if hi > lo else 0)
    return ESResult(
        ev=ev,
        total=total,
        weighting="cost" if by_cost else "duration",
        plannedPct=100 * pv(D) / total,
        actualPct=100 * ev / total,
        es=es,
        at=D,
        spit=(es / D) if D > 0 else 1,
        svt=es - D,
    )


# JS names, so a line-for-line reading of 02-tools/test.js still works.
earnedSchedule = earned_schedule
