"""Procurement schedule: backward pass from need-by dates (calendar days, no holiday calendar).

latest_on_site = need_by - float; latest_dispatch = latest_on_site - delivery;
latest_fab_start = latest_dispatch - fabrication; order_by = latest_fab_start - submittal;
design_release_by = order_by - design. Dates use datetime.date plus integer offsets.

ASSUMPTION: calendar days; serial chain design -> order -> submittal -> fabrication -> delivery -> float.
ASSUMPTION: long-lead = chain of 84 calendar days or more (working rule from the spec, not a standard).
"""
from __future__ import annotations

from datetime import date, timedelta

LEGS = ("design_days", "submittal_days", "fabrication_days", "delivery_days", "float_days")
LONG_LEAD_DEFAULT = 84


def _d(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(v)


def _yes(v) -> bool:
    return v is True or str(v).strip().lower() in ("yes", "true", "y", "confirmed", "1")


def backward_pass(pkg: dict, as_of: date, long_lead_days: int = LONG_LEAD_DEFAULT) -> dict:
    need = _d(pkg["need_by"])
    legs = {k: int(pkg[k]) for k in LEGS}
    if any(v < 0 for v in legs.values()):
        raise ValueError(f"{pkg['package_id']}: lead times must not be negative")
    on_site = need - timedelta(days=legs["float_days"])
    dispatch = on_site - timedelta(days=legs["delivery_days"])
    fab = dispatch - timedelta(days=legs["fabrication_days"])
    order_by = fab - timedelta(days=legs["submittal_days"])
    design_by = order_by - timedelta(days=legs["design_days"])
    chain = sum(legs.values())
    # Identity check: design_release_by + all five legs = need_by
    assert design_by + timedelta(days=chain) == need, "identity check failed"
    return {
        "package_id": pkg["package_id"], "name": pkg["name"], "activity": pkg["activity"],
        "need_by": need, "legs": legs, "chain": chain, "long_lead": chain >= long_lead_days,
        "confirmed": _yes(pkg.get("leads_confirmed")),
        "latest_on_site": on_site, "latest_dispatch": dispatch, "latest_fab_start": fab,
        "order_by": order_by, "design_release_by": design_by,
        "order_by_overdue": order_by < as_of, "design_release_overdue": design_by < as_of,
        "overdue": order_by < as_of or design_by < as_of,
        "order_by_days_from_as_of": (order_by - as_of).days,   # negative = days overdue
        "design_days_from_as_of": (design_by - as_of).days,
    }


def schedule(data: dict) -> dict:
    as_of = _d(data["as_of"])
    ll = int(data.get("long_lead_days", LONG_LEAD_DEFAULT))
    rows = [backward_pass(p, as_of, ll) for p in data["packages"]]
    # look-ahead: overdue first (most overdue design release first), then order_by, then design_release_by.
    # ASSUMPTION: the spec text says "ordered by design-release-by and order-by", but its demo output
    # orders the non-overdue rows by order_by (DR-01 2027-01-03 before EL-01 2027-01-05, although EL-01's
    # design_release_by 2026-12-26 is earlier). The code follows the demo.
    rows.sort(key=lambda r: ((0, r["design_release_by"]) if r["overdue"] else (1, r["order_by"]),
                             r["design_release_by"], r["package_id"]))
    return {"as_of": as_of, "long_lead_days": ll, "rows": rows}


DATE_KEYS = ("latest_on_site", "latest_dispatch", "latest_fab_start", "order_by", "design_release_by")



def _has(d: dict, key: str) -> bool:
    return key in d and d[key] not in (None, "")


def _lead_times_assumed(pkg: dict, row: dict, block: list[str]) -> bool:
    """True when an unconfirmed package is still labelled assumed.

    An optional boolean `lead_times_assumed` on the pack line, or on the result row,
    wins when present. Only if the flag is absent does the check fall back to the
    report text ('Lead times: assumed').
    """
    if _has(pkg, "lead_times_assumed"):
        return _yes(pkg["lead_times_assumed"])
    if _has(row, "lead_times_assumed"):
        return _yes(row["lead_times_assumed"])
    return any("Lead times: assumed" in l for l in block)


def check_schedule(data: dict, res: dict, report: str) -> dict:
    """Code checks behind the spec's Check step (no figure changes):
    blank_dates: a computed date is missing; unlabelled: an unconfirmed package not labelled assumed
    (optional pack/row flag lead_times_assumed wins; otherwise the report block must say 'Lead times: assumed'); hand_edited: a package that carries stated_order_by / stated_design_release_by (a date
    typed into the pack) that differs from the date recomputed from its legs, so the change was edited, not re-run."""
    blanks = [{"package_id": r["package_id"], "date": k} for r in res["rows"] for k in DATE_KEYS if r.get(k) is None]
    ids = {r["package_id"] for r in res["rows"]}
    blocks, cur = {}, None
    for line in report.splitlines():
        head = line.split()[0] if line and not line.startswith(" ") else None
        if head in ids:
            cur = head
            blocks[cur] = []
        elif cur and line.startswith(" "):
            blocks[cur].append(line)
    by_pkg = {p["package_id"]: p for p in data.get("packages", [])}
    unlabelled = [r["package_id"] for r in res["rows"]
                  if not r["confirmed"] and not _lead_times_assumed(by_pkg.get(r["package_id"], {}), r, blocks.get(r["package_id"], []))]
    by_id = {r["package_id"]: r for r in res["rows"]}
    hand_edited = []
    for p in data["packages"]:
        r = by_id[p["package_id"]]
        for stated, key in (("stated_order_by", "order_by"), ("stated_design_release_by", "design_release_by")):
            if p.get(stated) not in (None, "") and _d(p[stated]) != r[key]:
                hand_edited.append({"package_id": p["package_id"], "field": key, "stated": _d(p[stated]), "recomputed": r[key]})
    return {"blank_dates": blanks, "unlabelled": unlabelled, "hand_edited": hand_edited,
            "ok": not (blanks or unlabelled or hand_edited)}


def _action(r: dict) -> str:
    parts = []
    if r["overdue"]:
        parts.append("recovery required; re-compute if float, route or need-by changes.")
    if not r["confirmed"]:
        parts.append(f"confirm the lead times before treating {r['order_by'].isoformat()} as a deadline.")
    if not parts:
        d, o = r["design_release_by"], r["order_by"]
        parts.append(f"confirm the design release in {d.strftime('%B')}; order by {o.day} {o.strftime('%B %Y')}.")
    return " ".join(parts)


def render(res: dict) -> str:
    out = [f"Procurement schedule — as of {res['as_of'].isoformat()} (Europe/Berlin)",
           "Rule: latest_on_site = need_by - float; latest_dispatch = latest_on_site - delivery;",
           "latest_fab_start = latest_dispatch - fabrication; order_by = latest_fab_start - submittal;",
           "design_release_by = order_by - design. Calendar days. No holiday calendar.",
           "Identity: design_release_by + all five legs = need_by, checked for every row.", ""]
    for r in res["rows"]:
        L = r["legs"]
        tags = f"chain {r['chain']}" + (", long-lead" if r["long_lead"] else "")
        out.append(f"{r['package_id']}  {r['name']}")
        out.append(f"  Activity / need-by: {r['activity']} / {r['need_by'].isoformat()}")
        out.append(f"  Legs (days): design {L['design_days']}, submittal {L['submittal_days']}, fabrication "
                   f"{L['fabrication_days']}, delivery {L['delivery_days']}, float {L['float_days']}  ({tags})")
        out.append("  Lead times: confirmed" if r["confirmed"] else "  Lead times: assumed (not confirmed) — dates are provisional")
        if r["design_release_overdue"]:
            dr_note = f"   OVERDUE ({-r['design_days_from_as_of']} calendar days before as-of)"
        else:
            dr_note = ""
        if r["order_by_overdue"]:
            ob_note = f"   OVERDUE ({-r['order_by_days_from_as_of']} calendar days before as-of)"
        else:
            ob_note = f"   ({r['order_by_days_from_as_of']} calendar days from as-of)"
        out.append(f"  design_release_by: {r['design_release_by'].isoformat()}{dr_note}")
        out.append(f"  order_by:          {r['order_by'].isoformat()}{ob_note}")
        out.append(f"  latest_fab_start:  {r['latest_fab_start'].isoformat()}")
        out.append(f"  latest_dispatch:   {r['latest_dispatch'].isoformat()}")
        out.append(f"  latest_on_site:    {r['latest_on_site'].isoformat()}")
        out.append(f"  Action for the lead: {_action(r)}")
        out.append("")
    bits = []
    for r in res["rows"]:
        if r["overdue"]:
            bits.append(f"{r['package_id']} (overdue)")
        else:
            bits.append(f"{r['package_id']} (order-by {r['order_by'].isoformat()}"
                        + ("" if r["confirmed"] else ", provisional") + ")")
    out.append("Look-ahead order: " + ", then ".join(bits) + ".")
    return "\n".join(out) + "\n"


def dates_in(text: str) -> set[str]:
    """ISO dates (YYYY-MM-DD) quoted in a text, for the check that a draft invents no date."""
    import re
    return set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text))
