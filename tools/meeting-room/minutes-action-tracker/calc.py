"""Code maths for the minutes action tracker. Deterministic; no model call.

Every number and date in the tool's output comes from here.
"""
from __future__ import annotations

import re
from datetime import date

ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_due(text):
    """YYYY-MM-DD -> date, anything else ('asap', 'next Friday', ...) -> None.

    A None due date means 'due date not found': no overdue figure is invented.
    """
    if text is None:
        return None
    t = str(text).strip()
    if not ISO.match(t):
        return None
    try:
        return date.fromisoformat(t)
    except ValueError:
        return None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def quote_in_document(quote: str, doc_text: str) -> bool:
    """Exact span of THIS document (whitespace-normalised, case-sensitive).

    Bound to the one cited document; no joined haystack; no minimum-length skip.
    """
    q = _norm(quote or "")
    return bool(q) and q in _norm(doc_text or "")


def check_cited_text(actions, matches, minutes, documents):
    """Verify action quotes against the minutes and evidence quotes against the cited doc.

    Returns dict(actions=[verified], matches={action_id: match}, dropped=[{...}]).
    Failed items are dropped and listed, never silently kept.
    """
    docs = {d["id"]: d for d in documents}
    dropped, ok_actions, ok_matches = [], [], {}
    for a in actions:
        if quote_in_document(a.get("quote", ""), minutes["text"]):
            ok_actions.append(a)
        else:
            dropped.append({"kind": "action", "id": a.get("id"), "reason": "cited text not in minutes"})
    ok_ids = {a["id"] for a in ok_actions}
    for m in matches:
        aid = m.get("action_id")
        d = docs.get(m.get("doc_id"))
        if aid not in ok_ids:
            dropped.append({"kind": "match", "id": aid, "reason": "action not verified"})
        elif d is None:
            dropped.append({"kind": "match", "id": aid, "reason": f"unknown document {m.get('doc_id')}"})
        elif not quote_in_document(m.get("quote", ""), d["text"]):
            dropped.append({"kind": "match", "id": aid, "reason": f"cited text not in {d['id']}"})
        else:
            ok_matches[aid] = {**m, "date": d["date"]}
    return {"actions": ok_actions, "matches": ok_matches, "dropped": dropped}


def _days(later: date, earlier: date) -> int:
    return (later - earlier).days


def compute_rows(actions, matches, as_of: str, decisions=None):
    """Build the tracker rows.

    actions: [{id, owner, due (text), quote}]
    matches: {action_id: {doc_id, date, quote, completes: bool}}  (candidate evidence)
    decisions: {action_id: 'confirm'|'reject'}  (chair; missing = awaiting)
    A match with completes=False (e.g. open register row) is NOT candidate evidence.
    """
    decisions = decisions or {}
    asof = date.fromisoformat(as_of)
    rows = []
    for a in actions:
        due = parse_due(a.get("due"))
        m = matches.get(a["id"])
        cand = m if (m and m.get("completes", True)) else None
        row = {"id": a["id"], "owner": a["owner"], "due": due.isoformat() if due else None,
               "quote": a["quote"], "evidence_doc": m["doc_id"] if m else None,
               "evidence_date": m["date"] if m else None,
               "evidence_quote": m["quote"] if m else None,
               "days_vs_due": None, "days_vs_due_text": None,
               "overdue_days": None}
        if due is None:
            row["status"] = "Open \u2014 due date not found"
            row["overdue_days"] = None
        elif cand:
            delta = _days(date.fromisoformat(cand["date"]), due)
            row["days_vs_due"] = delta
            row["days_vs_due_text"] = ("on the due date" if delta == 0 else
                                       f"{abs(delta)} day{'s' if abs(delta) != 1 else ''} {'late' if delta > 0 else 'early'}")
            dec = decisions.get(a["id"])
            if dec == "confirm":
                row["status"] = "Closed late" if delta > 0 else "Closed"
            elif dec == "reject":
                row["status"] = "Open \u2014 match rejected by chair"
                row["overdue_days"] = max(0, _days(asof, due)) if asof > due else 0
            else:
                row["status"] = "Candidate \u2014 awaiting chair"
        else:
            row["status"] = "Open \u2014 evidence not found"
            row["overdue_days"] = _days(asof, due) if asof > due else 0
        rows.append(row)
    # sort: overdue first (largest overdue first), then due date, then id
    rows.sort(key=lambda r: (-(r["overdue_days"] or 0) if r["overdue_days"] else 1,
                             r["due"] or "9999-99-99", _idkey(r["id"])))
    return rows


def _idkey(i):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(i))]


def counts(rows):
    closed = [r for r in rows if r["status"].startswith("Closed")]
    cand = [r for r in rows if r["status"].startswith("Candidate")]
    open_ = [r for r in rows if r["status"].startswith("Open")]
    overdue = [r for r in open_ if r["overdue_days"]]
    return {
        "extracted": len(rows),
        "candidates": len(cand),
        "candidates_early": sum(1 for r in cand if r["days_vs_due"] < 0),
        "candidates_late": sum(1 for r in cand if r["days_vs_due"] > 0),
        "open": len(open_),
        "open_overdue": len(overdue),
        "open_evidence_not_found": sum(1 for r in open_ if r["status"] == "Open \u2014 evidence not found"),
        "closed": len(closed),
        "closed_late": sum(1 for r in closed if r["status"] == "Closed late"),
        "overdue_days": [r["overdue_days"] for r in sorted(overdue, key=lambda r: -r["overdue_days"])],
    }


def count_line(c, meeting_id, meeting_date, as_of):
    """The count line the chair sees; every number is from `counts`."""
    parts = [f"{c['extracted']} actions extracted"]
    if c["candidates"]:
        parts.append(f"{c['candidates']} with candidate evidence ({c['candidates_early']} early, {c['candidates_late']} late)")
    if c["closed"]:
        parts.append(f"{c['closed']} closed ({c['closed_late']} late)")
    else:
        parts.append("0 closed (the chair has not confirmed yet)" if c["candidates"] else "0 closed")
    if c["open_overdue"]:
        parts.append(f"{c['open_overdue']} open and overdue ({', '.join(str(d) for d in c['overdue_days'])} days)")
    return f"Meeting {meeting_id} ({meeting_date}). Tracked as of {as_of}. Counts (code): " + "; ".join(parts) + "."


def foreign_numbers(text: str, allowed) -> list[str]:
    """Digit groups in a drafted text that do not appear in the code result `allowed`.

    The agent may only quote figures and dates it was given. Empty list = clean.
    """
    import json
    have = set(re.findall(r"\d+", json.dumps(allowed, default=str, ensure_ascii=False)))
    return sorted({n for n in re.findall(r"\d+", text or "") if n not in have})


def agenda_rows(rows):
    """Open actions for the next agenda, built by code: owner, due date, overdue days."""
    return [{"id": r["id"], "owner": r["owner"], "due": r["due"], "overdue_days": r["overdue_days"],
             "status": r["status"], "quote": r["quote"]}
            for r in rows if r["status"].startswith("Open")]
