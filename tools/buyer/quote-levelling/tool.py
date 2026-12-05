"""buyer.quote-levelling (star tool): the spec 01 step table, in order, then the Buyer's sign-off.

Code calculates (calc.py), agents draft over code results only, the Buyer signs off.
A recommendation is not an award.
"""
import importlib.util
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("gw_buyer_quote_levelling_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)


def plain(x):
    """JSON-safe copy (the run store keeps results as JSON): Decimal -> str, date -> ISO."""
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
    """The quote pack: the run input, or the synthetic demo pack when the run has none (demo mode)."""
    if ctx.input.get("quotes"):
        return ctx.input
    return json.loads((HERE / "fixtures" / "demo.json").read_text())


def _result(ctx: RunContext):
    return calc.level(pack(ctx))


class QuoteLevelling(Tool):
    id = "buyer.quote-levelling"
    department = "buyer"
    signoff_by = "Buyer"

    def steps(self) -> list[Step]:
        def get_data(ctx):
            p = pack(ctx)
            return ctx.llm("quote-levelling.get-data", {
                "package": p.get("package"), "currency": p.get("currency", "EUR"),
                "quoters": list(dict.fromkeys(r["quoter"] for r in p["quotes"])),
                "scope_items": [s["item"] for s in p["scope"]], "quote_rows": len(p["quotes"])})

        def normalise(ctx):
            p = pack(ctx)
            return ctx.llm("quote-levelling.normalise", {"scope": p["scope"], "quotes": p["quotes"]})

        def study(ctx):
            p = pack(ctx)
            gaps = calc.gaps(p)
            # shortfalls: the quantity differences, computed in code (never by the model)
            shortfalls = [{k: g[k] for k in ("quoter", "item", "quoted_qty", "scope_qty", "qty_gap", "unit")}
                          for g in gaps if g["gap"] == "short quantity"]
            return ctx.llm("quote-levelling.study", {"gaps": gaps, "shortfalls": shortfalls})

        def calculate(ctx):
            res = _result(ctx)
            sheet = calc.render_sheet(res)
            cmp_line, rec = calc.summary_lines(res)
            for i in res["issues"]:
                ctx.finding(Finding("low", "Quoted amount does not foot", i))
            for r in res["rows"]:
                for p in r["plugs"]:
                    it = res["scope"][p["item"]]["description"]
                    if p["kind"] == "shortfall":
                        ctx.finding(Finding("low", f"{r['quoter']} quoted short on {p['item']}",
                                            f"{it}: {p['reason']}"))
                    else:
                        ctx.finding(Finding("medium", f"{r['quoter']} {p['kind']} on {p['item']}",
                                            f"{it}: plugged at {calc.money(p['amount'])} ({p['reason']})"))
                for u in r["unresolved"]:
                    ctx.finding(Finding("high", f"Unpriced gap: {r['quoter']} {u['item']}",
                                        f"{u['status']}; no other quote and no allowance. {r['quoter']} is not ranked."))
            if res["ranking"] and res["cover_ranking"][0]["quoter"] != res["ranking"][0]["quoter"]:
                ctx.finding(Finding("medium", "Ranking changes after levelling", cmp_line))
            for l in res["lumps"]:
                ctx.finding(Finding("medium", f"{l['quoter']} lump sum on {l['item']}",
                                    f"{l['quoter']} quoted {calc.money(l['amount'])} as a lump for {res['scope'][l['item']]['description']}; "
                                    f"the buyer must confirm the lump covers the full scope quantity ({calc.qty_str(l['scope_qty'])} {l['unit']}). "
                                    "It is levelled at the quoted amount, not as a quantity shortfall."))
            for v in res["revisions"]:
                u = v["used"]
                ctx.finding(Finding("medium", f"{v['quoter']} revised row on {v['item']}",
                                    f"{1 + len(v['superseded'])} rows for {v['quoter']} {v['item']}: row {u['position']} "
                                    f"({u['status']}, {calc.money(u['amount'])}) is used, rule: {v['rule']}; superseded: "
                                    + "; ".join(f"row {x['position']} ({x['status']}, {calc.money(x['amount'])})" for x in v["superseded"])
                                    + ". The buyer confirms which row is the live offer."))
            for t in calc.ties(res):
                ctx.finding(Finding("info", f"Tie on adjusted total: {', '.join(t['quoters'])}",
                                    f"{', '.join(t['quoters'])} share the adjusted total {calc.money(t['adjusted'])}; "
                                    "the ranking lists equal totals by original total, then by name, so the order between them is not a judgement"))
            return {"sheet": sheet, "comparison": cmp_line, "recommendation": rec, "gap_fill_rule": calc.RULE_LINE,
                    "rows": plain([{k: r[k] for k in ("quoter", "original", "adjusted", "plugs", "unresolved")}
                                   for r in res["rows"]]),
                    "ranking": [{"rank": r["rank"], "quoter": r["quoter"], "adjusted": str(r["adjusted"])}
                                for r in res["ranking"]],
                    "alternatives": plain(res["alternatives"])}

        def check(ctx):
            res = _result(ctx)
            c = ctx.results["calculate"]
            chk = calc.check_levelling(res, pack(ctx))
            for x in chk["plugs_without_rule"]:
                ctx.finding(Finding("high", f"Plug without a rule: {x['quoter']} {x['item']}",
                                    "every plug must cite the rule it was filled by"))
            for qr in chk["alternatives_inside"]:
                ctx.finding(Finding("high", f"Alternatives inside the comparison: {qr}",
                                    "alternatives and provisional sums must stay outside the adjusted total; this total includes one"))
            if chk["alternatives"]:
                ctx.finding(Finding("info", "Alternatives are still outside the comparison",
                                    "; ".join(f"{a['quoter']} {a['item']} {calc.money(a['amount'])} ({a['status']})" for a in chk["alternatives"])))
            for pv in chk["provisional"]:
                ctx.finding(Finding("medium", f"{pv['quoter']}: open clarification, ranking provisional",
                                    "open clarifications mark the quote provisional: " + "; ".join(f"{o['item']} {o['text']}".strip() for o in pv["open"])))
            draft = ctx.llm("quote-levelling.check", {
                "original_totals": {r["quoter"]: str(r["original"]) for r in res["rows"]},
                "adjusted_totals": {r["quoter"]: str(r["adjusted"]) for r in res["rows"]},
                "plug_reasons": [f"{r['quoter']} {p['item']}: {p['reason']}" for r in res["rows"] for p in r["plugs"]],
                "alternatives_outside_comparison": plain(res["alternatives"]),
                "recommendation": c["recommendation"]})
            src = json.dumps(pack(ctx))  # rates and quoted amounts from the pack may be repeated
            bad = calc.unknown_figures(draft, res, (src,))
            if bad:
                ctx.finding(Finding("high", "Agent draft quotes a figure the code did not produce",
                                    "Figures: " + ", ".join(bad)))
            return draft

        def output(ctx):
            c = ctx.results["calculate"]
            return {"title": "Levelling sheet", "sheet": c["sheet"], "recommendation": c["recommendation"],
                    "note": "A recommendation is not an award. The adjusted total is a comparison figure, not a revised offer."}

        def display(ctx):
            res = _result(ctx)
            items = [i for i in res["items"] if any(p["item"] == i for r in res["rows"] for p in r["plugs"])]
            cols = ["Quoter", "Original"] + [f"{i} plug" for i in items] + ["Adjusted"]
            rows = []
            for r in res["rows"]:
                vals = [calc.money(sum((p["amount"] for p in r["plugs"] if p["item"] == i), Decimal("0"))) for i in items]
                rows.append([r["quoter"], calc.money(r["original"])] + vals
                            + [calc.money(r["adjusted"]) if r["adjusted"] is not None else "not ranked"])
            return {"rule": calc.RULE_LINE, "columns": cols, "rows": rows}

        def signoff(ctx):
            c, d = ctx.results["calculate"], ctx.results["display"]
            return SignOff(
                "Buyer: sign the levelling sheet before anyone is taken forward to award or negotiation?",
                shows={"table": d, "plug_reasons": c["sheet"].split("Plug reasons\n")[1].split("\n\n")[0].splitlines(),
                       "silences_and_exclusions": [g for g in calc.gaps(pack(ctx)) if g["gap"] in ("excluded", "silent")],
                       "provisional_ranking": c["ranking"], "comparison": c["comparison"],
                       "recommendation": c["recommendation"],
                       "options_meaning": {"approve": "accept the plugs and sign the sheet",
                                           "clarify": "replace a plug with a written clarification, then re-run",
                                           "reject": "refuse to rank a quote that still has an unpriced gap"}},
                options=["approve", "clarify", "reject"],
                outcomes={"reject": "send_back"})  # integrator: explicit end-state (was name-based)

        def record(ctx):
            a = ctx.answers.get("signoff")
            c = ctx.results["calculate"]
            return {"decision": a, "signed_off": a == "approve",
                    "status": "signed off; the award is a later human act" if a == "approve"
                    else "returned for a written clarification; re-run after it arrives",
                    "recommendation": c["recommendation"]}

        return [Step("get-data", "Get data (agent)", "agent", get_data),
                Step("normalise", "Normalise (agent)", "agent", normalise),
                Step("study", "Study (agent)", "agent", study),
                Step("calculate", "Calculate in code", "code", calculate),
                Step("check", "Check (agent)", "agent", check),
                Step("output", "Produce output (code)", "code", output),
                Step("display", "Display (code)", "code", display),
                Step("signoff", "Buyer signs off (human)", "human", signoff),
                Step("record", "Record decision (code)", "code", record)]
