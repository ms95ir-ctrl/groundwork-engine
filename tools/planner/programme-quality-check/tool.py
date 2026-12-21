"""planner.programme-quality-check (star tool): spec 02's step table, in order, with both sign-offs.

Code calculates (calc.py), agents draft over code results only, the reviewer decides.
Every output keeps the P6 disclaimer. Thresholds are a researched summary; no paid manual was bought.
"""
import importlib.util
import io
from pathlib import Path

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("gw_planner_qc_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)

TID = "planner.programme-quality-check"
HIGH_CHECKS = ("critical_path_test", "negative_float")  # ASSUMPTION in the YAML: severity mapping is ours


def _norm(ctx: RunContext) -> dict:
    """The one input normaliser (calc.normalise_input): run input 'xer_text' or 'csv_text', else the synthetic Northgate demo CSV."""
    if ctx.input.get("xer_text") or ctx.input.get("csv_text"):
        return calc.normalise_input(csv_text=ctx.input.get("csv_text"), xer_text=ctx.input.get("xer_text"),
                                    name=ctx.input.get("name"), plan_start=ctx.input.get("plan_start"))
    return calc.normalise_input(path=HERE / "fixtures" / "northgate-submitted-quality.csv",
                                name="northgate-submitted-quality.csv (synthetic demo, Northgate Pumping Station)")


def _thresholds(ctx: RunContext) -> dict:
    return ctx.input.get("thresholds") or {}


def _result(ctx: RunContext) -> dict:
    n = _norm(ctx)
    kd = ctx.input.get("key_date") or n["key_date_hint"] or (calc.KEY_DATE if n["format"] == "csv" else None)
    out = calc.quality_check(n["acts"], n["rels"], _thresholds(ctx), plan_start=n["plan_start"], key_date=kd,
                             model=n["model"], data_date=n["data_date"])
    out["input"] = {"name": n["name"], "format": n["format"], "activities": len(n["acts"]), "relationships": len(n["rels"])}
    return out


class ProgrammeQualityCheck(Tool):
    id = TID
    department = "planner"
    signoff_by = "Planner"
    name = "Programme quality check"
    starred = True
    status = "demo"

    def steps(self) -> list[Step]:
        def get_data(ctx):
            n = _norm(ctx)
            return ctx.llm("programme-quality-check.get-data", {
                "file": n["name"], "format": n["format"], "activities": len(n["acts"]), "relationships": len(n["rels"]),
                "contract_date_supplied": bool(ctx.input.get("key_date")) or n["key_date_hint"] or "demo key date " + calc.KEY_DATE,
                "threshold_set": "override" if _thresholds(ctx) else "default"})

        def normalise(ctx):
            n = _norm(ctx)
            if n["format"] == "xer":
                nrm = {x["code"]: x["text"] for x in n["notes"]}
                nrm["nrm.projects"] = "first project only (lib/xer.py picks the flagged or first project)"
            else:
                nrm = {"nrm.calendar": "Monday to Friday, no holidays (one calendar)",
                       "nrm.hours_per_day": "not used: durations are working days",
                       "nrm.projects": "one project (CSV)"}
            nrm["nrm.ignored"] = "P6 XML, MSPDI, MPP and Asta files are not read: ask for an XER or CSV export"
            return {"file": n["name"], "format": n["format"], "activities": len(n["acts"]), "relationships": len(n["rels"]),
                    "nrm": nrm,
                    "hard_constraints_seen": [f"{a['id']} {a['cstr']['code']} {a['cstr']['d']}" for a in n["acts"] if a.get("cstr")]}

        def study(ctx):
            n = ctx.results["normalise"]
            return ctx.llm("programme-quality-check.study", {
                "notes": n["nrm"], "constraints": n["hard_constraints_seen"],
                "resource_table": "not present in a CSV file"})

        def thresholds(ctx):
            th = calc.DEFAULT_THRESHOLDS
            return SignOff(
                "Reviewer: confirm the threshold set before the calculation?",
                shows={"default_thresholds": th, "project_override": _thresholds(ctx) or None,
                       
                       "source": "DCMA-14-style defaults: a researched summary of secondary sources (Deltek, NASA deck, "
                                 "Bentley; accessed 2026-11-10). The paid DCMA manual was not bought. Not contract rules.",
                       "disclaimer": calc.DISCLAIMER},
                options=["Confirm thresholds", "Send back"])

        def calculate(ctx):
            res = _result(ctx)
            if "error" in res:
                raise ValueError("loop in logic: " + ", ".join(res["loop"]))
            ctx.finding(Finding("info", res["headline"],
                                f"Recomputed finish {res['recomputed_finish']}; margin to key date {res['key_date']}: "
                                f"{res['margin_calendar_days']} calendar days."))
            for c in res["checks"]:
                if c["status"] == "fail":
                    ctx.finding(Finding("high" if c["id"] in HIGH_CHECKS else "medium", c["title"] + " failed", c["text"]))
            for c in res["extra_checks"]:
                if c["status"] == "fail":
                    ctx.finding(Finding("medium", "Additional check failed: " + c["title"], c["text"] + " (not counted in the headline)"))
            for c in res["rule_checks"]:
                if c["status"] == "fail":
                    ctx.finding(Finding(c["severity"], "Rule failed: " + c["title"], c["text"] + " (rule " + c["rule"] + "; not counted in the headline)"))
            return res

        def check(ctx):
            res = ctx.results["calculate"]
            failed = [c for c in res["checks"] if c["status"] == "fail"]
            data = {"headline": res["headline"],
                    "failed_checks": [{"check": c["id"], "title": c["title"], "value": c["value"], "unit": c["unit"],
                                       "limit": c["limit"], "ids": c["ids"], "text": c["text"]} for c in failed]}
            draft = ctx.llm("programme-quality-check.check", data)
            n = _norm(ctx)
            bad = calc.unknown_figures(draft, res, [(a["id"], a["name"], a["dur"]) for a in n["acts"]])
            if bad:
                ctx.finding(Finding("high", "Agent draft quotes a figure the code did not produce",
                                    "Figures: " + ", ".join(bad)))
            return draft

        def output(ctx):
            res, draft = ctx.results["calculate"], ctx.results["check"]
            return {"title": "Programme quality pack", "headline": res["headline"],
                    "recomputed_finish": res["recomputed_finish"], "key_date": res["key_date"],
                    "margin_calendar_days": res["margin_calendar_days"], "longest_path": res["longest_path"],
                    "rows": [{k: c[k] for k in ("id", "title", "value", "unit", "limit", "status")} for c in res["checks"]],
                    "extra_checks": res["extra_checks"], "extra_note": res["extra_note"], "extra_not_run": res["extra_not_run"],
                    "rule_checks": res["rule_checks"], "rules_note": res["rules_note"],
                    "fail_lists": {c["id"]: c["ids"] for c in res["checks"] if c["status"] == "fail"},
                    "draft_comment_list": res["draft_comments"], "draft_comment_text": draft,
                    "thresholds": res["thresholds"], "threshold_note": res["threshold_note"],
                    "disclaimer": res["disclaimer"]}

        def display(ctx):
            p, res = ctx.results["output"], ctx.results["calculate"]
            return {"order": ["metrics", "evidence", "draft_comments", "decision"],
                    "metrics": p["rows"], "additional_checks": p["extra_checks"], "findings_rules": p["rule_checks"],
                    "evidence": [{"check": c["id"], "ids": c["ids"], "text": c["text"]}
                                 for c in res["checks"] if c["status"] == "fail"],
                    "draft_comments": p["draft_comment_list"], "decision_box": ["Return", "Accept with comments", "Accept"],
                    "disclaimer": p["disclaimer"]}

        def signoff(ctx):
            res, p = ctx.results["calculate"], ctx.results["output"]
            cpt = next((c for c in res["checks"] if c["id"] == "critical_path_test"), None)
            return SignOff(
                "Reviewer: what is returned to the planner? You decide; the agent sends nothing.",
                shows={"headline": res["headline"],
                       "failed_checks": [{"check": c["id"], "title": c["title"], "ids": c["ids"], "text": c["text"]}
                                         for c in res["checks"] if c["status"] == "fail"],
                       "recomputed_finish": res["recomputed_finish"], "key_date": res["key_date"],
                       "margin_calendar_days": res["margin_calendar_days"],
                       "critical_path_test_why": cpt["text"] if cpt else "not run",
                       "draft_comment_list": res["draft_comments"], "draft_comment_text": p["draft_comment_text"],
                       "additional_checks_separate_from_the_10": res["extra_checks"], "additional_checks_note": res["extra_note"],
                       "findings_rules_separate_from_the_10": res["rule_checks"], "findings_rules_note": res["rules_note"],
                       "editable": "You can edit, drop or add to the draft comments.",
                       "options_meaning": {"Return": "return the signed comment list to the planner for a re-submission (a new run)",
                                           "Accept with comments": "accept, with the comments attached",
                                           "Accept": "accept as submitted"},
                       "threshold_note": res["threshold_note"], "disclaimer": res["disclaimer"]},
                options=["Return", "Accept with comments", "Accept"])

        def record(ctx):
            a = ctx.answers.get("signoff")
            res = ctx.results["calculate"]
            return {"decision": a, "headline": res["headline"],
                    "status": {"Return": "comment list signed; to be returned to the planner (re-submission is a new run)",
                               "Accept with comments": "accepted with comments",
                               "Accept": "accepted"}.get(a, str(a)),
                    "disclaimer": res["disclaimer"]}

        return [Step("get-data", "Get data (agent)", "agent", get_data),
                Step("normalise", "Normalise (code)", "code", normalise),
                Step("study", "Study (agent)", "agent", study),
                Step("thresholds", "Confirm threshold set (reviewer)", "human", thresholds),
                Step("calculate", "Calculate in code", "code", calculate),
                Step("check", "Check (agent drafts comments)", "agent", check),
                Step("output", "Produce output (code)", "code", output),
                Step("display", "Display (code)", "code", display),
                Step("signoff", "Reviewer decision (human)", "human", signoff),
                Step("record", "Record decision (code)", "code", record)]
