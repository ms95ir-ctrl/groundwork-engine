"""contracts.delay-claim-build-up: steps follow spec 03. Code computes dates, EOT and money; a person reviews."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from engine.contract import Finding, RunContext, SignOff, Step, Tool  # noqa: E402
from lib import common as C  # noqa: E402

calc = C.load("delay-claim-build-up", "calc")


class DelayClaimBuildUp(Tool):
    id = "contracts.delay-claim-build-up"
    department = "contracts"
    name = {"change-register":"Change register","notice-deadline-tracking":"Notice deadline tracking","delay-claim-build-up":"Delay claim build-up"}["delay-claim-build-up"]
    starred = False
    status = "spec"
    signoff_by = "Claims lead"

    def get_data(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "delay-claim-build-up", "gather", {"event": ctx.input["event"]["event_id"], "desk_date": ctx.input["desk_date"]}))
        for m in out.get("missing", []):
            ctx.finding(Finding("low", f"Missing: {m}", "Not filled in; the matching line is 'not calculated'."))
        return out

    def normalise(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        return C.json_from(C.ask(ctx, "delay-claim-build-up", "normalise", {"case_input": ctx.input["case_input"]}))

    def study(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "delay-claim-build-up", "study", {"event": ctx.input["event"]}))
        if out.get("method") != calc.METHOD:
            ctx.finding(Finding("high", "Method not authorised by the pack", f"{out.get('method')} replaced by {calc.METHOD}."))
            out["method"] = calc.METHOD
        return out

    def calculate(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        r = calc.calculate_case(ctx.input["programme_csv"], ctx.input["event"], ctx.input["cost_rates_csv"], ctx.input["site_records_csv"],
                                ctx.input["case_input"].get("calendar_notes"))
        ti = r["time_impact"]
        if ti["status"] == "calculated":
            ctx.finding(Finding("high" if ti["eot_working_days"] >= 10 else "medium", f"Impacted completion {ti['eot_working_days']} working days after planned",
                                f"planned {ti['planned_completion']}, impacted {ti['impacted_completion']} (coded, example dates)."))
        else:
            ctx.finding(Finding("high", "Time impact not calculated", ti["reason"]))
        for l in r["cost_lines"]:
            if l["amount_eur"] == calc.NC:
                ctx.finding(Finding("medium", f"{l['line']}: not calculated", l["basis"]))
            elif l.get("record_days") is not None and l["record_days"] < l["window_days"]:
                ctx.finding(Finding("medium", f"{l['line']}: site records for {l['record_days']} of {l['window_days']} event days",
                                    "Only recorded days are priced. The other days need records before they can be claimed."))
        ctx.finding(Finding("info", "Concurrent delay not assessed", "The pack applies no concurrency rule."))
        ctx.finding(Finding("info", "Notice status", ctx.input["case_input"].get("notice_status", "not given")))
        return r

    def check(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        calc_res = ctx.results["calculate"]
        chk = calc.check_case(calc_res, ctx.input["programme_csv"])
        if not chk.get("ok"):
            ctx.finding(Finding("high", "Check log: replay failed", str(chk)))
        for w in chk.get("weak_records") or calc.weak_records(calc_res):
            ctx.finding(Finding("medium", "Weak record",
                                f"{w}. The agent flags a weak record; the coded numbers are not changed."))
        for h in calc.rule_findings(calc_res, ctx.input["event"], ctx.input["programme_csv"], ctx.input["site_records_csv"],
                                    ctx.input["case_input"].get("notice_status", ""), ctx.input["desk_date"]):
            ctx.finding(Finding(h["severity"], h["title"], h["detail"], h["code"]))  # brief F rules, computed in code
        return chk

    def produce(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        r = ctx.results["calculate"]
        inp = ctx.input["case_input"]
        pack = calc.render_case(r, {**inp, "stated_in": ctx.input["event"].get("stated_in", [])}, ctx.input["desk_date"], ctx.input["timezone"],
                                ctx.input.get("example_dates", True))
        text = C.ask(ctx, "delay-claim-build-up", "draft_case", {"result": r, "event": ctx.input["event"], "desk_date": ctx.input["desk_date"], "timezone": ctx.input["timezone"]})
        bad = C.unsupported_figures(text, r, ctx.input["desk_date"], ctx.input["event"])
        src = "agent (figure check passed)"
        if bad:
            ctx.finding(Finding("high", "Draft quoted figures not in the code result", f"{sorted(bad)}; withheld."))
            text, src = "Draft withheld: it quoted figures that are not in the coded result.", "withheld"
        return {"case_pack": pack, "draft_case_header": text, "draft_source": src, "case_json": r,
                "disclaimer": calc.DISCLAIMER, "legal_sources": C.LEGAL_SOURCES}

    def review(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "delay-claim-build-up")  # a resumed run rebuilds ctx.input from the stored input only
        a = C.answered(ctx, "review")
        if a:
            return {"answer": a, "note": "ready to issue is not a transmission; sending stays a director decision"}
        p = ctx.results["produce"]
        return SignOff("Claims lead: ready to issue, needs more records, or do not issue? You may reject the method, calendar or an activity link (the run is redone); you may not type over a coded figure.",
                       shows={"case_pack": p["case_pack"], "check_log": ctx.results["check"], "draft_case_header": p["draft_case_header"],
                              "method": calc.METHOD, "calendar": calc.CALENDAR, "disclaimer": p["disclaimer"], "legal_sources": p["legal_sources"]},
                       options=["ready_to_issue", "needs_more_records", "do_not_issue"])

    def steps(self) -> list[Step]:
        return [Step("get_data", "Get data", "agent", self.get_data),
                Step("normalise", "Normalise", "agent", self.normalise),
                Step("study", "Study", "agent", self.study),
                Step("calculate", "Calculate in code", "code", self.calculate),
                Step("check", "Check", "code", self.check),
                Step("produce", "Produce output", "agent", self.produce),
                Step("review", "Claims lead review", "human", self.review)]
