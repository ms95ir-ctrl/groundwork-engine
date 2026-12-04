"""Code maths for the handover pack. Deterministic; no model call."""
from __future__ import annotations

import re
from datetime import date

CLOSED = {"closed", "answered"}


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def quote_in_document(quote, doc_text):
    q = _norm(quote)
    return bool(q) and q in _norm(doc_text)


def _d(s):
    return date.fromisoformat(s) if s else None


def dedupe(rows):
    seen, out = set(), []
    for r in rows:
        if r["id"] not in seen:
            seen.add(r["id"])
            out.append(r)
    return out


def _idkey(i):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(i))]


def build_pack(registers, as_of, expected_deliverables=(), package=None):
    """registers: {register_name: [row]} where row has id,title,status,issued,due,closed_on,owner,package.

    Returns dict with open_overdue, open_no_due, open_not_yet_due, recently_closed,
    not_found, counts.  Overdue = as_of minus due, only when as_of is after due.
    """
    asof = _d(as_of)
    open_overdue, open_no_due, open_not_due, closed = [], [], [], []
    for reg, rows in registers.items():
        for r in dedupe(rows):
            if package and r.get("package") != package:
                continue
            issued, due, cl = _d(r["issued"]), _d(r.get("due")), _d(r.get("closed_on"))
            base = {"id": r["id"], "register": reg, "title": r["title"], "status": r["status"],
                    "issued": r["issued"], "due": r.get("due"), "owner": r.get("owner")}
            if r["status"].lower() in CLOSED or cl:
                delta = (cl - due).days if (cl and due) else None
                closed.append({**base, "closed_on": r.get("closed_on"),
                               "register_date_supports_closure": bool(cl and cl <= asof),
                               "days_late": max(0, delta) if delta is not None else None,
                               "days_early": max(0, -delta) if delta is not None else None})
                continue
            row = {**base, "age_days": (asof - issued).days, "overdue_days": None}
            if due is None:
                open_no_due.append(row)
            elif asof > due:
                row["overdue_days"] = (asof - due).days
                open_overdue.append(row)
            else:
                open_not_due.append(row)
    open_overdue.sort(key=lambda r: (-r["overdue_days"], r["due"], _idkey(r["id"])))
    open_no_due.sort(key=lambda r: (-r["age_days"], _idkey(r["id"])))
    open_not_due.sort(key=lambda r: (r["due"], _idkey(r["id"])))
    closed.sort(key=lambda r: _idkey(r["id"]))
    not_found = [{"item": e["item"], "source": e["source"],
                  "result": f"not found in the file as of {as_of}"}
                 for e in expected_deliverables if not e.get("found_doc_id")]
    n_open = len(open_overdue) + len(open_no_due) + len(open_not_due)
    counts = {
        "open": n_open,
        "overdue": len(open_overdue),
        "no_due": len(open_no_due),
        "pending_decision_no_due": sum(1 for r in open_no_due if r["status"].lower() == "pending"),
        "not_found": len(not_found),
        "recently_closed": len(closed),
    }
    unsupported = [{"id": r["id"], "register": r["register"], "closed_on": r["closed_on"],
                    "reason": "no close date in the register" if not r["closed_on"] else "close date is after the as-of date"}
                   for r in closed if not r["register_date_supports_closure"]]
    return {"closure_unsupported": unsupported, "open_overdue": open_overdue, "open_no_due": open_no_due, "open_not_yet_due": open_not_due,
            "recently_closed": closed, "not_found": not_found, "counts": counts}


def verify_quotes(pack, quotes, documents):
    """Each open/closed row needs a quote that is an exact span of its OWN document.

    Returns (verified_quotes {id: quote}, failures [{id, reason}]).  A row without
    a verified source is reported as failure (-> 'not found'), never kept silently.
    """
    docs = {d["id"]: d["text"] for d in documents}
    ok, bad = {}, []
    for key in ("open_overdue", "open_no_due", "open_not_yet_due", "recently_closed"):
        for r in pack[key]:
            q, t = quotes.get(r["id"]), docs.get(r["id"])
            if t is None:
                bad.append({"id": r["id"], "reason": "no source document"})
            elif quote_in_document(q, t):
                ok[r["id"]] = q
            else:
                bad.append({"id": r["id"], "reason": f"cited text not in {r['id']}"})
    return ok, bad


def cover_line(c, package, as_of):
    return (f"Package {package}, as of {as_of}. Counts (code): {c['open']} open items, of which {c['overdue']} overdue; "
            f"{c['pending_decision_no_due']} pending decision with no due date; {c['not_found']} expected document not found; "
            f"{c['recently_closed']} recently closed.")


def foreign_numbers(text, allowed):
    """Digit groups in drafted text that are not in the code result `allowed`."""
    import json
    have = set(re.findall(r"\d+", json.dumps(allowed, default=str, ensure_ascii=False)))
    return sorted({n for n in re.findall(r"\d+", text or "") if n not in have})
