"""contracts.change-register: steps follow spec 01. Code calculates (calc.py), the agent drafts, a person decides."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from engine.contract import Finding, RunContext, SignOff, Step, Tool  # noqa: E402
from lib import common as C  # noqa: E402

calc = C.load("change-register", "calc")


def source_dates(source_texts: dict) -> dict:
    """Per source id: the first date the text states, as ISO (code reads it; the model only copies it).
    'not given' when the text states none. Long dates ('12 February 2026') and ISO dates are read."""
    out = {}
    for sid, text in sorted(source_texts.items()):
        m, iso = C._LONG.search(text), C._ISO.search(text)
        found = None
        if m and (not iso or m.start() < iso.start()):
            found = C._iso(int(m.group(3)), C.MONTHS.index(m.group(2)) + 1, int(m.group(1)))
        elif iso:
            found = C._iso(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        out[sid] = found or "not given"
    return out


class ChangeRegister(Tool):
    id = "contracts.change-register"
    department = "contracts"
    name = {"change-register":"Change register","notice-deadline-tracking":"Notice deadline tracking","delay-claim-build-up":"Delay claim build-up"}["change-register"]
    starred = False
    status = "spec"
    signoff_by = "Commercial manager"

    # -- agent steps (model may only quote what it is given) ---------------------------------
    def get_data(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        texts = ctx.input["source_texts"]
        # the prompt asks for a date, type and file per source: the texts and the code-read dates are the step's own data
        out = C.json_from(C.ask(ctx, "change-register", "gather", {"files": sorted(texts), "desk_date": ctx.input["desk_date"],
                                                                 "source_texts": texts, "source_dates": source_dates(texts)}))
        for m in out.get("missing", []):
            ctx.finding(Finding("low", "Source missing", f"{m} could not be opened; not guessed."))
        return out

    def normalise(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "change-register", "normalise", {"source_texts": ctx.input["source_texts"], "rates_csv": ctx.input["rates_csv"],
                                                                   # the prompt asks the model to copy these three into its output, so they must be in its data
                                                                   "desk_date": ctx.input["desk_date"], "timezone": ctx.input["timezone"],
                                                                   "example_dates": ctx.input.get("example_dates", True)}))
        rates = calc.load_rates(ctx.input["rates_csv"])
        # code assigns change_id (and fills ISO source dates); a model "not given" / missing / colliding id is not used
        out["candidates"] = calc.repair_candidates(out.get("candidates") or [],
                                                   source_dates=source_dates(ctx.input["source_texts"]),
                                                   rates=rates, register=ctx.input.get("register") or [])
        return out

    def study(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        raw = C.json_from(C.ask(ctx, "change-register", "study", {"candidates": ctx.results["normalise"]["candidates"], "register": ctx.input.get("register", [])}))
        return calc.repair_study(raw, ctx.results["normalise"]["candidates"])  # join on code-derived ids

    # -- code steps -----------------------------------------------------------------------------
    def calculate(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        cands = calc.repair_candidates(ctx.results["normalise"].get("candidates") or [],
                                       source_dates=source_dates(ctx.input["source_texts"]),
                                       rates=calc.load_rates(ctx.input["rates_csv"]),
                                       register=ctx.input.get("register") or [])
        ctx.results["normalise"]["candidates"] = cands  # later steps (check, findings) join on the same ids
        res = calc.calculate_register(cands, ctx.input["rates_csv"], ctx.input["productivity_csv"],
                                      source_dates=source_dates(ctx.input["source_texts"]),
                                      register=ctx.input.get("register") or [])
        for r in res["rows"]:
            if r["amount_eur"]:
                ctx.finding(Finding("info", f"{r['change_id']} ready for pursue / do-not-pursue decision",
                                    f"{r['amount_eur']} EUR, {r['duration_wd']} working days (coded)."))
            else:
                ctx.finding(Finding("medium", f"{r['change_id']} has no coded estimate",
                                    f"not calculated — {r['amount_reason']}."))
        return res

    def check(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        chk = calc.check_register(ctx.results["calculate"], ctx.results["normalise"]["candidates"],
                                  ctx.input["rates_csv"], ctx.input["productivity_csv"])
        if not chk["arithmetic_replay_matches"]:
            ctx.finding(Finding("high", "Arithmetic replay differs", "; ".join(chk["replay_differences"])))
        for d in chk["duplicate_sources"]:
            ctx.finding(Finding("low", "Duplicate source", d))
        for u in chk["unit_mismatches"]:
            ctx.finding(Finding("low", "Unit mismatch", f"{u}: not converted by guess"))
        for h in calc.rule_findings(ctx.results["normalise"]["candidates"], ctx.input["source_texts"], ctx.input["desk_date"]):
            ctx.finding(Finding(h["severity"], h["title"], h["detail"], h["code"]))  # brief F rules, computed in code
        return chk

    # -- agent drafts, code locks figures -----------------------------------------------------------
    def produce(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        res = ctx.results["calculate"]
        table = calc.render_register(res, ctx.input["desk_date"], ctx.input["timezone"], ctx.input.get("example_dates", True))
        note = C.ask(ctx, "change-register", "narrative", {"rows": res["rows"], "total_eur": res["total_eur"], "check": ctx.results["check"]})
        bad = C.unsupported_figures(note, res, ctx.input["desk_date"])
        source = "agent"
        if bad:
            ctx.finding(Finding("high", "Agent note quoted figures not in the code result", f"{sorted(bad)}; replaced by code text."))
            note, source = ("Coded first estimates are shown in the table. Rows with 'not calculated' have no estimate. "
                            "The commercial manager decides."), "code-fallback"
        sheets = {r["change_id"]: calc.estimate_sheet(r, ctx.input["desk_date"]) for r in res["rows"] if r["status"] == "estimate_ready"}
        return {"register_table": table, "note": note, "note_source": source, "estimate_sheets": sheets,
                "register_json": res, "disclaimer": calc.DISCLAIMER}

    def decision(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "change-register")  # a resumed run rebuilds ctx.input from the stored input only
        a = C.answered(ctx, "decision")
        if a:
            return {"answer": a, "note": "pursue does not send a notice, start a delay claim or amend the contract"}
        p = ctx.results["produce"]
        return SignOff("Commercial manager: decide per row — pursue, do not pursue, or need more information?",
                       shows={"register": p["register_table"], "agent_note": p["note"], "check_log": ctx.results["check"],
                              "recommended_status": {r["change_id"]: ("pursue (agent suggestion)" if r["status"] == "estimate_ready" else "need more information")
                                                     for r in p["register_json"]["rows"]},
                              "sources": {r["change_id"]: r["sources"] for r in p["register_json"]["rows"]},
                              "disclaimer": p["disclaimer"]},
                       options=["pursue", "do_not_pursue", "need_more_information"])

    def steps(self) -> list[Step]:
        return [Step("get_data", "Get data", "agent", self.get_data),
                Step("normalise", "Normalise", "agent", self.normalise),
                Step("study", "Study", "agent", self.study),
                Step("calculate", "Calculate in code", "code", self.calculate),
                Step("check", "Check", "code", self.check),
                Step("produce", "Produce output", "agent", self.produce),
                Step("decision", "Commercial manager decision", "human", self.decision)]
