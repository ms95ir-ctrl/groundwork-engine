"""buyer.po-invoice-matching: spec 03 step table, then Accounts approve, hold or part-pay.

Code computes every variance (calc.py, Decimal). Agents draft notes over code results only.
A match recommendation is not a payment; the workflow never releases funds.
"""
import importlib.util
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("gw_buyer_po_invoice_matching_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)


def plain(x):
    if isinstance(x, Decimal):
        return str(x)
    if isinstance(x, date):
        return x.isoformat()
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x


def pack(ctx: RunContext) -> dict:
    if ctx.input.get("invoices") or ctx.input.get("po"):
        calc.check_pack(ctx.input)   # a clear error naming the missing input, not a bare KeyError
        return ctx.input
    return json.loads((HERE / "fixtures" / "demo.json").read_text())


class PoInvoiceMatching(Tool):
    id = "buyer.po-invoice-matching"
    department = "buyer"
    signoff_by = "Accounts payable"

    def steps(self) -> list[Step]:
        def get_data(ctx):
            p = pack(ctx)
            return ctx.llm("po-invoice-matching.get-data", {
                "po": p["po"]["po"], "supplier": p["po"]["supplier"],
                "delivery_notes": sorted({n["dn"] for n in p.get("delivery_notes", [])}),
                "invoices": sorted({(r["invoice"], r["date"]) for r in p["invoices"]})})

        def normalise(ctx):
            p = pack(ctx)
            return ctx.llm("po-invoice-matching.normalise", {"po_lines": p["po"]["lines"],
                           "delivery_notes": p.get("delivery_notes", []), "invoices": p["invoices"]})

        def study(ctx):
            p = pack(ctx)
            po_lines = {l["line"] for l in p["po"]["lines"]}
            delivered = {n["line"] for n in p.get("delivery_notes", [])}
            norm = calc.norm   # the same comparison form as the duplicate test in calc.py
            default = p["po"]["supplier"]
            dates: dict[tuple, set] = {}
            names: dict[tuple, str] = {}
            for r in p["invoices"]:
                k = (norm(r.get("supplier") or default), norm(r["invoice"]))
                names.setdefault(k, str(r["invoice"]).strip())
                dates.setdefault(k, set()).add(r["date"])
            seen_twice = [names[k] for k, v in dates.items() if len(v) > 1]
            rows_seen: set[tuple] = set()
            for r in p["invoices"]:  # an identical repeated row on one invoice number and date is a repeat too
                k = (norm(r.get("supplier") or default), norm(r["invoice"]))
                sig = (k, r["date"], r["line"], str(r["qty"]), str(r["rate"]))
                if sig in rows_seen and names[k] not in seen_twice:
                    seen_twice.append(names[k])
                rows_seen.add(sig)
            return ctx.llm("po-invoice-matching.study", {
                "po_lines_with_no_delivery_note": sorted(po_lines - delivered),
                "invoice_numbers_seen_more_than_once": sorted(seen_twice)})

        def calculate(ctx):
            res = calc.match(pack(ctx))
            for i in res["issues"]:
                ctx.finding(Finding("low", "Document issue", i))
            for inv in res["invoices"]:
                tag = f"{inv['invoice']} ({inv['date']})"
                for fl in inv["flags"]:
                    if fl == "duplicate-invoice":
                        ctx.finding(Finding("high", f"{tag}: duplicate invoice",
                                            f"Same supplier and invoice number already on file; billed {calc.money(inv['billed'])} held at 0.00"))
                    elif fl == "supplier":
                        ctx.finding(Finding("high", f"{tag}: invoice supplier is not the PO supplier",
                                            f"invoice from {inv['supplier']}, PO supplier {inv['po_supplier']}; held at 0.00, "
                                            "not counted against the PO until accounts decide"))
                    elif fl == "price":
                        for l in inv["lines"]:
                            if l["price_variance"] is not None:
                                ctx.finding(Finding("medium", f"{tag}: price differs from PO on {l['line']}",
                                                    f"{l['price_variance']:+.2f} against PO rate {calc.money(l['po_rate'])}"))
                    elif fl == "quantity":
                        for l in inv["lines"]:
                            if "quantity" in l["flags"]:
                                ctx.finding(Finding("high", f"{tag}: invoiced quantity above remaining on {l['line']}",
                                                    f"invoiced {calc.q(l['inv_qty'])}, received {calc.q(l['received'])}, prior claimed {calc.q(l['prior_claimed'])}, payable {calc.q(l['payable_qty'])}"))
                    elif fl == "missing-delivery":
                        for l in inv["lines"]:
                            if "missing-delivery" in l["flags"]:
                                ctx.finding(Finding("high", f"{tag}: no delivery record for {l['line']}",
                                                    f"{l['description']}: received {calc.q(l['received'])} to date"))
            for h in res["held_claims"]:
                ctx.finding(Finding("info", f"{h['invoice']}: held invoice still occupies its claimed quantity on {h['line']}",
                                    f"claimed quantity {calc.q(h['occupied'])} stays used (total claimed {calc.q(h['claimed_total'])}, "
                                    f"room left {calc.q(h['room_left'])}), so a second invoice cannot be paid for the same goods"))
            for r in res["residual"]:
                if r["over_delivered"]:
                    ctx.finding(Finding("medium", f"{r['line']} over-delivered against the PO",
                                        f"ordered {calc.q(r['ordered'])}, received {calc.q(r['received'])}; "
                                        f"{calc.q(r['over_delivered'])} more than ordered, only the ordered quantity can be paid"))
                if r["claimed"] > r["ordered"]:
                    ctx.finding(Finding("medium", f"{r['line']} over-claimed against the PO",
                                        f"ordered {calc.q(r['ordered'])}, claimed {calc.q(r['claimed'])}"))
            report = calc.render(res)
            return {"report": report, "invoices": plain(res["invoices"]), "residual": plain(res["residual"]),
                    "total_recommended": str(res["total_recommended"]), "po_total": str(res["po_total"]),
                    "held_claims": plain(res["held_claims"])}

        def check(ctx):
            c = ctx.results["calculate"]
            draft = ctx.llm("po-invoice-matching.check", {
                "invoices": [{"invoice": i["invoice"], "date": i["date"], "billed": i["billed"], "matched": i["matched"],
                              "recommend": i["recommend"], "flags": i["flags"]} for i in c["invoices"]],
                "residual": c["residual"], "total_recommended": c["total_recommended"]})
            allowed = calc.figures_in(c["report"] + json.dumps(c) + json.dumps(pack(ctx)))
            bad = sorted(x for x in calc.figures_in(draft) if x not in allowed)
            if bad:
                ctx.finding(Finding("high", "Agent draft quotes a figure the code did not produce", "Figures: " + ", ".join(bad)))
            return draft

        def output(ctx):
            c = ctx.results["calculate"]
            return {"title": "Three-way match report", "report": c["report"], "total_recommended": c["total_recommended"],
                    "note": "A match recommendation is not a payment."}

        def display(ctx):
            c = ctx.results["calculate"]
            cols = ["Invoice", "Date", "Billed", "Matched at PO rates", "Recommend pay", "Flags"]
            rows = [[i["invoice"], i["date"], calc.money(calc.D(i["billed"])), calc.money(calc.D(i["matched"])),
                     calc.money(calc.D(i["recommend"])), ", ".join(i["flags"]) or "none"] for i in c["invoices"]]
            return {"queue": "clear matches first, then held items", "columns": cols,
                    "rows": sorted(rows, key=lambda r: r[5] != "none"),
                    "rule": "unit price within the PO rate +/- EUR 0.01; payable qty = min(invoiced, remaining received, remaining ordered)"}

        def signoff(ctx):
            c, d = ctx.results["calculate"], ctx.results["display"]
            return SignOff(
                "Accounts: approve, hold or part-pay these invoices? Approving the match is the payment decision.",
                shows={"queue": d, "report": c["report"], "total_recommended": c["total_recommended"],
                       "options_meaning": {"approve": "release the recommended payables shown",
                                           "hold": "pay nothing yet; wait for delivery notes or a corrected invoice",
                                           "part-pay": "also release the matched amount at PO rates on invoices held only for a price flag",
                                           "reject": "reject the pack (for example a duplicate)"}},
                options=["approve", "hold", "part-pay", "reject"],
                outcomes={"reject": "send_back"})  # integrator: explicit end-state (was name-based)

        def record(ctx):
            a = ctx.answers.get("signoff")
            c = ctx.results["calculate"]
            rec = calc.D(c["total_recommended"])
            if a == "approve":
                pay = rec
            elif a == "part-pay":
                pay = rec + sum((calc.D(i["matched"]) for i in c["invoices"]
                                 if i["flags"] == ["price"]), Decimal("0"))
            else:
                pay = Decimal("0")
            return {"decision": a, "amount_released_to_payment_run": str(pay.quantize(Decimal("0.01"))),
                    "status": "decision recorded; this tool does not release funds"}

        return [Step("get-data", "Get data (agent)", "agent", get_data),
                Step("normalise", "Normalise (agent)", "agent", normalise),
                Step("study", "Study (agent)", "agent", study),
                Step("calculate", "Calculate in code", "code", calculate),
                Step("check", "Check (agent)", "agent", check),
                Step("output", "Produce output (code)", "code", output),
                Step("display", "Display (code)", "code", display),
                Step("signoff", "Accounts sign off (human)", "human", signoff),
                Step("record", "Record decision (code)", "code", record)]
