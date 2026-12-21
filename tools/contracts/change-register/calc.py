"""Change register: deterministic maths. No model calls.

amount = quantity x rate; duration_wd = quantity / productivity; totals sum calculated rows only.
Dates here are labels from sources; no date is computed in this tool.
"""
from __future__ import annotations

import csv
import io
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from fractions import Fraction

CALCULATOR_VERSION = "change-register-lab-0.1"
ROUNDING = "half-up to 2 decimals (ASSUMPTION, see catalog YAML)"
NC = "not calculated"
DISCLAIMER = ("Aid for the commercial manager. It is not a legal determination, not an agreement of a change, "
              "not a notice. Figures come from code; no row is agreed, notified or claimed.")
EXAMPLE_LABEL = ("Example dates: all dates and figures are synthetic example values from the fictional "
                 "demo project (WB-CUL-01).")
STATUSES = ("potential", "logged", "estimate_incomplete", "estimate_ready", "pending_decision",
            "pursue", "do_not_pursue", "superseded")


def _q2(d: Decimal) -> Decimal:
    from decimal import ROUND_HALF_UP
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _money(d: Decimal) -> str:
    return f"{_q2(d):,.2f}"


def _dec(s):
    if s is None or str(s).strip() == "":
        return None
    try:
        v = Decimal(str(s).strip())
    except InvalidOperation:
        return None
    return v


def parse_csv(text: str) -> list[dict]:
    return [dict(r) for r in csv.DictReader(io.StringIO(text.strip()))]


def load_rates(text: str) -> dict:
    return {r["item_code"]: {"unit": r["unit"], "rate": _dec(r["rate_eur"])} for r in parse_csv(text)}


def load_productivity(text: str) -> dict:
    return {r["item_code"]: {"unit": r["unit"], "per_day": _dec(r["units_per_working_day"])} for r in parse_csv(text)}


def _fmt_qty(q: Decimal) -> str:
    return format(q.normalize(), "f")


def calculate_row(c: dict, rates: dict, prod: dict) -> dict:
    qty = _dec(c.get("quantity"))
    unit = c.get("unit")
    item = c.get("item_code")
    rate = rates.get(item) if item else None
    pr = prod.get(item) if item else None
    row = {
        "change_id": c["change_id"], "description": c["description"], "sources": c["sources"],
        "clause_label": c.get("clause_label", ""),
        "quantity": None if qty is None else f"{_fmt_qty(qty)} {unit}",
        "rate": None, "amount_eur": None, "duration_wd": None,
        "amount_reason": None, "duration_reason": None, "unit_mismatch": False,
    }
    # amount
    if qty is None and rate is None:
        row["amount_reason"] = "no quantity and no rate"
    elif qty is None:
        row["amount_reason"] = "no quantity"
    elif rate is None or rate["rate"] is None:
        row["amount_reason"] = "no rate"
    elif rate["unit"] != unit:
        row["amount_reason"] = f"unit mismatch (quantity in {unit}, rate per {rate['unit']})"
        row["unit_mismatch"] = True
    else:
        row["rate"] = f"{_money(rate['rate'])} /{rate['unit']}"
        row["amount_eur"] = _money(qty * rate["rate"])
        row["_amount"] = qty * rate["rate"]
    # duration
    if pr is None or pr["per_day"] is None or pr["per_day"] == 0:
        row["duration_reason"] = "no productivity input"
    elif qty is None:
        row["duration_reason"] = "no quantity"
    elif pr["unit"] != unit:
        row["duration_reason"] = f"unit mismatch (quantity in {unit}, productivity per {pr['unit']})"
        row["unit_mismatch"] = True
    else:
        row["duration_wd"] = f"{_q2(qty / pr['per_day'])}"
        row["_duration"] = qty / pr["per_day"]
    row["status"] = "estimate_ready" if row["amount_eur"] and row["duration_wd"] else "estimate_incomplete"
    return row


