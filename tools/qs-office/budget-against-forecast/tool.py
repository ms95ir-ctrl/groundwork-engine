"""qs-office.budget-against-forecast. Steps follow the spec's step table (PR #71).

Code computes every figure (calc.py). Agent steps only quote data they are given; a draft with an
unsupported figure is replaced by code-built wording. The commercial manager decides which forecast to believe.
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


calc = _load("qs_baf_calc_tool", "calc.py")
FOOTER = "Replay · synthetic data · researched summary, not a revised budget"
OPTIONS = ["Accept commitment forecast", "Substitute forecast", "Accept risks", "Drop risks", "Send back"]



def _fmt(c: int) -> str:
    return calc.eur(c)[1:]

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
    p = _bundle(ctx).get("project", {})
    toks = {str(p.get("cutoff_date", ""))} | set(str(p.get("cutoff_date", "")).split("-"))
    n = ctx.results.get("normalise", {})
    toks |= {str(n.get("package_rows")), str(n.get("risk_rows"))}
    return toks


class BudgetAgainstForecast(Tool):
    id = "qs-office.budget-against-forecast"
    department = "qs-office"
    signoff_by = "Commercial manager"
    name = "Budget against forecast"
    starred = False
    status = "replay"  # runs end to end in demo mode (mock model), not live

    def steps(self) -> list[Step]:
        return [
            Step("get-data", "Get data", "agent", self.get_data),
            Step("normalise", "Normalise", "code", self.normalise),
            Step("study", "Study", "agent", self.study),
            Step("calculate", "Calculate in code", "code", self.calculate),
            Step("check", "Check", "code", self.check),
            Step("summary", "Draft summary for the commercial manager", "agent", self.summary),
            Step("produce-output", "Produce output", "code", self.produce_output),
            Step("signoff", "Commercial manager sign-off", "human", self.signoff),
            Step("record", "Record the decision", "code", self.record),
        ]

    def get_data(self, ctx: RunContext) -> str:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        return ctx.llm("get_data", {"project": b["project"]["project"], "cutoff_date": b["project"]["cutoff_date"],
                                    "package_rows": len(b["packages"]), "risk_rows": len(b["risks"])})

    def normalise(self, ctx: RunContext) -> dict:
        b = ctx.input.get("bundle") or calc.load_fixture_bundle()
        issues = []
        ids = [r.get("package", "").strip() for r in b["packages"]]
        for i, r in zip(ids, b["packages"]):
            if not i:
                issues.append("a package row has no id and is not matched")
            if ids.count(i) > 1:
                issues.append(f"duplicate package {i} is listed, not merged")
            if not (r.get("progress_basis") or "").strip():
                issues.append(f"{i}: no progress basis")
            if calc.eur_to_cents(r["committed_eur"]) > calc.eur_to_cents(r["budget_eur"]):
                issues.append(f"{i}: commitment above budget")
            if calc.eur_to_cents(r["invoiced_eur"]) > calc.eur_to_cents(r["committed_eur"]):
                issues.append(f"{i}: invoices above commitment")
            if calc.eur_to_cents(r["invoiced_eur"]) == 0 and calc.eur_to_cents(r["committed_eur"]) == 0:
                issues.append(f"{i}: no invoice and no commitment")
        for r in b["risks"]:
            if r.get("status") != "unaccepted":
                issues.append(f"risk {r['risk_id']}: status {r.get('status')!r}; check whether it should already be in the commitment")
        for i in issues:
            ctx.finding(Finding("medium" if "above" in i else "low", "Normalise: data issue", i))
        return {"bundle": b, "issues": sorted(set(issues)), "package_rows": len(b["packages"]), "risk_rows": len(b["risks"])}

    def study(self, ctx: RunContext) -> str:
        lines = "; ".join(ctx.results["normalise"]["issues"]) or "none"
        return _draft(ctx, "study", {"issue_lines": lines}, None, f"Issues for the commercial manager: {lines}.")

    def calculate(self, ctx: RunContext) -> dict:
        r = calc.compute_forecast(_bundle(ctx))
        for p in r["packages"]:
            if p["flag"]:
                ctx.finding(Finding("medium", f"Forecast divergence: {p['package']}",
                                    f"|EAC_commit − EAC_cpi| / budget = {p['divergence']} (≥ 10%). EAC_commit {calc.eur(p['eac_commit_cents'])}, "
                                    f"EAC_cpi {calc.eur(p['eac_cpi_cents'])}."))
            if p["vac_commit_cents"] < 0:
                ctx.finding(Finding("high", f"Commitment-based overrun: {p['package']}",
                                    f"VAC_commit {calc.eur(p['vac_commit_cents'])} (EAC_commit {calc.eur(p['eac_commit_cents'])} "
                                    f"against budget {calc.eur(p['budget_cents'])})."))
            if p["cpi"] is None:
                ctx.finding(Finding("low", f"CPI refused: {p['package']}", "Invoiced is zero; CPI and the CPI forecast are refused, not invented."))
        for k in r["risks"]:
            ctx.finding(Finding("info", f"Risk {k['risk_id']} unaccepted", f"Full allowance {calc.eur(k['allowance_cents'])}; outside EAC_commit until accepted."))
        return r

    def check(self, ctx: RunContext) -> dict:
        failures = calc.check_forecast(ctx.results["calculate"])
        for f in failures:
            ctx.finding(Finding("high", "Check failed", f))
        return {"ok": not failures, "failures": failures,
                "identities": ["EAC = invoiced + ETC", "VAC = budget − EAC", "package totals add"]}

    def summary(self, ctx: RunContext) -> str:
        r = ctx.results["calculate"]
        t = r["totals"]
        data = {"eac_commit": _fmt(t["eac_commit_cents"]), "budget": _fmt(t["budget_cents"]), "vac_commit": calc.eur(t["vac_commit_cents"]),
                "eac_cpi": "refused" if t["eac_cpi_cents"] is None else _fmt(t["eac_cpi_cents"]),
                "flagged": "; ".join(f"{p['package']} {p['divergence']}" for p in r["packages"] if p["flag"]) or "none",
                "risks": _fmt(t["risks_cents"]), "eac_with_risks": _fmt(t["eac_commit_with_risks_cents"])}
        fallback = (f"Commitment-based EAC €{data['eac_commit']} against budget €{data['budget']}; VAC {data['vac_commit']}. "
                    f"Flagged: {data['flagged']}. Draft for the commercial manager.")
        return _draft(ctx, "summary", data, r, fallback)

    def produce_output(self, ctx: RunContext) -> dict:
        if not ctx.results["check"]["ok"]:
            raise calc.CalcRefusal("check failed; no draft report is produced")
        r = ctx.results["calculate"]
        return {"status": "draft", "project": _bundle(ctx)["project"]["project"], "cutoff_date": _bundle(ctx)["project"]["cutoff_date"],
                "packages": r["packages"], "risks": r["risks"], "totals": r["totals"], "flagged": r["flagged"],
                "notice": "Draft cost report. Not a revised budget and not an instruction."}

    def signoff(self, ctx: RunContext) -> SignOff:
        r = ctx.results["calculate"]
        t = r["totals"]
        e = lambda c: None if c is None else calc.eur(c)
        shows = {
            "portfolio": {"budget": e(t["budget_cents"]), "committed": e(t["committed_cents"]), "invoiced": e(t["invoiced_cents"]),
                          "ev": e(t["ev_cents"]), "eac_commit_recommended": e(t["eac_commit_cents"]),
                          "eac_cpi_comparison_only": e(t["eac_cpi_cents"]), "vac_commit": e(t["vac_commit_cents"])},
            "packages": [{"package": p["package"], "budget": e(p["budget_cents"]), "committed": e(p["committed_cents"]),
                          "invoiced": e(p["invoiced_cents"]), "progress": p["progress_text"], "ev": e(p["ev_cents"]),
                          "eac_commit": e(p["eac_commit_cents"]), "eac_cpi": e(p["eac_cpi_cents"]),
                          "vac_commit": e(p["vac_commit_cents"]), "flag": p["divergence"] if p["flag"] else None} for p in r["packages"]],
            "risks_unaccepted": [{"risk": k["risk_id"], "full_allowance": e(k["allowance_cents"]), "status": k["status"]} for k in r["risks"]],
            "totals_with_both_risks": {"eac_commit": e(t["eac_commit_with_risks_cents"]), "etc_commit": e(t["etc_commit_with_risks_cents"]),
                                       "vac_commit": e(t["vac_commit_with_risks_cents"])},
            "draft_summary": ctx.results["summary"],
            "caveat": "Replay of one precomputed run. The engine is not live. Nothing is sent and no budget is changed.",
            "footer": FOOTER,
        }
        return SignOff("Commercial manager: choose the forecast you believe and accept or drop each risk line. "
                       "Code does not average the two forecasts.", shows=shows, options=list(OPTIONS))

    def record(self, ctx: RunContext) -> dict:
        choice = ctx.answers.get("signoff")
        rec = dict(ctx.results["produce-output"])
        if choice == "Accept commitment forecast":
            rec.update(status="accepted_by_commercial_manager", note="Commitment-based forecast accepted as the draft recommendation. Not a revised budget.")
        elif choice == "Send back":
            rec.update(status="sent_back", note="Draft sent back; nothing accepted.")
        elif choice in OPTIONS:
            rec.update(status="needs_rework", note=f"Commercial manager chose: {choice}. Not recomputed in this demo.")
        else:
            rec.update(status="draft", note="Awaiting commercial manager sign-off.")
        rec["decision"] = choice
        return rec
