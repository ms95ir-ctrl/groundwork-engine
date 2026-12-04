"""Code maths for the decision trail. Deterministic; no model call."""
from __future__ import annotations

import re
from datetime import date

CLASSES = {
    "proposal": "Proposal",
    "question": "Question",
    "in_principle": "In-principle agreement, qualified",
    "qualification": "Qualification / request",
    "submittal_accepted": "Submittal accepted",
    "statement_of_intent": "Statement of intent, not an instruction",
    "confirmation": "Confirmation",
    "instruction": "Instruction",
}
EXPECTED_CLASSES = {"instruction": "Written instruction"}


def _norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def quote_in_document(quote, doc_text):
    q = _norm(quote)
    return bool(q) and q in _norm(doc_text)


def build_trail(documents, classification, as_of):
    """Chronological trail with ages, verified quotes, counts and not-found rows.

    classification: [{id, class, quote}] from the agent's draft (validated here).
    A row with an unknown class, unknown document or failed quote is flagged
    in `failed`, not rewritten, and not placed on the trail.
    """
    asof = date.fromisoformat(as_of)
    docs = {}
    for d in documents:            # dedupe by id, first wins
        docs.setdefault(d["id"], d)
    rows, failed, seen = [], [], set()
    for c in classification:
        d = docs.get(c["id"])
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        if d is None:
            failed.append({"id": c["id"], "reason": "unknown document"}); continue
        if c["class"] not in CLASSES:
            failed.append({"id": c["id"], "reason": f"unknown class {c['class']}"}); continue
        if not quote_in_document(c["quote"], d["text"]):
            failed.append({"id": c["id"], "reason": f"cited text not in {c['id']}"}); continue
        rows.append({"date": d["date"], "age_days": (asof - date.fromisoformat(d["date"])).days,
                     "class": c["class"], "class_label": CLASSES[c["class"]],
                     "id": c["id"], "quote": c["quote"]})
    rows.sort(key=lambda r: (r["date"], r["id"]))
    present = {r["class"] for r in rows}
    not_found = [{"class": k, "label": lbl,
                  "result": "not found"} for k, lbl in EXPECTED_CLASSES.items() if k not in present]
    n = lambda k: sum(1 for r in rows if r["class"] == k)
    counts = {"documents": len(rows), "in_principle": n("in_principle"),
              "accepted_ms": n("submittal_accepted"), "instructions": n("instruction"),
              "statements_of_intent": n("statement_of_intent"), "not_found": len(not_found)}
    kinds = {d.get("kind") for d in docs.values()}
    missing_sources = [lbl for lbl, ok in (("instruction", "instruction" in present or "instruction" in kinds),
                                           ("minutes", "minutes" in kinds),
                                           ("mail", bool(kinds & {"email", "mail", "letter"}))) if not ok]
    age = lambda k: next((r["age_days"] for r in rows if r["class"] == k), None)
    return {"rows": rows, "not_found": not_found, "failed": failed, "counts": counts,
            "missing_sources": missing_sources,
            "days_since_in_principle": age("in_principle"),
            "days_since_ms_accepted": age("submittal_accepted"),
            "contradiction": bool(counts["statements_of_intent"] and counts["in_principle"]
                                  and not counts["instructions"])}


def counts_line(t):
    c = t["counts"]
    return (f"Counts (code): {c['documents']} documents on the trail, {c['in_principle']} in-principle agreement, "
            f"{c['accepted_ms']} accepted method statement, {c['instructions']} written instructions, "
            f"{c['statements_of_intent']} statement of intent. Days since the in-principle agreement: "
            f"{t['days_since_in_principle']}. Days since the method statement was accepted: {t['days_since_ms_accepted']}.")


def foreign_numbers(text, allowed):
    """Digit groups in drafted text that are not in the code result `allowed`."""
    import json
    have = set(re.findall(r"\d+", json.dumps(allowed, default=str, ensure_ascii=False)))
    return sorted({n for n in re.findall(r"\d+", text or "") if n not in have})