def calculate_register(candidates: list[dict], rates_csv: str, productivity_csv: str,
                       source_dates: dict | None = None, register: list | None = None) -> dict:
    rates, prod = load_rates(rates_csv), load_productivity(productivity_csv)
    candidates = repair_candidates(candidates, source_dates=source_dates, rates=rates, register=register)
    rows = [calculate_row(c, rates, prod) for c in candidates]
    total = sum((r["_amount"] for r in rows if r["amount_eur"]), Decimal("0"))
    workings = []
    for r, c in zip(rows, candidates):
        if r["amount_eur"]:
            workings.append(f"{r['change_id']} amount: {r['quantity'].split()[0]} × {r['rate'].split()[0]} = {r['amount_eur']} EUR."
                            + (f" Duration: {r['quantity'].split()[0]} ÷ {_per_day(prod, c)} = {r['duration_wd']} working days." if r["duration_wd"] else ""))
        # not-calculated reasons are shown in the table cells (spec Exact output has no extra workings line)
    calculated_ids = [r["change_id"] for r in rows if r["amount_eur"]]
    workings.append(f"Calculated register total (only {' and '.join(calculated_ids)}): "
                    + " + ".join(r["amount_eur"] for r in rows if r["amount_eur"]) + f" = {_money(total)} EUR.")
    excl = [r["change_id"] for r in rows if not r["amount_eur"]]
    if excl:
        workings.append(f"{' and '.join(excl)} {'is' if len(excl) == 1 else 'are'} excluded from the total.")
    clean = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    return {"calculator_version": CALCULATOR_VERSION, "rounding": ROUNDING, "rows": clean,
            "total_eur": _money(total), "total_rows": calculated_ids, "workings": workings,
            "disclaimer": DISCLAIMER}


def _per_day(prod, candidate: dict, r=None):
    """Productivity for this row's own item (join by the paired candidate, never by a shared change_id)."""
    item = candidate.get("item_code")
    return _fmt_qty(prod[item]["per_day"])


def check_register(result: dict, candidates: list[dict], rates_csv: str, productivity_csv: str) -> dict:
    """Independent replay with exact fractions, then structural checks."""
    rates, prod = load_rates(rates_csv), load_productivity(productivity_csv)
    mismatches, replay_ok = [], True
    for r, c in zip(result["rows"], candidates):
        if r["amount_eur"]:
            exp = Fraction(str(c["quantity"])) * Fraction(str(rates[c["item_code"]]["rate"]))
            got = Fraction(r["amount_eur"].replace(",", ""))
            if abs(exp - got) > Fraction(1, 200):
                replay_ok = False
                mismatches.append(f"{r['change_id']} amount replay differs")
        if r["duration_wd"]:
            exp = Fraction(str(c["quantity"])) / Fraction(str(prod[c["item_code"]]["per_day"]))
            if abs(exp - Fraction(r["duration_wd"])) > Fraction(1, 200):
                replay_ok = False
                mismatches.append(f"{r['change_id']} duration replay differs")
    tot = sum((Fraction(r["amount_eur"].replace(",", "")) for r in result["rows"] if r["amount_eur"]), Fraction(0))
    total_ok = tot == Fraction(result["total_eur"].replace(",", ""))
    seen, dups = {}, []
    for r in result["rows"]:
        for s in r["sources"]:
            if s["id"] in seen and seen[s["id"]] != r["change_id"]:
                dups.append(f"source {s['id']} on {seen[s['id']]} and {r['change_id']}")
            seen.setdefault(s["id"], r["change_id"])
    return {
        "arithmetic_replay_matches": replay_ok and total_ok,
        "replay_differences": mismatches,
        "unit_mismatches": [r["change_id"] for r in result["rows"] if r["unit_mismatch"]],
        "duplicate_sources": dups,
        "rows_not_calculated": [r["change_id"] for r in result["rows"] if not r["amount_eur"]],
        "calculator_version": result["calculator_version"],
    }


def render_register(result: dict, desk_date: str, tz: str, example_dates: bool = True) -> str:
    L = [f"Register extract at desk date {desk_date} ({tz}):", "", DISCLAIMER]
    if example_dates:
        L.append(EXAMPLE_LABEL)
    L += [f"Calculator `{result['calculator_version']}`.", "", "| Change id | Description | Sources | Qty | Rate (EUR) | Amount (EUR) | Duration (wd) | Status |",
          "| --- | --- | --- | --- | --- | --- | ---: | --- |"]
    for r in result["rows"]:
        src = "; ".join(f"{s['id']}{(' ' + s['ref']) if s.get('ref') else ''} ({s['date']})" for s in r["sources"])
        L.append("| " + " | ".join([
            r["change_id"], r["description"], src, r["quantity"] or "not in source",
            r["rate"] or "no rate",
            r["amount_eur"] or f"{NC} — {r['amount_reason']}",
            r["duration_wd"] or f"{NC} — {r['duration_reason']}", r["status"]]) + " |")
    L += ["", "Coded workings (locked in the output):"] + [f"- {w}" for w in result["workings"]]
    L.append("\nThe commercial manager has not yet decided. The output does not mark any row as agreed, notified or claimed.")
    return "\n".join(L)


def estimate_sheet(row: dict, desk_date: str) -> str:
    return (f"Estimate sheet {row['change_id']} (first estimate, not a quotation) — desk date {desk_date}\n"
            f"{row['description']}\nSources: " + ", ".join(s["id"] for s in row["sources"]) + "\n"
            f"Quantity {row['quantity']} × rate {row['rate']} = {row['amount_eur']} EUR; duration {row['duration_wd']} working days.\n"
            + DISCLAIMER)


