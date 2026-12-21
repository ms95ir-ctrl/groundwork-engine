"""site-gate.daily-site-report: the star tool. Steps follow the spec's step table."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from engine.contract import Tool, Step, SignOff, Finding, RunContext  # noqa: E402
from sitegate_common import jsonable, guarded_draft, load  # noqa: E402

calc = load("daily-site-report", "calc.py", "sg_daily_calc")


class DailySiteReport(Tool):
    id = "site-gate.daily-site-report"
    department = "site-gate"
    signoff_by = "Site manager"

    def steps(self) -> list[Step]:
        def gather(ctx: RunContext):
            # Demo mode reads the bundled synthetic pack; ctx.input may carry "extracted" and "headcount_csv".
            ex = ctx.input.get("extracted") or calc.load_notes()
            csv_text = ctx.input.get("headcount_csv") or (calc.FIXTURES / "headcount-2027-06-16.csv").read_text()
            return {"project": ex["project"], "work_date": ex["work_date"],
                    "notes": [{"id": n["id"], "sent": n["sent"], "author": n["author"]} for n in ex["notes"]],
                    "headcount_rows": len(calc.parse_headcount_csv(csv_text)), "extracted": ex, "headcount_csv": csv_text}

        def normalise(ctx: RunContext):
            ex = ctx.results["gather"]["extracted"]
            kept, dups = calc.dedupe_notes(ex["notes"])
            for d in dups:
                ctx.finding(Finding("info", f"{d['id']} ignored as duplicate",
                                    f"Duplicate of {d['duplicate_of']}, same author and figures, sent {d['minutes_later']} minutes later."))
            return {"kept": [n["id"] for n in kept], "duplicates": dups}

        def study(ctx: RunContext):
            g = ctx.results["gather"]
            return guarded_draft(ctx, "daily_study", {"notes": g["notes"], "duplicates": ctx.results["normalise"]["duplicates"]})

        def calculate(ctx: RunContext):
            g = ctx.results["gather"]
            hc = calc.parse_headcount_csv(g["headcount_csv"])
            day = calc.compute_day(g["extracted"], hc)
            return {"day": jsonable(day), "report": calc.render_report(day), "flags": jsonable(calc.check_day(day))}

        def check(ctx: RunContext):
            flags = ctx.results["calculate"]["flags"]
            for f in flags:
                if f["code"] == "duplicate_note":
                    continue  # already raised in normalise
                ctx.finding(Finding(f["severity"], f["title"], f["detail"]))
            # Yesterday's crews are not copied forward: crews come from today's notes and sheet only.
            g = ctx.results["gather"]
            extra = calc.check_copy_forward(g["extracted"], calc.parse_headcount_csv(g["headcount_csv"]),
                                            ctx.input.get("previous_report"))
            for f in extra:
                ctx.finding(Finding(f["severity"], f["title"], f["detail"]))
            flags = flags + jsonable(extra)
            return {"flags": flags, "count": len(flags)}

        def draft(ctx: RunContext):
            c = ctx.results["calculate"]
            data = {"report_id": c["day"]["report_id"], "day_people": c["day"]["day_people"], "day_hours": c["day"]["day_hours"],
                    "plant_operating_h": c["day"]["plant_operating_h"], "plant_idle_h": c["day"]["plant_idle_h"],
                    "delay_h": c["day"]["delay_h"], "flags": ctx.results["check"]["flags"]}
            return guarded_draft(ctx, "daily_flags", data)

        def signoff(ctx: RunContext):
            c = ctx.results["calculate"]
            return SignOff("Site manager: sign this daily site report, correct a row, or send a section back?",
                           shows={"report": c["report"], "flags": ctx.results["check"]["flags"],
                                  "explanation": ctx.results["draft"],
                                  "source_lines": "each total's source note id is on its line"},
                           options=["sign", "correct row", "send back"],
                           outcomes={"sign": "continue", "correct row": "continue", "send back": "send_back"})

        def finalise(ctx: RunContext):
            ans = ctx.answers.get("signoff")
            r = ctx.results["calculate"]["day"]
            if ans == "sign":
                return {"status": "SIGNED", "report_id": r["report_id"], "signed_by": "Site manager (demo)",
                        "note": "Read-only until a named person reopens it. Signing accepts the figures as the day's site record. It does not issue a contractual notice."}
            if ans == "correct row":
                return {"status": "RETURNED FOR CORRECTION", "report_id": r["report_id"],
                        "note": "A row is to be corrected; the code re-totals after the edit. The day is not signed."}
            return {"status": "SENT BACK", "report_id": r["report_id"], "note": "Section returned to the foreman; not filed."}

        return [Step("gather", "Get data: notes, headcount sheet, weather log", "code", gather),
                Step("normalise", "Normalise: fold numerals, drop resent notes", "code", normalise),
                Step("study", "Study: questions for anything not grounded", "agent", study),
                Step("calculate", "Calculate: hours, plant, delays, totals (code only)", "code", calculate),
                Step("check", "Check: headcount, duplicates, weather, idle vs delay", "code", check),
                Step("draft", "Produce output: explain the flags from code figures", "agent", draft),
                Step("signoff", "Site manager signs", "human", signoff),
                Step("finalise", "File the signed day", "code", finalise)]
