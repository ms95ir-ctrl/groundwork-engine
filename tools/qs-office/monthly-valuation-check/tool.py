"""qs-office.monthly-valuation-check (starred). Steps follow the spec's step table (PR #72).

Code computes every number (calc.py). Agent steps call ctx.llm(prompt_name, data) with code-formatted
strings and may only quote what they are given; a draft with an unsupported figure is replaced by
code-built wording and raises a high finding. The QS recommends; the Engineer certifies.
Demo mode: the engine's LiteLLM mock answers (no model, no key).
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


calc = _load("qs_mvc_calc_tool", "calc.py")
ACCEPT_LINE = "Ready for the Engineer to certify."
FOOTER = "Replay · synthetic data · researched summary, not a certificate"
OPTIONS = ["Accept", "Amend quantity", "Reject line", "Send back"]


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
    norm = ctx.results.get("normalise")
    if norm:
        return norm["bundle"]
    return ctx.input.get("bundle") or calc.load_fixture_bundle()


def _fmt(c: int) -> str:
    return calc.eur(c)[1:]


def _summary_data(r: dict) -> dict:
    h = r["heads"]["recommended"]
    return {
        "recommended": _fmt(r["amount_due_recommended_cents"]), "claimed": _fmt(r["amount_due_claimed_cents"]),
        "difference": _fmt(r["difference_cents"]), "gross_recommended": _fmt(h["gross"]),
        "works_recommended": _fmt(h["measured_works"]), "variations_recommended": _fmt(h["variations"]),
        "materials_recommended": _fmt(h["materials_on_site"]), "retention_recommended": _fmt(h["retention"]),
        "previous_net": _fmt(r["previous_certified_net_cents"]),
        "disagreed": "; ".join(f"{g['id']} {g['formula']} gap {_fmt(g['gap_cents'])}" for g in r["gap_lines"]) or "none",
    }


class MonthlyValuationCheck(Tool):
    id = "qs-office.monthly-valuation-check"
    department = "qs-office"
    signoff_by = "Quantity surveyor"
    name = "Monthly valuation check"
    starred = True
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

    # --- steps -------------------------------------------------------------
    def get_data(self, ctx: RunContext) -> str:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        p = b["project"]
        data = {"application_no": p["application_no"], "project": p["project"], "valuation_date": p["valuation_date"],
                "previous_certificate_no": p["previous_certificate_no"], "works_rows": len(b["works"]),
                "variation_rows": len(b["variations"]), "materials_rows": len(b["materials"])}
        text = ctx.llm("get_data", data)
        return text

    def normalise(self, ctx: RunContext) -> dict:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        issues = []
        for head, key, qty in (("works", "item", "measured_qty"), ("variations", "vo_id", "measured_or_agreed_qty"),
                               ("materials", "mos_id", "inspected_qty")):
            ids = [r.get(key, "").strip() for r in b[head]]
            for i, r in zip(ids, b[head]):
                if not i:
                    issues.append(f"{head}: row without an id is not matched")
                if not r.get("unit", "").strip():
                    issues.append(f"{head} {i}: no unit; units are compared, not guessed")
                if not str(r.get(qty, "")).strip():
                    issues.append(f"{head} {i}: no measured or inspected quantity")
            dup = {i for i in ids if i and ids.count(i) > 1}
            issues += [f"{head}: duplicate id {d} is listed, not joined" for d in sorted(dup)]
        for i in issues:
            ctx.finding(Finding("medium", "Normalise: unmatched or incomplete line", i))
        return {"bundle": b, "issues": issues, "works_rows": len(b["works"]),
                "variation_rows": len(b["variations"]), "materials_rows": len(b["materials"])}

    def study(self, ctx: RunContext) -> str:
        n = ctx.results["normalise"]
        # Study sees only quantity differences that code can state without computing a value.
        diffs = []
        for head, key, cq, mq in (("works", "item", "claimed_qty", "measured_qty"),
                                  ("variations", "vo_id", "claimed_qty", "measured_or_agreed_qty"),
                                  ("materials", "mos_id", "claimed_qty", "inspected_qty")):
            for r in n["bundle"][head]:
                if calc.D(r[cq]) != calc.D(r[mq]):
                    diffs.append(f"{r[key]} claimed {r[cq]} against measured {r[mq]}")
        lines = "; ".join(n["issues"] + diffs) or "none"
        return _draft(ctx, "study", {"issue_lines": lines}, None, f"Issues for the QS: {lines}.")

    def calculate(self, ctx: RunContext) -> dict:
        r = calc.compute_valuation(_bundle(ctx))
        if r["difference_cents"] > 0:
            ctx.finding(Finding("high", "Application exceeds the recommended amount",
                                f"Claimed amount due {calc.eur(r['amount_due_claimed_cents'])}; recommended "
                                f"{calc.eur(r['amount_due_recommended_cents'])}; difference {calc.eur(r['difference_cents'])}."))
        for g in r["gap_lines"]:
            ctx.finding(Finding("medium", f"Claimed above measured: {g['id']}", f"{g['formula']} = {calc.eur(g['gap_cents'])} gross."))
        if any(l["recommended_cents"] for l in r["materials"]):
            ctx.finding(Finding("info", "Materials on site: title or security not checked",
                                "Assumed satisfied (project rule). Code does not prove title."))
        return r

    def check(self, ctx: RunContext) -> dict:
        r = ctx.results["calculate"]
        failures = calc.check_valuation(r)
        for f in failures:
            ctx.finding(Finding("high", "Check failed", f))
        return {"ok": not failures, "failures": failures,
                "identities": ["heads add to gross", "gross − retention = net", "claimed − recommended = difference",
                               "gap lines after retention = difference"]}

    def summary(self, ctx: RunContext) -> str:
        r = ctx.results["calculate"]
        data = _summary_data(r)
        fallback = (f"Recommended amount due €{data['recommended']}; claimed €{data['claimed']}; difference €{data['difference']}. "
                    f"Disagreed lines: {data['disagreed']}. Draft for the QS; the Engineer certifies.")
        return _draft(ctx, "summary", data, r, fallback)

    def produce_output(self, ctx: RunContext) -> dict:
        if not ctx.results["check"]["ok"]:
            raise calc.CalcRefusal("check failed; no draft record is produced")
        return calc.build_record(ctx.results["calculate"], _bundle(ctx)["project"])

    def signoff(self, ctx: RunContext) -> SignOff:
        r, rec = ctx.results["calculate"], ctx.results["produce-output"]
        h = r["heads"]
        shows = {
            "recommended_amount_due": calc.eur(rec["recommended_amount_due_cents"]),
            "claimed_amount_due": calc.eur(rec["claimed_amount_due_cents"]),
            "difference": calc.eur(rec["difference_cents"]),
            "heads_recommended": {k: calc.eur(v) for k, v in h["recommended"].items()},
            "heads_claimed": {k: calc.eur(v) for k, v in h["claimed"].items()},
            "previous_certified_net": calc.eur(rec["previous_certified_net_cents"]),
            "disagreed_lines": [{"line": g["id"], "formula": g["formula"], "gap": calc.eur(g["gap_cents"])} for g in r["gap_lines"]],
            "draft_summary": ctx.results["summary"],
            "caveat": "Replay of one precomputed run. The engine is not live. Nothing is sent and no certificate is issued.",
            "footer": FOOTER,
        }
        return SignOff("Quantity surveyor: review the recommended amount due and the line differences. "
                       "You recommend; the Engineer certifies.", shows=shows, options=list(OPTIONS))

    def record(self, ctx: RunContext) -> dict:
        choice = ctx.answers.get("signoff")
        rec = dict(ctx.results["produce-output"])
        if choice == "Accept":
            rec.update(status="accepted_by_qs", note=ACCEPT_LINE + " Not a certificate and not a payment notice.")
        elif choice == "Send back":
            rec.update(status="sent_back", note="Draft sent back; nothing accepted.")
        elif choice in OPTIONS:
            rec.update(status="needs_rework", note=f"QS chose: {choice}. The draft is not accepted and is not recomputed in this demo.")
        else:
            rec.update(status="draft", note="Awaiting QS sign-off.")
        rec["decision"] = choice
        return rec