# ---- findings rules (5 Dec, brief F): computed in code from the register data, no model, no legal determination ----
AGED_DAYS = 28  # ASSUMPTION: lab review threshold in calendar days, not a contractual period
RULES = {  # code -> (severity, title); mirrored in catalog/contracts/change-register.yaml findings_rules (a test keeps them equal)
    "CR-NO-INSTRUCTION": ("medium", "Change has no instruction on file"),
    "CR-NO-CLAUSE": ("low", "Change has no contract clause reference"),
    "CR-DUPLICATE-ENTRY": ("medium", "Possible duplicate change entry"),
    "CR-AGED-UNDECIDED": ("medium", f"Change logged more than {AGED_DAYS} days before the desk date"),
    "CR-SOURCE-AFTER-DESK": ("high", "Change source is dated after the desk date"),
    "CR-SOURCE-DATE-INVALID": ("low", "Change source date is missing or not a valid date"),
    "CR-QUANTITY-NOT-POSITIVE": ("medium", "Change quantity is zero or negative"),
}


def _iso(s):
    try:
        return date.fromisoformat(str(s).strip())
    except (ValueError, TypeError):
        return None


def source_kind(text: str | None) -> str:
    """instruction / minutes / letter / unknown, from the first three lines of the source text (code, not the model).
    ASSUMPTION: the header names what the document is ('Instruction ENG-012', 'Progress meeting 14', 'letter C-044')."""
    head = " ".join((text or "").splitlines()[:3]).lower()
    if re.search(r"\binstruction\b", head):
        return "instruction"
    if re.search(r"\b(minutes|meeting)\b", head):
        return "minutes"
    if re.search(r"\bletter\b", head):
        return "letter"
    return "unknown"


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").strip().lower())


def _hit(code: str, detail: str, ids: list[str]) -> dict:
    sev, title = RULES[code]
    return {"code": code, "severity": sev, "title": title, "detail": detail, "ids": ids}


def rule_findings(candidates: list[dict], source_texts: dict, desk_date: str) -> list[dict]:
    """One hit per rule that fires, listing the change ids. Every figure and date in a detail is computed here."""
    desk = _iso(desk_date)
    hits, rows = [], list(candidates)
    ids = lambda xs: [c["change_id"] for c in xs]
    no_instr = [c for c in rows if "instruction" not in [source_kind(source_texts.get(s["id"])) for s in c.get("sources", [])]]
    if no_instr:
        hits.append(_hit("CR-NO-INSTRUCTION", ", ".join(ids(no_instr)) + ": no source is an instruction (only minutes, letters or "
                         "sources not provided). An instruction is not on file. This is a check aid, not a view on entitlement.", ids(no_instr)))
    no_clause = [c for c in rows if not str(c.get("clause_label") or "").strip()]
    if no_clause:
        hits.append(_hit("CR-NO-CLAUSE", ", ".join(ids(no_clause)) + ": no clause is written in the source, so none is shown. "
                         "Code does not guess a clause.", ids(no_clause)))
    pairs = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            same_desc = _norm(a.get("description")) and _norm(a.get("description")) == _norm(b.get("description"))
            key = lambda c: (c.get("item_code"), str(c.get("quantity") or "").strip(), c.get("unit"))
            same_item = key(a)[0] and key(a)[1] and key(a) == key(b)
            if same_desc or same_item:
                pairs.append((a["change_id"], b["change_id"], "same description" if same_desc else "same item, quantity and unit"))
    if pairs:
        hits.append(_hit("CR-DUPLICATE-ENTRY", "; ".join(f"{x} and {y} ({why})" for x, y, why in pairs) + ". Check before both are priced.",
                         sorted({i for x, y, _ in pairs for i in (x, y)})))
    aged, after, bad_date = [], [], []
    for c in rows:
        ds = [_iso(s.get("date")) for s in c.get("sources", [])]
        if not ds or any(d is None for d in ds):
            bad_date.append(c)
            continue
        first = min(ds)
        if desk and first > desk:
            after.append((c, first))
        elif desk and (desk - first).days > AGED_DAYS:
            aged.append((c, first, (desk - first).days))
    if aged:
        hits.append(_hit("CR-AGED-UNDECIDED", "; ".join(f"{c['change_id']}: {n} days since {d}" for c, d, n in aged)
                         + f" (desk date {desk_date}). No pursue / do-not-pursue decision is recorded by this tool.", ids([c for c, _, _ in aged])))
    if after:
        hits.append(_hit("CR-SOURCE-AFTER-DESK", "; ".join(f"{c['change_id']}: source dated {d}" for c, d in after)
                         + f", after the desk date {desk_date}. Check the date or the desk date.", ids([c for c, _ in after])))
    if bad_date:
        hits.append(_hit("CR-SOURCE-DATE-INVALID", ", ".join(ids(bad_date)) + ": a source date is missing or not an ISO date, "
                         "so its age is not calculated.", ids(bad_date)))
    nonpos = []
    for c in rows:
        q = _dec(c.get("quantity"))
        if q is not None and q <= 0:
            nonpos.append(c)
    if nonpos:
        hits.append(_hit("CR-QUANTITY-NOT-POSITIVE", "; ".join(f"{c['change_id']}: quantity {c['quantity']}" for c in nonpos)
                         + ". A zero or negative quantity gives no usable estimate.", ids(nonpos)))
    return hits


