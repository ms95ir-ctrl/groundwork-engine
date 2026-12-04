"""Minimal working-day CPM for the planner department (Mon-Fri, no holidays).

Our own calculation, written for the engine as a Python port of the Programme seat's
demo calculator. It is NOT verified against Oracle Primavera P6.
(Platform's port of the earlier JS tools (cpm.js) may replace this later; see the tool YAMLs.)

Conventions (stated in the specs):
- Duration D occupies D inclusive working-day slots (start = first slot, finish = last slot).
- A zero-duration milestone occupies one slot; after an FS predecessor it sits on that
  predecessor's finish day.
- FS lag 0: successor may start the next working day after the predecessor finishes.
- Remaining work of an in-progress activity starts on the first workday on/after data date + 1.
- Total float = latest-finish slot minus early-finish slot; critical if tf <= 0.
All dates inside are datetime.date; slots are integer working-day indexes.
"""
from __future__ import annotations

from datetime import date, timedelta

DISCLAIMER = ("The scheduling code is our own working-day calculation and is not verified "
              "against P6. Its dates are not a P6 report.")

_ANCHOR = date(1970, 1, 5)  # a Monday, slot 0
_NEG = date(1, 1, 2)        # "minus infinity"
_DAY = timedelta(days=1)


def iso(d: date) -> str:
    return d.isoformat()


def parse_iso(s: str) -> date:
    return date.fromisoformat(s[:10])


def is_work(d: date) -> bool:
    return d.weekday() < 5


def nxt(d: date) -> date:
    while not is_work(d):
        d += _DAY
    return d


def prv(d: date) -> date:
    while not is_work(d):
        d -= _DAY
    return d


