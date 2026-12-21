"""contracts.notice-deadline-tracking (star): steps follow spec 02, plus a person gate on the awareness date.

Fail closed: calculate() gets no confirmed event until a person answers `confirm` on confirm_awareness.
A computed deadline is an aid for the director, never a legal determination: every output says so.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from engine.contract import Finding, RunContext, SignOff, Step, Tool  # noqa: E402
from lib import common as C  # noqa: E402

calc = C.load("notice-deadline-tracking", "calc")
LEGAL = C.LEGAL_SOURCES


class NoticeDeadlineTracking(Tool):
    id = "contracts.notice-deadline-tracking"
    department = "contracts"
    name = {"change-register":"Change register","notice-deadline-tracking":"Notice deadline tracking","delay-claim-build-up":"Delay claim build-up"}["notice-deadline-tracking"]
    starred = True
    status = "replay"
    signoff_by = "Director"

    def get_data(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "notice-deadline-tracking", "gather", {"sources": sorted(ctx.input["source_texts"]),
                                             "rule_packs": sorted(ctx.input["rule_packs"]), "desk_date": ctx.input["desk_date"],
                                             "timezone": ctx.input["timezone"]}))  # the prompt asks for desk_date and timezone back
        loaded = set(out.get("rule_packs_loaded", []))
        out["rule_packs_loaded"] = sorted(loaded & set(ctx.input["rule_packs"]))  # code: only packs that really exist
        return out

    def normalise(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "notice-deadline-tracking", "normalise", {"events_csv": ctx.input["events_csv"], "source_texts": ctx.input["source_texts"],
                                                                         # the prompt asks the model to copy these three into its output, so they must be in its data
                                                                         "desk_date": ctx.input["desk_date"], "timezone": ctx.input["timezone"],
                                                                         "example_dates": ctx.input.get("example_dates", True)}))
        for e in out["events"]:
            d = C.parse_iso(e.get("awareness_date"))
            e["awareness_date_valid"] = d is not None
            e["awareness_stated"] = bool((e.get("awareness_stated_in") or "").strip())
            text = ctx.input["source_texts"].get(e["awareness_stated_in"].split(" ")[0] if e["awareness_stated"] else "", None)
            if text is None:
                e["source_check"] = "source text not in file set"
                ctx.finding(Finding("low", f"{e['event_id']}: source text not in file set",
                                    f"Awareness date {e['awareness_date']} is taken from events.csv; the cited source text was not provided."))
            elif d and any(x == d.isoformat() for x in C.figures_in(text)):
                e["source_check"] = "awareness date found in source text"
            else:
                e["source_check"] = "awareness date NOT found in source text"
                ctx.finding(Finding("high", f"{e['event_id']}: awareness date not found in cited source", "A person must correct or confirm."))
        return out

    def study(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        out = C.json_from(C.ask(ctx, "notice-deadline-tracking", "study", {"events": ctx.results["normalise"]["events"]}))
        packs = ctx.input["rule_packs"]
        for e in ctx.results["normalise"]["events"]:
            p = packs.get(e["rule_pack"])
            if p is not None and "obligation" in p:
                ctx.finding(Finding("info", f"{e['event_id']}: obligation has no fixed day count",
                                    f"{p['obligation']}; no deadline is calculated."))
        return out

    def confirm_awareness(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        a = C.answered(ctx, "confirm_awareness")
        if a:
            return {"answer": a, "by": ctx.input.get("confirmed_by", "person (answer supplied to the run)")}
        ev = ctx.results["normalise"]["events"]
        return SignOff("Confirm each awareness date below? No deadline is calculated until you confirm.",
                       shows={"events": [{"event": e["event_id"], "description": e["description"], "awareness_date": e["awareness_date"],
                                          "stated_in": e["awareness_stated_in"], "stated_in_a_source": e["awareness_stated"],
                                          "source_check": e["source_check"], "rule_pack": e["rule_pack"],
                                          "notice_already_sent": e.get("notice_already_sent")} for e in ev],
                              "disclaimer": calc.DISCLAIMER, "example_dates": calc.EXAMPLE_LABEL},
                       options=["confirm", "correct", "reject"])

    def calculate(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        ans = ctx.results["confirm_awareness"]["answer"]
        events = ctx.results["normalise"]["events"]
        confirmed = {e["event_id"] for e in events} if ans == "confirm" else set()
        if not confirmed:
            ctx.finding(Finding("medium", "No deadline calculated", f"Awareness dates were not confirmed (answer: {ans})."))
        sheet = calc.compute_sheet(events, ctx.input["rule_packs"], ctx.input["desk_date"], confirmed, ctx.input.get("example_dates", True))
        for c in sheet["clocks"]:
            tag = f"{c['event_id']} {c['clock']}"
            if c["status"] == "past_coded_deadline":
                ctx.finding(Finding("high", f"{tag}: the coded clock is after the desk date",
                                    f"{c['slack_text']} (coded deadline {c['deadline']}). Not a finding that anything is lost; take advice."))
            elif c["status"] == "calculated":
                ctx.finding(Finding("medium" if c["slack_days"] <= 14 else "info", f"{tag}: {c['slack_text']}", f"coded deadline {c['deadline']}"))
        packs = ctx.input["rule_packs"]
        for e in events:
            if str(e.get("notice_already_sent", "")).lower() == "yes":
                ctx.finding(Finding("medium", f"{e['event_id']}: a notice is already on file", "Director to check before sending anything."))
            elif e["event_id"] in confirmed and "obligation" in (packs.get(e["rule_pack"]) or {}):
                # no day count to calculate a deadline from, but the elapsed time without a notice is a fact code can count
                import datetime as _dt
                n = (_dt.date.fromisoformat(ctx.input["desk_date"]) - _dt.date.fromisoformat(e["awareness_date"])).days
                ctx.finding(Finding("high" if n > 0 else "medium", f"{e['event_id']}: no notice on file, {n} calendar days since awareness",
                                    f"{packs[e['rule_pack']]['obligation']}: the rule pack has no fixed day count, so no deadline is "
                                    "calculated. The elapsed days are counted by code; whether a notice now is still in time is for "
                                    "a person (and advice) to decide."))
        return sheet

    def check(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        chk = calc.check_sheet(ctx.results["calculate"], ctx.input["rule_packs"])
        for h in calc.rule_findings(ctx.results["normalise"]["events"], ctx.input["rule_packs"], ctx.results["calculate"], ctx.input["desk_date"]):
            ctx.finding(Finding(h["severity"], h["title"], h["detail"], h["code"]))  # brief F rules, computed in code
        return chk

    def produce(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        sheet = ctx.results["calculate"]
        tz, desk = ctx.input["timezone"], ctx.input["desk_date"]
        drafts = {}
        for c in sheet["clocks"]:
            key = f"{c['event_id']} | {c['clock']}"
            if c["status"] == "past_coded_deadline":
                drafts[key] = {"draft": None, "source": "none",
                               "recommendation": "take advice: the coded clock is after the desk date. Not shown as 'send' or as 'in time'."}
            elif c["status"] == "calculated" and c["clock"].startswith("Notice"):
                text = C.ask(ctx, "notice-deadline-tracking", "draft_notice", {"clock": c, "desk_date": desk, "timezone": tz})
                bad = C.unsupported_figures(text, sheet, desk, ctx.input["source_texts"], ctx.results["normalise"])
                if bad:
                    ctx.finding(Finding("high", f"{c['event_id']}: draft quoted figures not in the code result", f"{sorted(bad)}; code template used."))
                    drafts[key] = {"draft": calc.render_draft_notice(c, desk, tz), "source": "code-template"}
                else:
                    drafts[key] = {"draft": text, "source": "agent (figure check passed)"}
            elif c["status"] == "not_calculated" and c["reason"] == "No fixed day count in the rule pack":
                drafts[key] = {"draft": calc.render_draft_notice(c, desk, tz), "source": "code-template"}
        tag = "\n[" + calc.EXAMPLE_LABEL + " Draft only, not sent.]" if sheet["example_dates"] else ""
        for d in drafts.values():
            if d.get("draft"):
                d["draft"] += tag
        return {"clock_sheet": calc.render_sheet(sheet), "clock_sheet_json": sheet, "drafts": drafts,
                "disclaimer": calc.DISCLAIMER, "legal_sources": LEGAL, "check_log": ctx.results["check"]}

    def decision(self, ctx: RunContext):
        C.with_demo_defaults(ctx, "notice-deadline-tracking")  # a resumed run rebuilds ctx.input from the stored input only
        a = C.answered(ctx, "decision")
        if a:
            return {"answer": a, "note": "send is a proposal until the director confirms; the agent does not transmit anything"}
        p, ev = ctx.results["produce"], ctx.results["normalise"]["events"]
        return SignOff("Director: send, do not send, or take advice? Send is a proposal until you confirm; nothing is transmitted by the agent.",
                       shows={"events_and_sources": [{"event": e["event_id"], "description": e["description"], "stated_in": e["awareness_stated_in"]} for e in ev],
                              "awareness": [{"event": e["event_id"], "date": e["awareness_date"], "stated_in_file": e["awareness_stated"],
                                             "person_confirmed": ctx.results["confirm_awareness"]["answer"] == "confirm"} for e in ev],
                              "rule_pack_and_version": {"packs": p["check_log"]["rule_packs"], "calculator": p["check_log"]["calculator_version"]},
                              "clock_sheet": p["clock_sheet"], "drafts": p["drafts"],
                              "notice_already_on_file": {e["event_id"]: e.get("notice_already_sent") for e in ev},
                              "example_dates": calc.EXAMPLE_LABEL, "plain_sentence": "This is an aid, not a legal determination. " + calc.DISCLAIMER,
                              "past_deadline_wording": "A past-deadline result means 'the coded clock is after the desk date'. It does not mean the claim is lost.",
                              "legal_sources": LEGAL},
                       options=["send", "do_not_send", "take_advice"])

    def steps(self) -> list[Step]:
        return [Step("get_data", "Get data", "agent", self.get_data),
                Step("normalise", "Normalise", "agent", self.normalise),
                Step("study", "Study", "agent", self.study),
                Step("confirm_awareness", "Person confirms awareness dates", "human", self.confirm_awareness),
                Step("calculate", "Calculate in code", "code", self.calculate),
                Step("check", "Check", "code", self.check),
                Step("produce", "Produce output", "agent", self.produce),
                Step("decision", "Director decision", "human", self.decision)]
