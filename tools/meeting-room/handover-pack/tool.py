"""Handover pack (spec PR #57). Code ages/sorts/counts; the agent drafts; the outgoing manager confirms."""
import importlib.util
import json
import pathlib

from engine.contract import Finding, SignOff, Step, Tool

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_handover_calc_tool", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

CONFIRM, HANDED, MISSING = "Confirm pack", "Mark item handed to someone else", "Note missing document"
USUAL_REGISTERS = ("RFI", "NCR", "Submittal", "Variation proposal", "Early warning")
# The early-warning register is an NEC term. VOB/B has none (concerns are raised as a Bedenkenanzeige, VOB/B § 4 (3),
# in the correspondence), so on a VOB/B contract its absence is not reported.
NOT_IN_FORM = {"VOB/B": ("Early warning",)}


def usual_registers(contract_form: str | None) -> tuple[str, ...]:
    drop = {r for form, regs in NOT_IN_FORM.items() if form.lower() in str(contract_form or "").lower() for r in regs}
    return tuple(r for r in USUAL_REGISTERS if r not in drop)


class HandoverPack(Tool):
    id = "meeting-room.handover-pack"
    department = "meeting-room"
    signoff_by = "Outgoing manager"

    @staticmethod
    def _inp(ctx):
        i = ctx.input or {}
        g = lambda k: i.get(k) if i.get(k) is not None else DEMO[k]
        return g("registers"), g("as_of"), g("package"), g("expected_deliverables"), g("documents"), g("quotes")

    def steps(self):
        def get_data(ctx):
            regs, as_of, pkg, *_ = self._inp(ctx)
            summary = {k: len(v) for k, v in regs.items()}
            missing = [r for r in usual_registers((ctx.input or {}).get("contract_form")) if r not in regs]
            for r in missing:
                ctx.finding(Finding("low", f"Register not in the file: {r}",
                                    "Outgoing manager decides: continue with 'not found' or exclude."))
            return {"registers": summary, "missing_registers": missing,
                    "draft": ctx.llm("get_data", {"package": pkg, "registers": summary})}

        def normalise(ctx):
            regs, *_ = self._inp(ctx)
            statuses = sorted({r["status"] for rows in regs.values() for r in rows})
            return {"statuses_seen": statuses, "draft": ctx.llm("normalise", {"statuses": statuses})}

        def study(ctx):
            regs, *_ = self._inp(ctx)
            return ctx.llm("study", {"registers": {k: [r["id"] for r in v] for k, v in regs.items()}})

        def calculate(ctx):
            regs, as_of, pkg, exp, *_ = self._inp(ctx)
            p = calc.build_pack(regs, as_of, exp, pkg)
            p["cover_line"] = calc.cover_line(p["counts"], pkg, as_of)
            return p

        def check(ctx):
            _regs, _a, _p, _e, docs, quotes = self._inp(ctx)
            p = ctx.results["calculate"]
            ok, bad = calc.verify_quotes(p, quotes, docs)
            for b in bad:
                ctx.finding(Finding("medium", f"Cited text failed for {b['id']}", b["reason"] + " (shown as not found)"))
            for r in p["open_overdue"]:
                sev = "high" if r["overdue_days"] >= 21 else "medium"
                ctx.finding(Finding(sev, f"{r['id']} overdue {r['overdue_days']} days",
                                    f"{r['register']}, due {r['due']}, owner {r['owner']}."))
            for u in p["closure_unsupported"]:
                ctx.finding(Finding("high", f"Closed item {u['id']} stays closed only if the register date supports it",
                                    f"{u['reason']} ({u['register']}); not treated as closed."))
            for r in p["open_no_due"]:
                ctx.finding(Finding("low", f"{r['id']} open with no due date", f"Aged {r['age_days']} days."))
            for nf in p["not_found"]:
                ctx.finding(Finding("medium", f"Expected document not found: {nf['item']}", nf["source"]))
            return {"verified_quotes": ok, "failed": bad}

        def produce(ctx):
            p = ctx.results["calculate"]
            data = {"cover_line": p["cover_line"], "open_overdue": p["open_overdue"], "open_no_due": p["open_no_due"],
                    "not_found": p["not_found"], "recently_closed": p["recently_closed"]}
            text = ctx.llm("produce", data)
            bad = calc.foreign_numbers(text, data)
            if bad:
                ctx.finding(Finding("high", "Cover draft contains figures not in the code result", ", ".join(bad)))
            return text

        def outgoing_manager_confirms(ctx):
            regs, as_of, pkg, *_ = self._inp(ctx)
            p = ctx.results["calculate"]
            q = ctx.results["check"]["verified_quotes"]
            withq = lambda rows: [{**r, "verified_quote": q.get(r["id"], "not found")} for r in rows]
            return SignOff("Is this pack a fair handover list? Confirmation does not close any item.",
                           shows={"cover_line": p["cover_line"], "open_overdue": withq(p["open_overdue"]),
                                  "open_no_due": withq(p["open_no_due"]), "not_found": p["not_found"],
                                  "recently_closed": withq(p["recently_closed"]), "cover_draft": ctx.results["produce"]},
                           options=[CONFIRM, HANDED, MISSING])

        return [Step("get_data", "Get data (ai)", "agent", get_data),
                Step("normalise", "Normalise (ai)", "agent", normalise),
                Step("study", "Study (ai)", "agent", study),
                Step("calculate", "Calculate in code (calculated by code)", "code", calculate),
                Step("check", "Check cited text (calculated by code)", "code", check),
                Step("produce", "Produce output (ai)", "agent", produce),
                Step("outgoing_manager_confirms", "Outgoing manager confirms pack", "human", outgoing_manager_confirms)]