def slot_of(d: date) -> int:
    d = nxt(d)
    n = (d - _ANCHOR).days
    return (n // 7) * 5 + n % 7


def date_of(slot: int) -> date:
    return _ANCHOR + timedelta(days=(slot // 5) * 7 + slot % 5)


def wd_slip(a: date, b: date) -> int:
    return slot_of(b) - slot_of(a)


def _req(typ: str, lag: int, p_s: date, p_f: date) -> date:
    if typ == "FS":
        b = nxt(p_f + _DAY)
        return date_of(slot_of(b) + lag) if lag else b
    if typ in ("SS", "SF"):
        return date_of(slot_of(nxt(p_s)) + lag) if lag else p_s
    if typ == "FF":
        b = nxt(p_f + _DAY)
        sh = date_of(slot_of(b) + lag) if lag else b
        return sh - _DAY
    raise ValueError("bad relationship type " + typ)


def _is_ms(a: dict) -> bool:
    return a.get("kind") == "ms" or a["dur"] == 0


def run(acts: list[dict], rels: list[dict], plan_start: str, data_date: str | None = None,
        must_finish: str | None = None) -> dict:
    """acts: id, name, dur, status ('ns'|'ip'|'cp'), rem, as, af, kind, cstr {k, d}.
    rels: from, to, type, lag. Constraint kinds: SA/SO start-on-or-after, MS must-start-on,
    FA/FO finish-on-or-after, MF must-finish-on, FB finish-no-later-than, SB start-no-later-than.
    """
    by = {a["id"]: a for a in acts}
    preds = {a["id"]: [] for a in acts}
    succs = {a["id"]: [] for a in acts}
    for r in rels:
        if r["from"] not in by or r["to"] not in by:
            raise ValueError(f"unknown end {r['from']} {r['to']}")
        preds[r["to"]].append(r)
        succs[r["from"]].append(r)
    ps = parse_iso(plan_start)
    dd = parse_iso(data_date) if data_date else None
    dd_next = dd + _DAY if dd else None
    lb_ns = max(ps, nxt(dd_next)) if dd else ps

    deg = {a["id"]: 0 for a in acts}
    for r in rels:
        deg[r["to"]] += 1
    q = [a["id"] for a in acts if deg[a["id"]] == 0]
    order: list[str] = []
    while q:
        i = q.pop(0)
        order.append(i)
        for r in succs[i]:
            deg[r["to"]] -= 1
            if deg[r["to"]] == 0:
                q.append(r["to"])
    if len(order) < len(acts):
        return {"error": "loop_in_logic", "loop": [a["id"] for a in acts if a["id"] not in order]}

    R: dict[str, dict] = {}
    for i in order:
        a = by[i]
        status = a.get("status", "ns")
        ms = _is_ms(a)
        ln = 1 if ms else (a["rem"] if status == "ip" else a["dur"])
        cs = a.get("cstr")
        if status == "cp":
            R[i] = dict(es=parse_iso(a["as"]), ef=parse_iso(a["af"]), drv=None, L=1, status=status)
            continue
        if status == "ip":
            r0, fr, drv = nxt(dd_next), _NEG, None
            for r in preds[i]:
                p = R[r["from"]]
                if r["type"] == "FS":
                    v = _req("FS", r.get("lag", 0), p["es"], p["ef"])
                    if v > r0:
                        r0, drv = v, r["from"]
                elif r["type"] == "FF":
                    v = _req("FF", r.get("lag", 0), p["es"], p["ef"])
                    if v > fr:
                        fr, drv = v, r["from"]
            r0 = nxt(r0)
            f = date_of(slot_of(r0) + ln - 1)
            if fr > f:
                f = nxt(fr)
            R[i] = dict(es=parse_iso(a["as"]), ef=f, drv=drv, L=ln, status=status)
            continue
        if ms and a.get("finMs", True):
            cand, drv = _NEG, None
            for r in preds[i]:
                p = R[r["from"]]
                v = _req(r["type"], r.get("lag", 0), p["es"], p["ef"])
                if r["type"] == "FS":
                    v = p["ef"]
                if v > cand:
                    cand, drv = v, r["from"]
            lb = nxt(lb_ns)
            f0 = nxt(cand) if cand > _NEG else lb
            if f0 < lb:
                f0 = lb
            if cs and cs.get("d"):
                cd = parse_iso(cs["d"])
                if cs["k"] in ("MS", "MF"):
                    f0 = nxt(cd)
                elif cs["k"] in ("SA", "SO", "FA", "FO"):
                    f0 = max(f0, nxt(cd))
            R[i] = dict(es=f0, ef=f0, drv=drv, L=1, status=status)
            continue
        sr, fr, drv = lb_ns, _NEG, None
        for r in preds[i]:
            p = R[r["from"]]
            v = _req(r["type"], r.get("lag", 0), p["es"], p["ef"])
            if r["type"] in ("FS", "SS"):
                if v > sr:
                    sr, drv = v, r["from"]
            elif v > fr:
                fr, drv = v, r["from"]
        if cs and cs.get("d"):
            cd = parse_iso(cs["d"])
            if cs["k"] in ("SA", "SO"):
                sr = max(sr, cd)
            elif cs["k"] == "MS":
                sr = cd
        s0 = nxt(sr)
        f0 = date_of(slot_of(s0) + ln - 1)
        if fr > _NEG:
            ff0 = nxt(fr)
            if ff0 > f0:
                f0 = ff0
                s0 = date_of(slot_of(f0) - (ln - 1))
        if cs and cs.get("d"):
            cd = parse_iso(cs["d"])
            if cs["k"] in ("FA", "FO"):
                if f0 < cd:
                    f0 = nxt(cd)
                    s0 = date_of(slot_of(f0) - (ln - 1))
            elif cs["k"] == "MF":
                f0 = nxt(cd)
                s0 = date_of(slot_of(f0) - (ln - 1))
        R[i] = dict(es=s0, ef=f0, drv=drv, L=ln, status=status)

    fin = max(R[a["id"]]["ef"] for a in acts)
    start = min(R[a["id"]]["es"] for a in acts)
    deadline = fin
    if must_finish:
        deadline = parse_iso(must_finish)
    else:
        for a in acts:
            cs = a.get("cstr")
            if cs and cs["k"] in ("FB", "MF") and cs.get("d"):
                deadline = max(deadline, parse_iso(cs["d"]))

    fin_slot = slot_of(fin)
    for i in reversed(order):
        a = by[i]
        x = R[i]
        if x["status"] == "cp":
            x.update(ls=x["es"], lf=x["ef"], tf=0, ff=0, crit=False)
            continue
        lf_slot = slot_of(prv(deadline))
        ff_slot = None
        for r in succs[i]:
            y = R[r["to"]]
            if y["status"] == "cp":
                continue
            sc = by[r["to"]]
            succ_fin_ms = _is_ms(sc) and sc.get("finMs", True)

            def ok(k, bound_s, bound_f, r=r, x=x, succ_fin_ms=succ_fin_ms):
                f_d = date_of(k)
                s_d = x["es"] if x["status"] == "ip" else date_of(k - x["L"] + 1)
                if succ_fin_ms and r["type"] == "FS":
                    return f_d <= bound_f
                rq = _req(r["type"], r.get("lag", 0), s_d, f_d)
                return rq <= (bound_s if r["type"] in ("FS", "SS") else bound_f)

            def search(bs, bf):
                lo, hi, best = 0, fin_slot + 400, 0
                while lo <= hi:
                    mid = (lo + hi) >> 1
                    if ok(mid, bs, bf):
                        best, lo = mid, mid + 1
                    else:
                        hi = mid - 1
                return best

            lf_slot = min(lf_slot, search(y["ls"], y["lf"]))
            be = search(y["es"], y["ef"])
            ff_slot = be if ff_slot is None else min(ff_slot, be)
        cs = a.get("cstr")
        if cs and cs.get("d"):
            ck = slot_of(prv(parse_iso(cs["d"])))
            if cs["k"] in ("FB", "MF", "FO"):
                lf_slot = min(lf_slot, ck)
            elif cs["k"] in ("SB", "MS", "SO"):
                lf_slot = min(lf_slot, ck + x["L"] - 1)
        x["lf"] = date_of(lf_slot)
        x["ls"] = date_of(lf_slot - x["L"] + 1)
        ef_slot = slot_of(x["ef"])
        x["tf"] = lf_slot - ef_slot
        x["ff"] = x["tf"] if ff_slot is None else max(0, min(ff_slot - ef_slot, x["tf"] if x["tf"] >= 0 else 0))
        x["crit"] = x["tf"] <= 0

    last = None
    for i in order:
        if R[i]["ef"] == fin:
            last = i
    path, c, g = [], last, 0
    while c and g < 1000:
        path.insert(0, c)
        c = R[c]["drv"]
        g += 1
    return dict(R=R, order=order, fin=fin, start=start, path=path, deadline=deadline)