# ---- code-derived ids (5 Dec): a model "not given" / missing / colliding id is never used as a key ----
_MISSING_ID = frozenset({"", "not given", "none", "null", "n/a", "na", "unknown", "-"})


def missing_id(v) -> bool:
    """True when the model omitted a key, or wrote a placeholder such as 'not given'."""
    return v is None or str(v).strip().lower() in _MISSING_ID


def _next_change_ids(used: set[str], n: int) -> list[str]:
    out, i = [], 1
    while len(out) < n:
        cid = f"CR-{i:03d}"
        if cid not in used:
            out.append(cid)
        i += 1
    return out


def repair_candidates(candidates: list[dict] | None, *, source_dates: dict | None = None,
                      rates: dict | None = None, register: list | None = None) -> list[dict]:
    """Copy candidates and fill keys calculate needs, in code.

    change_id: keep a model id only when it is unique, non-empty and not a placeholder; otherwise
    assign the next unused CR-001, CR-002, … (register ids, if any, are also reserved).
    Source dates: if the model date is missing, a placeholder, or not ISO, use the code-read
    ISO date from source_dates when one exists. Quantities, rates and dates are never invented.
    item_code / unit / clause_label / quantity written as 'not given' are treated as missing.
    An item_code that is not in the rate table is dropped (same rule as the tool already applied).
    """
    source_dates = source_dates or {}
    rates = rates or {}
    used = {str(r.get("change_id")).strip() for r in (register or []) if not missing_id((r or {}).get("change_id"))}
    out = []
    for c in candidates or []:
        row = dict(c)
        row["sources"] = [dict(s) for s in (c.get("sources") or [])]
        for s in row["sources"]:
            if _iso(s.get("date")) is None:
                coded = source_dates.get(str(s.get("id") or "").strip())
                if coded and coded != "not given" and _iso(coded):
                    s["date"] = coded  # code-read from the source text, not invented
        if missing_id(row.get("item_code")) or (rates and row.get("item_code") not in rates):
            row["item_code"] = None
        if missing_id(row.get("unit")):
            row["unit"] = None
        if missing_id(row.get("clause_label")):
            row["clause_label"] = ""
        if missing_id(row.get("quantity")):
            row["quantity"] = None
        out.append(row)
    keep = []
    for row in out:
        cid = row.get("change_id")
        if not missing_id(cid):
            cid = str(cid).strip()
            if cid not in used:
                used.add(cid)
                row["change_id"] = cid
                keep.append(True)
                continue
        keep.append(False)
    fills = iter(_next_change_ids(used, sum(1 for k in keep if not k)))
    for row, ok in zip(out, keep):
        if not ok:
            row["change_id"] = next(fills)
    return out


def repair_study(study, candidates: list[dict]) -> dict:
    """Join study rows to the code-derived candidate ids.

    A model change_id that is missing, 'not given', or not a candidate id is replaced by the
    candidate at the same position, or the row is dropped. Every candidate still gets a row
    (action defaults to 'new'; of defaults to null). No figures are invented.
    """
    cands = list(candidates or [])
    known = {c["change_id"] for c in cands}
    raw = study if isinstance(study, list) else (study or {}).get("rows") or []
    out, used = [], set()
    for i, r in enumerate(raw):
        row = dict(r)
        cid = row.get("change_id")
        if not missing_id(cid) and str(cid).strip() in known and str(cid).strip() not in used:
            row["change_id"] = str(cid).strip()
        elif i < len(cands) and cands[i]["change_id"] not in used:
            row["change_id"] = cands[i]["change_id"]
        else:
            continue
        used.add(row["change_id"])
        if missing_id(row.get("action")):
            row["action"] = "new"
        if "of" in row and missing_id(row.get("of")):
            row["of"] = None  # placeholder -> null; do not add an 'of' key the model omitted
        out.append(row)
    for c in cands:
        if c["change_id"] not in used:
            out.append({"change_id": c["change_id"], "action": "new", "of": None})
            used.add(c["change_id"])
    return {"rows": out}
