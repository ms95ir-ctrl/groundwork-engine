"""Purchase order, delivery note and invoice matching (three-way match). Decimal money, to the cent.

Match rule (spec 03):
1. Invoices are read in date order, then invoice number. A second document with the same supplier and
   invoice number is a duplicate: flag duplicate-invoice, payable 0.00, claimed quantities unchanged.
   Whatever the date. A row identical (line, qty, rate) to an earlier row of the same supplier, number and date
   is an identical repeat: it is split into its own duplicate document, held at 0.00, never added to the first.
   Rows of one document use up the received and ordered room in order (no row can claim the same goods twice).
2. payable_qty = min(invoice_qty, max(0, received - prior_claimed), max(0, po_qty - prior_claimed));
   matched_at_po_rates = payable_qty x PO rate.
3. Flag price if |invoice rate - PO rate| > tolerance (EUR 0.01).
4. Flag quantity if invoice_qty exceeds the remaining received or the remaining PO quantity.
5. Flag missing-delivery if invoice_qty exceeds the remaining received quantity and goods received to
   date are short of the PO quantity.
6. A unique invoice without a price flag is recommended at the matched amount; a price flag or a
   duplicate holds it at 0.00. A unique invoice's invoiced quantities reduce the room for later ones.

Researched summary, not law: payment periods (Directive 2011/7/EU, VOB/B section 16) are not computed here.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")
FLAG_ORDER = ("duplicate-invoice", "supplier", "price", "quantity", "missing-delivery")


def D(v) -> Decimal:
    return Decimal(str(v).replace(",", ""))


def money(v: Decimal) -> str:
    return f"{v.quantize(CENT, ROUND_HALF_UP):,.2f}"


def q(v: Decimal) -> str:
    return format(v.normalize(), "f") if v != 0 else "0"


def check_pack(data: dict) -> None:
    """Refuse a pack that lacks a required input, naming every missing input (a bare KeyError says nothing)."""
    missing = []
    po = data.get("po")
    if not isinstance(po, dict) or not po:
        missing.append("po (the purchase order: po, supplier, lines)")
    else:
        missing += [f"po.{k}" for k in ("po", "supplier") if not po.get(k)]
        if not po.get("lines"):
            missing.append("po.lines (at least one line with line, qty, rate)")
    if not data.get("invoices"):
        missing.append("invoices (at least one invoice row)")
    if missing:
        raise ValueError("po-invoice-matching input is missing: " + "; ".join(missing))


def norm(v) -> str:
    """Comparison form of a supplier name or invoice number: spaces stripped and collapsed, case-insensitive.
    The one helper behind both the duplicate test and the off-PO supplier test, so the two always agree."""
    return " ".join(str(v if v is not None else "").split()).casefold()


def _same_supplier(a, b) -> bool:
    return norm(a) == norm(b)


def match(data: dict) -> dict:
    check_pack(data)
    po = data["po"]
    tol = D(po.get("price_tolerance", "0.01"))
    lines = {l["line"]: l for l in po["lines"]}
    po_qty = {k: D(l["qty"]) for k, l in lines.items()}
    po_rate = {k: D(l["rate"]) for k, l in lines.items()}
    issues: list[str] = []
    received = {k: ZERO for k in lines}
    for n in data.get("delivery_notes", []):
        if n["line"] not in lines:
            issues.append(f"{n['dn']}: delivery line {n['line']} is not on {po['po']}")
            continue
        received[n["line"]] += D(n["qty"])
    claimed = {k: ZERO for k in lines}
    first_over: dict[str, str] = {}   # line -> invoice on which cumulative claim first exceeded ordered qty
    held_price: dict[str, str] = {}   # line -> invoice held for a price flag on that line
    missing: dict[str, bool] = {k: False for k in lines}

    # Group invoice rows into documents keyed by (supplier, number, date) in the norm() form: "RE-700", "re-700" and "RE-700 "
    # are one number. Documents are read in date order, then number; the same supplier+number again (any date) is a duplicate.
    # A row identical (line, qty, rate) to a row already in the document is a repeat: it goes to the next copy of that document
    # (copy 1, copy 2, ...), so every extra copy is its own duplicate document with its own finding, never merged into another.
    docs: dict[tuple, dict] = {}
    for r in data["invoices"]:
        sup = r.get("supplier") or po["supplier"]
        sig = (r["line"], D(r["qty"]), D(r["rate"]))
        copy = 0
        while True:
            key = (norm(sup), norm(r["invoice"]), r["date"], copy)
            doc = docs.setdefault(key, {"supplier": sup, "invoice": r["invoice"], "date": r["date"], "rows": []})
            if not any((x["line"], D(x["qty"]), D(x["rate"])) == sig for x in doc["rows"]):
                break
            copy += 1
        doc["rows"].append(r)
    ordered = sorted(docs.values(), key=lambda d: (d["date"], norm(d["invoice"])))  # stable: copies stay in copy order

    seen: set[tuple] = set()
    results = []
    for doc in ordered:
        dup = (norm(doc["supplier"]), norm(doc["invoice"])) in seen
        seen.add((norm(doc["supplier"]), norm(doc["invoice"])))
        billed = ZERO
        matched = ZERO
        flags: set[str] = set()
        out_lines = []
        if dup:
            flags.add("duplicate-invoice")
        room_claimed = dict(claimed)  # claims by earlier rows of this same document also use up the room
        for r in doc["rows"]:
            ln = r["line"]
            iq, ir = D(r["qty"]), D(r["rate"])
            amount = (iq * ir).quantize(CENT, ROUND_HALF_UP)
            if r.get("amount") not in (None, "") and D(r["amount"]) != amount:
                issues.append(f"{doc['invoice']} {ln}: stated amount {money(D(r['amount']))} does not foot to qty x rate {money(amount)}")
            billed += amount
            if ln not in lines:
                issues.append(f"{doc['invoice']}: line {ln} is not on {po['po']}")
                flags.add("quantity")
                continue
            rem_recv = max(ZERO, received[ln] - room_claimed[ln])
            rem_po = max(ZERO, po_qty[ln] - room_claimed[ln])
            payable_qty = min(iq, rem_recv, rem_po)
            line_matched = (payable_qty * po_rate[ln]).quantize(CENT, ROUND_HALF_UP)
            lf: list[str] = []
            if abs(ir - po_rate[ln]) > tol:
                lf.append("price")
            if iq > rem_recv or iq > rem_po:
                lf.append("quantity")
            if iq > rem_recv and received[ln] < po_qty[ln]:
                lf.append("missing-delivery")
            out_lines.append({"line": ln, "description": lines[ln]["description"], "unit": lines[ln]["unit"],
                              "inv_qty": iq, "inv_rate": ir, "inv_amount": amount, "received": received[ln],
                              "prior_claimed": room_claimed[ln], "payable_qty": payable_qty, "matched": line_matched,
                              "po_rate": po_rate[ln], "flags": lf,
                              "price_variance": (ir - po_rate[ln]).quantize(CENT) if "price" in lf else None})
            matched += line_matched
            room_claimed[ln] += iq
            flags.update(lf)
        off_po = not _same_supplier(doc["supplier"], po["supplier"])
        if not dup and not off_po:   # an off-PO supplier's invoice does not use up this PO's room
            for l in out_lines:
                ln = l["line"]
                claimed[ln] += l["inv_qty"]
                if claimed[ln] > po_qty[ln] and ln not in first_over:
                    first_over[ln] = doc["invoice"]
                if "price" in l["flags"]:
                    held_price.setdefault(ln, doc["invoice"])
                if "missing-delivery" in l["flags"]:
                    missing[ln] = True
        elif dup:
            matched = ZERO
            flags = {"duplicate-invoice"}   # a duplicate is held on its own; its lines are not matched
        if off_po:
            flags.add("supplier")
        held = dup or off_po or "price" in flags
        recommend = ZERO if held else matched
        results.append({"invoice": doc["invoice"], "date": doc["date"], "supplier": doc["supplier"],
                        "billed": billed, "matched": matched, "recommend": recommend, "duplicate": dup,
                        "off_po_supplier": off_po, "po_supplier": po["supplier"],
                        "flags": [f for f in FLAG_ORDER if f in flags], "lines": [] if dup else out_lines})

    residual = []
    for ln, l in lines.items():
        notes = []
        over_delivered = max(ZERO, received[ln] - po_qty[ln])
        if over_delivered:
            notes.append(f"over-delivered by {q(over_delivered)}")
        if claimed[ln] > po_qty[ln]:
            notes.append(f"over-claimed by {q(claimed[ln] - po_qty[ln])} on {first_over[ln]}")
        if ln in held_price:
            notes.append(f"held with {held_price[ln]} because of the price flag")
        if missing[ln]:
            notes.append("held: missing delivery")
        residual.append({"line": ln, "ordered": po_qty[ln], "received": received[ln], "claimed": claimed[ln],
                         "over_delivered": over_delivered, "notes": notes})
    # A held invoice (price flag) still occupies its claimed quantity: it stays in `claimed`, so a second
    # invoice for the same goods finds no room. Computed from the finished claim table (spec 03, Check).
    held_claims = []
    for res_ in results:
        if res_["duplicate"] or res_["off_po_supplier"] or "price" not in res_["flags"]:
            continue
        for l in res_["lines"]:
            ln = l["line"]
            room = max(ZERO, min(received[ln], po_qty[ln]) - claimed[ln])
            held_claims.append({"invoice": res_["invoice"], "line": ln, "occupied": l["inv_qty"],
                                "claimed_total": claimed[ln], "room_left": room})
    return {"po": po["po"], "supplier": po["supplier"], "tolerance": tol, "as_of": data.get("as_of"),
            "invoices": results, "residual": residual, "held_claims": held_claims,
            "total_recommended": sum((r["recommend"] for r in results), ZERO),
            "po_total": sum((po_qty[k] * po_rate[k] for k in lines), ZERO).quantize(CENT), "issues": issues}


def _action(inv: dict) -> str:
    fl = inv["flags"]
    if not fl:
        if inv["recommend"] == inv["billed"]:
            return "approve payment of the invoice total (three-way match)."
        # within tolerance but off the PO rate: the recommendation is the matched amount, not the billed total
        diff = inv["billed"] - inv["recommend"]
        side = "above" if diff > 0 else "below"
        return (f"approve payment of {money(inv['recommend'])} at PO rates. The billed total {money(inv['billed'])} is "
                f"{money(abs(diff))} {side} that (price within tolerance); the recommendation is the PO-rate amount.")
    if "duplicate-invoice" in fl:
        return "hold — duplicate invoice number for this supplier. Claimed quantities are unchanged."
    if "supplier" in fl:
        return (f"hold — the invoice is from {inv['supplier']}, but {inv['po_supplier']} is the supplier on the PO. Accounts check "
                f"whether it belongs to this PO; {money(inv['matched'])} at PO rates is shown for information only and its quantities "
                "are not counted against the PO.")
    if "price" in fl:
        bad = ", ".join(l["line"] for l in inv["lines"] if "price" in l["flags"])
        return (f"hold — price flag on {bad}. Accounts may release {money(inv['matched'])} at PO rates, "
                "or reject the line, after checking the invoice.")
    if "missing-delivery" in fl:
        short = [l for l in inv["lines"] if "missing-delivery" in l["flags"]]
        if inv["recommend"] > 0:
            # partial delivery: the delivered quantity is paid, the rest is held (every figure is a code value)
            parts = [f"{l['line']}: pay {q(l['payable_qty'])} of {q(l['inv_qty'])} {l['unit']}, hold {q(l['inv_qty'] - l['payable_qty'])}"
                     for l in inv["lines"] if l["payable_qty"] < l["inv_qty"]]
            return (f"pay {money(inv['recommend'])} for the quantity received and hold the rest ({'; '.join(parts)}). "
                    "Release the held quantity only after a receipt is posted and the row is re-run.")
        none = [l["description"].lower() for l in short if l["received"] == 0]
        reasons = [f"no delivery note for {' and '.join(none)}"] if none else []
        reasons += [f"{l['description'].lower()}: delivered quantity is already claimed ({q(l['received'])} received, "
                    f"{q(l['prior_claimed'])} claimed)" for l in short if l["received"] != 0]
        return f"hold — {' and '.join(reasons)}. Pay nothing until a receipt is posted and the row is re-run."
    full = [l["line"] for l in inv["lines"] if "quantity" in l["flags"] and l["received"] > 0
            and l["prior_claimed"] >= l["received"]]
    msg = f"hold residual / pay matched quantity at PO rates only (here {money(inv['matched'])})."
    if full:
        msg += f" {', '.join(full)} is already fully received and fully claimed on earlier invoices."
    return msg


def render(res: dict) -> str:
    out = [f"Three-way match report — {res['po']} {res['supplier']}",
           f"Tolerance: unit price must match the PO within EUR {money(res['tolerance'])}. Payable quantity is the "
           "minimum of invoiced, remaining received and remaining ordered. Matched amounts are at PO rates.", ""]
    for inv in res["invoices"]:
        fl = ", ".join(inv["flags"]) or "none"
        out.append(f"{inv['invoice']}  {inv['date']}  billed {money(inv['billed'])}  matched {money(inv['matched'])}"
                   f"  recommend pay {money(inv['recommend'])}  flags: {fl}")
        ls = inv["lines"]
        if ls:
            left = [f"{l['line']}  inv {q(l['inv_qty'])} {l['unit']} x {money(l['inv_rate'])} = {money(l['inv_amount'])}" for l in ls]
            w = max(len(x) for x in left)
            rw = max(len(q(l["received"])) for l in ls)
            pw = max(len(q(l["prior_claimed"])) for l in ls)
            for l, lt in zip(ls, left):
                out.append(f"  {lt.ljust(w)}  received {q(l['received']).ljust(rw)}  prior claimed {q(l['prior_claimed']).ljust(pw)}"
                           f"  payable {q(l['payable_qty'])}  matched {money(l['matched'])}")
                if l["price_variance"] is not None:
                    out.append(f"      price variance {l['price_variance']:+.2f} against PO rate {money(l['po_rate'])}")
        out.append(f"  Action: {_action(inv)}")
        out.append("")
    out.append("PO residual after this pack")
    ow = max(len(q(r["ordered"])) for r in res["residual"])
    rw = max(len(q(r["received"])) for r in res["residual"])
    cw = max(len(q(r["claimed"])) for r in res["residual"])
    for r in res["residual"]:
        s = f"  {r['line']}  ordered {q(r['ordered']).ljust(ow)}  received {q(r['received']).ljust(rw)}  claimed {q(r['claimed']).ljust(cw)}"
        if r["notes"]:
            s += "  (" + "; ".join(r["notes"]) + ")"
        out.append(s.rstrip())
    out.append(f"Total recommended payable: {money(res['total_recommended'])}")
    return "\n".join(out) + "\n"


def figures_in(text: str) -> set[str]:
    """Money-shaped figures (with cents) in a text, commas removed, for the agent-draft check."""
    import re
    return {x.replace(",", "") for x in re.findall(r"\d[\d,]*\.\d{2}", text)}
