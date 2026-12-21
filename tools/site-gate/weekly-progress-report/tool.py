"""site-gate.weekly-progress-report: a week of signed dailies rolled into progress against the plan."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from engine.contract import Tool, Step, SignOff, Finding, RunContext  # noqa: E402
from sitegate_common import jsonable, guarded_draft, load  # noqa: E402

calc = load("weekly-progress-report", "calc.py", "sg_weekly_calc")


class WeeklyProgressReport(Tool):
    id = "site-gate.weekly-progress-report"
    department = "site-gate"
    signoff_by = "Project manager"

    def steps(self) -> list[Step]:
        def gather(ctx: RunContext):
            f = calc.FIXTURES
            txt = lambda key, name: ctx.input.get(key) or (f / name).read_text()  # noqa: E731
            return {"plan_csv": txt("plan_csv", "week-plan-2027-W24.csv"),
                    "dailies_csv": txt("dailies_csv", "signed-dailies-2027-W24.csv"),
                    "photos_csv": txt("photos_csv", "photo-refs-2027-W24.csv")}

        def normalise(ctx: RunContext):
            g = ctx.results["gather"]
            plan, daily = calc.rows(g["plan_csv"]), calc.rows(g["dailies_csv"])
            return {"plan_lines": len(plan), "daily_rows": len(daily),
                    "unsigned": [r["date"] for r in daily if r["signed"].lower() != "yes"]}

        def study(ctx: RunContext):
            return guarded_draft(ctx, "weekly_study", ctx.results["normalise"])

        def calculate(ctx: RunContext):
            g = ctx.results["gather"]
            stated = ctx.input.get("stated_totals") or ctx.input.get("cached_totals")
            # quantities: the demo's wide daily columns, or a list of {date, activity, qty, unit} (any project)
            w = calc.compute_week(calc.rows(g["plan_csv"]), calc.rows(g["dailies_csv"]), calc.rows(g["photos_csv"]),
                                 extra_quantities=ctx.input.get("quantities"), stated_totals=stated)
            flags = calc.check_week(w)
            w2 = {k: v for k, v in w.items() if k != "daily_rows"}
            return {"week": jsonable(w2), "report": calc.render_report(w), "flags": jsonable(flags)}

        def check(ctx: RunContext):
            flags = ctx.results["calculate"]["flags"]
            for f in flags:
                ctx.finding(Finding(f["severity"], f["title"], f["detail"]))
            return {"flags": flags, "count": len(flags)}

        def draft(ctx: RunContext):
            w = ctx.results["calculate"]["week"]
            data = {"report_id": w["report_id"], "progress": w["progress"], "totals": w["totals"],
                    "delays": w["delays"], "flags": ctx.results["check"]["flags"]}
            return guarded_draft(ctx, "weekly_issues", data)

        def signoff(ctx: RunContext):
            return SignOff("Project manager: issue this weekly progress report, send a day back, or reject?",
                           shows={"report": ctx.results["calculate"]["report"], "flags": ctx.results["check"]["flags"],
                                  "issues_draft": ctx.results["draft"]},
                           options=["issue", "send back", "reject"],
                           outcomes={"reject": "send_back"})  # integrator: explicit end-state

        def finalise(ctx: RunContext):
            rid = ctx.results["calculate"]["week"]["report_id"]
            if ctx.answers.get("signoff") == "issue":
                return {"status": "ISSUED", "report_id": rid, "note": "Not a contractual notice, extension of time or valuation."}
            return {"status": "SENT BACK", "report_id": rid}

        return [Step("gather", "Get data: signed dailies, week plan, photo list", "code", gather),
                Step("normalise", "Normalise: units, dates, unsigned days", "code", normalise),
                Step("study", "Study: issues outline and questions", "agent", study),
                Step("calculate", "Calculate: sums, variance, percent, headcount", "code", calculate),
                Step("check", "Check: missing day, plan vs actual, idle vs delay, photos", "code", check),
                Step("draft", "Produce output: issues narrative from code figures", "agent", draft),
                Step("signoff", "Project manager edits and issues", "human", signoff),
                Step("finalise", "Record the issued report", "code", finalise)]
