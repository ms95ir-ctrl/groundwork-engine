"""site-gate.labour-and-plant-records: weekly labour and plant register from signed dailies."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from engine.contract import Tool, Step, SignOff, Finding, RunContext  # noqa: E402
from sitegate_common import jsonable, guarded_draft, load  # noqa: E402

calc = load("labour-and-plant-records", "calc.py", "sg_labour_calc")
weekly = load("weekly-progress-report", "calc.py", "sg_weekly_calc")


class LabourAndPlantRecords(Tool):
    id = "site-gate.labour-and-plant-records"
    department = "site-gate"
    signoff_by = "Site manager"

    def steps(self) -> list[Step]:
        def gather(ctx: RunContext):
            f = calc.FIXTURES
            txt = lambda key, name: ctx.input.get(key) or (f / name).read_text()  # noqa: E731
            return {"labour_csv": txt("labour_csv", "labour-rows-2027-W24.csv"),
                    "plant_csv": txt("plant_csv", "plant-rows-2027-W24.csv"),
                    "quantities_csv": txt("quantities_csv", "week-quantities-2027-W24.csv"),
                    "dailies_csv": ctx.input.get("dailies_csv") or calc.WEEKLY_DAILIES.read_text()}

        def normalise(ctx: RunContext):
            g = ctx.results["gather"]
            lab = calc.rows(g["labour_csv"])
            return {"labour_rows": len(lab), "plant_rows": len(calc.rows(g["plant_csv"])),
                    "rows_missing_hours": [f"{r['date']} {r['trade']}" for r in lab if not r["hours_each"]]}

        def study(ctx: RunContext):
            return guarded_draft(ctx, "labour_study", ctx.results["normalise"])

        def calculate(ctx: RunContext):
            g = ctx.results["gather"]
            dailies = calc.rows(g["dailies_csv"])
            delay_by_day = {r["date"]: int(r["delay_h"]) for r in dailies}
            delay = sum(delay_by_day.values())
            reg = calc.compute_register(calc.rows(g["labour_csv"]), calc.rows(g["plant_csv"]), calc.rows(g["quantities_csv"]), delay, delay_by_day=delay_by_day,
                                       known_trades=ctx.input.get("known_trades"), known_plants=ctx.input.get("known_plants"))
            plan_txt = ctx.input.get("plan_csv") or (weekly.FIXTURES / "week-plan-2027-W24.csv").read_text()
            photo_txt = ctx.input.get("photos_csv") or (weekly.FIXTURES / "photo-refs-2027-W24.csv").read_text()
            wk = weekly.compute_week(weekly.rows(plan_txt), dailies, weekly.rows(photo_txt),
                                     extra_quantities=ctx.input.get("quantities"))["totals"]
            flags = calc.check_register(reg, wk)
            return {"register": jsonable(reg), "report": calc.render_register(reg, project=ctx.input.get("project") or "Kronenbach Culvert", flags=flags), "flags": jsonable(flags)}

        def check(ctx: RunContext):
            flags = ctx.results["calculate"]["flags"]
            for f in flags:
                ctx.finding(Finding(f["severity"], f["title"], f["detail"]))
            return {"flags": flags, "count": len(flags)}

        def draft(ctx: RunContext):
            r = ctx.results["calculate"]["register"]
            data = {"week_hours": r["week_hours"], "people_days": r["people_days"], "plant_operating": r["plant_operating"],
                    "plant_idle": r["plant_idle"], "delay_hours": r["delay_hours"], "rates": r["rates"],
                    "flags": ctx.results["check"]["flags"]}
            return guarded_draft(ctx, "labour_flags", data)

        def signoff(ctx: RunContext):
            return SignOff("Site manager: confirm this labour and plant register, send a row back, or reject?",
                           shows={"report": ctx.results["calculate"]["report"], "flags": ctx.results["check"]["flags"],
                                  "explanation": ctx.results["draft"]},
                           options=["confirm", "send back", "reject"],
                           outcomes={"reject": "send_back"})  # integrator: explicit end-state

        def finalise(ctx: RunContext):
            rid = ctx.results["calculate"]["register"]["register_id"]
            if ctx.answers.get("signoff") == "confirm":
                return {"status": "CONFIRMED", "register_id": rid, "note": "Not payroll; names no individual worker; not a contractual notice."}
            return {"status": "SENT BACK", "register_id": rid}

        return [Step("gather", "Get data: labour and plant rows from signed dailies", "code", gather),
                Step("normalise", "Normalise: group keys, rows missing hours", "code", normalise),
                Step("study", "Study: questions about missing hours", "agent", study),
                Step("calculate", "Calculate: people-days, hours, plant, h per unit", "code", calculate),
                Step("check", "Check: missing hours, idle vs delay, agreement with weekly", "code", check),
                Step("draft", "Produce output: explain flags from code figures", "agent", draft),
                Step("signoff", "Site manager confirms", "human", signoff),
                Step("finalise", "Record the confirmed register", "code", finalise)]
