"""Change register: deterministic maths. No model calls.

amount = quantity x rate; duration_wd = quantity / productivity; totals sum calculated rows only.
Dates here are labels from sources; no date is computed in this tool.
"""
from __future__ import annotations

import csv
import io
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


def calculate_register(candidates: list[dict], rates_csv: str, productivity_csv: str) -> dict:
    rates, prod = load_rates(rates_csv), load_productivity(productivity_csv)
    rows = [calculate_row(c, rates, prod) for c in candidates]
    total = sum((r["_amount"] for r in rows if r["amount_eur"]), Decimal("0"))
    workings = []
    for r in rows:
        if r["amount_eur"]:
            workings.append(f"{r['change_id']} amount: {r['quantity'].split()[0]} × {r['rate'].split()[0]} = {r['amount_eur']} EUR."
                            + (f" Duration: {r['quantity'].split()[0]} ÷ {_per_day(prod, candidates, r)} = {r['duration_wd']} working days." if r["duration_wd"] else ""))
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


def _per_day(prod, candidates, r):
    item = next(c["item_code"] for c in candidates if c["change_id"] == r["change_id"])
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
