"""buyer.procurement-schedule: spec 02 step table, then the Procurement lead confirms the dates.

Code computes every date (calc.py, calendar days). Agents draft notes over code results only.
Confirming the schedule is not placing the order.
"""
import importlib.util
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from engine.contract import Finding, RunContext, SignOff, Step, Tool

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("gw_buyer_procurement_schedule_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(calc)


def plain(x):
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
    if ctx.input.get("packages"):
        return ctx.input
    return json.loads((HERE / "fixtures" / "demo.json").read_text())


class ProcurementSchedule(Tool):
    id = "buyer.procurement-schedule"
    department = "buyer"
    signoff_by = "Procurement lead"

    def steps(self) -> list[Step]:
        def get_data(ctx):
            p = pack(ctx)
            return ctx.llm("procurement-schedule.get-data", {
                "as_of": p["as_of"], "packages": [{k: x[k] for k in ("package_id", "name", "activity", "need_by", "leads_confirmed")}
                                                  for x in p["packages"]]})

        def normalise(ctx):
            return ctx.llm("procurement-schedule.normalise", {"packages": pack(ctx)["packages"]})

        def study(ctx):
            p = pack(ctx)
            return ctx.llm("procurement-schedule.study", {
                "unconfirmed": [x["package_id"] for x in p["packages"] if not calc._yes(x.get("leads_confirmed"))],
                "no_design_release": [x["package_id"] for x in p["packages"] if int(x["design_days"]) == 0]})

        def calculate(ctx):
            res = calc.schedule(pack(ctx))
            for r in res["rows"]:
                pid = f"{r['package_id']} {r['name']}"
                if r["order_by_overdue"]:
                    ctx.finding(Finding("high", f"{pid}: order-by date passed",
                                        f"order_by {r['order_by']} is {-r['order_by_days_from_as_of']} calendar days before {res['as_of']}"))
                elif r["design_release_overdue"]:
                    ctx.finding(Finding("high", f"{pid}: design release date passed",
                                        f"design_release_by {r['design_release_by']} is {-r['design_days_from_as_of']} calendar days before {res['as_of']}"))
                if not r["confirmed"]:
                    ctx.finding(Finding("medium", f"{pid}: lead times assumed",
                                        f"Dates are provisional until the procurement lead confirms the lead times; order_by {r['order_by']}"))
                if r["long_lead"]:
                    ctx.finding(Finding("medium", f"{pid}: long-lead package",
                                        f"Chain of {r['chain']} calendar days (flag at {res['long_lead_days']} or more)"))
                if not r["overdue"] and r["order_by_days_from_as_of"] <= 60:
                    ctx.finding(Finding("info", f"{pid}: order-by within 60 days",
                                        f"order_by {r['order_by']} is {r['order_by_days_from_as_of']} calendar days from {res['as_of']}"))
            return {"report": calc.render(res), "rows": plain(res["rows"]), "as_of": str(res["as_of"]),
                    "look_ahead": [r["package_id"] for r in res["rows"]]}

        def check(ctx):
            c = ctx.results["calculate"]
            chk = calc.check_schedule(pack(ctx), calc.schedule(pack(ctx)), c["report"])
            for b in chk["blank_dates"]:
                ctx.finding(Finding("high", f"{b['package_id']}: {b['date']} was not computed", "every date must be computed; no silent blanks"))
            for pid in chk["unlabelled"]:
                ctx.finding(Finding("high", f"{pid}: unconfirmed leads not labelled assumed",
                                    "unconfirmed leads must still be labelled assumed in the schedule; the dates are provisional"))
            for h in chk["hand_edited"]:
                ctx.finding(Finding("high", f"{h['package_id']}: programme change edited by hand, not re-run",
                                    f"stated {h['field']} {h['stated']} differs from the recomputed {h['recomputed']}; "
                                    "a programme change has to be re-run rather than edited by hand"))
            draft = ctx.llm("procurement-schedule.check", {"rows": c["rows"], "look_ahead": c["look_ahead"]})
            src = c["report"] + json.dumps(pack(ctx)) + json.dumps(c["rows"])
            bad = [d for d in calc.dates_in(draft) if d not in calc.dates_in(src)]
            if bad:
                ctx.finding(Finding("high", "Agent draft quotes a date the code did not produce", "Dates: " + ", ".join(bad)))
            return draft

        def output(ctx):
            c = ctx.results["calculate"]
            return {"title": "Procurement schedule and look-ahead", "report": c["report"], "look_ahead": c["look_ahead"],
                    "note": "Overdue packages first. Confirming the schedule is not placing the order."}

        def display(ctx):
            c = ctx.results["calculate"]
            cols = ["Package", "Need-by", "Chain (days)", "Leads", "Design release by", "Order by", "Latest on site", "Flags"]
            rows = []
            for r in c["rows"]:
                flags = [f for f, on in (("OVERDUE", r["overdue"]), ("long-lead", r["long_lead"]),
                                         ("provisional", not r["confirmed"])) if on]
                rows.append([f"{r['package_id']} {r['name']}", r["need_by"], r["chain"],
                             "confirmed" if r["confirmed"] else "assumed", r["design_release_by"], r["order_by"],
                             r["latest_on_site"], ", ".join(flags) or "-"])
            return {"rule": "order_by = need_by - float - delivery - fabrication - submittal; design_release_by = order_by - design. Calendar days.",
                    "columns": cols, "rows": rows}

        def signoff(ctx):
            c, d = ctx.results["calculate"], ctx.results["display"]
            late = [r["package_id"] for r in c["rows"] if r["overdue"]]
            return SignOff(
                "Procurement lead: confirm these dates before they are used as buying deadlines?",
                shows={"table": d, "report": c["report"], "overdue_for_the_planner": late,
                       "options_meaning": {"confirm": "dates become buying deadlines (assumed lead times stay provisional)",
                                           "send-back": "replace an assumed lead time, add float or agree a recovery; the schedule is re-computed",
                                           "reject": "do not use this schedule"}},
                options=["confirm", "send-back", "reject"],
                outcomes={"reject": "send_back"})  # integrator: explicit end-state (was name-based)

        def record(ctx):
            a = ctx.answers.get("signoff")
            c = ctx.results["calculate"]
            return {"decision": a, "confirmed": a == "confirm",
                    "status": "confirmed; placing orders is a separate step" if a == "confirm"
                    else "sent back; re-run after the lead times, float or recovery are updated",
                    "look_ahead": c["look_ahead"]}

        return [Step("get-data", "Get data (agent)", "agent", get_data),
                Step("normalise", "Normalise (agent)", "agent", normalise),
                Step("study", "Study (agent)", "agent", study),
                Step("calculate", "Calculate in code", "code", calculate),
                Step("check", "Check (agent)", "agent", check),
                Step("output", "Produce output (code)", "code", output),
                Step("display", "Display (code)", "code", display),
                Step("signoff", "Procurement lead confirms (human)", "human", signoff),
                Step("record", "Record decision (code)", "code", record)]
