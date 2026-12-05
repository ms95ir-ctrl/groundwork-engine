"""qs-office.quantity-reconciliation. Steps follow the spec's step table (PR #70).

Code computes every difference, percent, verdict and cause (calc.py). Agent steps only quote data they are given.
No measurement method is applied (VOB/C, NRM2, CESMM texts were not bought): every row prints method none.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = Path(__file__).parent


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


calc = _load("qs_qr_calc_tool", "calc.py")
FOOTER = "Replay · synthetic data · researched summary, not a revised bill"
OPTIONS = ["Accept within-band rows", "Annotate row", "Send back"]


def _draft(ctx: RunContext, prompt: str, data: dict, result: dict | None, fallback: str) -> str:
    """Call the model (mock in demo mode) and vet the text: it may only quote figures that are in the
    data it was given or in the code result. Anything else is replaced by code-built wording."""
    import json as _json
    text = ctx.llm(prompt, data)
    ok = set(calc.NUM_RE.findall(_json.dumps(data, ensure_ascii=False))) | {t.rstrip(".,") for t in calc.NUM_RE.findall(_json.dumps(data, ensure_ascii=False))}
    ok |= {t.lstrip("€") for t in ok}
    if result is None:
        bad = [m for m in calc.NUM_RE.findall(text) if m.rstrip(".,").lstrip("€") not in ok and not (m.isdigit() and len(m) <= 2)]
    else:
        bad = calc.unsupported_figures(text, result, extra=ok)
    if bad:
        ctx.finding(Finding("high", f"Draft wording rejected ({prompt})",
                            f"The agent text quoted figures that are not in the data it was given: {', '.join(bad)}. Code-built wording is shown instead."))
        return fallback
    return text


def _bundle(ctx: RunContext) -> dict:
    n = ctx.results.get("normalise")
    return n["bundle"] if n else (ctx.input.get("bundle") or calc.load_fixture_bundle())


def _extra_ok(ctx: RunContext) -> set[str]:
    n = ctx.results.get("normalise", {})
    return {str(n.get("item_rows"))}


class QuantityReconciliation(Tool):
    id = "qs-office.quantity-reconciliation"
    department = "qs-office"
    signoff_by = "Quantity surveyor"
    name = "Quantity reconciliation"
    starred = False
    status = "replay"  # runs end to end in demo mode (mock model), not live

    def steps(self) -> list[Step]:
        return [
            Step("get-data", "Get data", "agent", self.get_data),
            Step("normalise", "Normalise", "code", self.normalise),
            Step("study", "Study", "agent", self.study),
            Step("calculate", "Calculate in code", "code", self.calculate),
            Step("check", "Check", "code", self.check),
            Step("summary", "Draft summary for the QS", "agent", self.summary),
            Step("produce-output", "Produce output", "code", self.produce_output),
            Step("signoff", "QS sign-off", "human", self.signoff),
            Step("record", "Record the decision", "code", self.record),
        ]

    def get_data(self, ctx: RunContext) -> str:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        return ctx.llm("get_data", {"project": b["project"]["project"], "item_rows": len(b["items"])})

    def normalise(self, ctx: RunContext) -> dict:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        issues = []
        ids = [r.get("item", "").strip() for r in b["items"]]
        for i, r in zip(ids, b["items"]):
            if not i:
                issues.append("an item row has no bill id and is not matched")
            if ids.count(i) > 1:
                issues.append(f"duplicate bill id {i} is listed, not merged")
            if not r.get("unit", "").strip():
                issues.append(f"{i}: no unit; units are compared, not guessed")
            present = []
            for side, col, qty in (("design", "design_unit", "design_qty"),
                                   ("bill", "bill_unit", "bill_qty"),
                                   ("installed", "installed_unit", "installed_qty")):
                if (r.get(qty) or "").strip():
                    present.append((side, (r.get(col) or "").strip() or (r.get("unit") or "").strip()))
            sides = {u for _, u in present}
            if len(sides) > 1:
                detail = ", ".join(f"{s} {u}" for s, u in present)
                issues.append(f"{i}: mixed units ({detail}); quantities not added")
            if not (r.get("design_qty") or "").strip():
                issues.append(f"{i}: no design quantity (not zero)")
            if not (r.get("bill_qty") or "").strip():
                issues.append(f"{i}: no bill quantity (design row with no bill item)")
            if r.get("status") == "complete" and not (r.get("installed_qty") or "").strip():
                issues.append(f"{i}: complete but no installed quantity")
        for i in issues:
            ctx.finding(Finding("medium", "Normalise: missing or unmatched quantity", i))
        return {"bundle": b, "issues": sorted(set(issues)), "item_rows": len(b["items"])}

    def study(self, ctx: RunContext) -> str:
        lines = "; ".join(ctx.results["normalise"]["issues"]) or "none"
        return _draft(ctx, "study", {"issue_lines": lines}, None, f"Issues for the QS: {lines}.")

    def calculate(self, ctx: RunContext) -> dict:
        r = calc.compute_reconciliation(_bundle(ctx))
        for row in r["rows"]:
            if not row["needs_decision"]:
                continue
            outs = []
            for p in row["pairs"].values():
                if p["verdict"] == "unit_mismatch":
                    outs.append(f"{p['pair']} unit mismatch ({p['first']} {p.get('units', '')}); not added")
                elif p["verdict"] in ("outside_tolerance", "no_design_content", "extra_element"):
                    outs.append(f"{p['pair']} {p['diff']} ({p['pct']}) {p['verdict']}/{p['cause']}")
            sev = "high" if any(p["price_band_flag"] for p in row["pairs"].values()) else "medium"
            ctx.finding(Finding(sev, f"Surveyor decision needed: {row['item']} {row['description']}",
                                f"status {row['status']}, method {row['method']}. " + "; ".join(outs)
                                + ("; price-band flag on (" + r["price_band_label"] + ")" if sev == "high" else "")))
        for rw in r["remaining_work"]:
            parts = [f"{x['remaining']} {rw['unit']} remaining against {x['against']}" for x in rw["pairs"]]
            label = "in-progress" if rw["status"] == "in_progress" else "not-started"
            ctx.finding(Finding(
                "info",
                f"Remaining work on {label} item {rw['item']}",
                f"{rw['description']}: " + "; ".join(parts) + f" (verdict {rw['status']}, not a tolerance test).",
            ))
        return r

    def check(self, ctx: RunContext) -> dict:
        failures = calc.check_reconciliation(ctx.results["calculate"])
        for f in failures:
            ctx.finding(Finding("high", "Check failed", f))
        return {"ok": not failures, "failures": failures,
                "identities": ["no percent where the divisor is missing or zero", "every row prints a method", "summary adds up"]}

    def summary(self, ctx: RunContext) -> str:
        r = ctx.results["calculate"]
        s = r["summary"]
        data = {"rows": s["rows"], "needs": s["needs_decision"], "within": s["within"],
                "needs_items": ", ".join(r["needs_decision"])}
        fallback = (f"{data['rows']} items compared; {data['needs']} need a surveyor decision: {data['needs_items']}. "
                    "Every row prints method none. Draft for the QS.")
        return _draft(ctx, "summary", data, r, fallback)

    def produce_output(self, ctx: RunContext) -> dict:
        if not ctx.results["check"]["ok"]:
            raise calc.CalcRefusal("check failed; no compare record is produced")
        r = ctx.results["calculate"]
        return {"status": "draft", "project": _bundle(ctx)["project"]["project"], "rows": r["rows"],
                "needs_decision": r["needs_decision"], "remaining_work": r["remaining_work"], "summary": r["summary"],
                "price_band_label": r["price_band_label"], "note": r["note"]}

    def signoff(self, ctx: RunContext) -> SignOff:
        r = ctx.results["calculate"]
        shows = {
            "method_line": "method: none on every row (no measurement rule applied)",
            "summary": r["summary"],
            "needs_decision": [
                {"item": row["item"], "description": row["description"], "unit": row["unit"], "status": row["status"],
                 "method": row["method"],
                 "pairs": {k: {x: p[x] for x in ("diff", "pct", "verdict", "cause", "remaining", "price_band_flag")}
                           for k, p in row["pairs"].items()}}
                for row in r["rows"] if row["needs_decision"]],
            "within_band_or_in_progress": [row["item"] for row in r["rows"] if not row["needs_decision"]],
            "remaining_work": r["remaining_work"],
            "draft_summary": ctx.results["summary"],
            "caveat": "Replay of one precomputed run. The engine is not live. Nothing is sent and no bill is changed.",
            "footer": FOOTER,
        }
        return SignOff("Quantity surveyor: accept the rows within band and decide what to do with the rest. "
                       "Code does not decide which difference matters.", shows=shows, options=list(OPTIONS))

    def record(self, ctx: RunContext) -> dict:
        choice = ctx.answers.get("signoff")
        rec = dict(ctx.results["produce-output"])
        if choice == "Accept within-band rows":
            rec.update(status="within_band_rows_accepted", note="Within-band rows accepted; rows needing a decision stay open.")
        elif choice == "Send back":
            rec.update(status="sent_back", note="Draft sent back; nothing accepted.")
        elif choice in OPTIONS:
            rec.update(status="needs_rework", note=f"QS chose: {choice}.")
        else:
            rec.update(status="draft", note="Awaiting QS sign-off.")
        rec["decision"] = choice
        return rec
