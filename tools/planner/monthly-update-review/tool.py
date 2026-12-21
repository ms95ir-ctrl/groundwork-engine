"""planner.monthly-update-review: steps follow the spec. Code calculates (calc.py), the agent drafts, the planner signs off.

Dates are working-day recalculations, never contractual or legal determinations. Demo dates are example dates.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from engine.contract import Finding, RunContext, SignOff, Step, Tool  # noqa: E402
from lib import common as C  # noqa: E402

_s = importlib.util.spec_from_file_location("planner_monthly_update_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["planner_monthly_update_calc"] = calc
_s.loader.exec_module(calc)

FIX = HERE / "fixtures"


def _canned(name: str) -> str:
    for ext in ("json", "txt"):
        p = FIX / "canned" / f"{name}.{ext}"
        if p.exists():
            return p.read_text()
    raise KeyError(name)


DEMO_PROJECT = json.loads((FIX / "run-input.json").read_text())["project"]


def ask(ctx, name, data, built=None):
    """ctx.llm. In mock mode (a '[mock draft: ...]' echo) the demo replays its canned answer; any other project gets
    `built`, an answer code builds from that project's own input, so a mock run never shows the demo's content."""
    out = ctx.llm(name, data)
    if isinstance(out, str) and out.lstrip().startswith(C.MOCK_PREFIX):
        if built is not None and ctx.input.get("project", DEMO_PROJECT) != DEMO_PROJECT:
            return built() if callable(built) else built
        return _canned(name)
    return out


def defaults(ctx):
    rd = lambda n: (FIX / n).read_text()
    base = json.loads(rd("run-input.json"))
    for k, v in {"activities_csv": rd("northgate-rev02-activities.csv"), "rev03_progress_csv": rd("northgate-rev03-progress.csv"),
                 "rev04_progress_csv": rd("northgate-rev04-progress.csv"), "dates": {k: base[k] for k in ("plan_start", "key_date", "rev03_data_date", "rev04_data_date")},
                 "logic_mode": base["logic_mode"], "float_threshold": base["float_threshold"], "example_dates": base["example_dates"],
                 "project": base["project"]}.items():
        ctx.input.setdefault(k, v)  # a resumed run rebuilds ctx.input from the stored input only
    return ctx.input


class MonthlyUpdateReview(Tool):
    id = "planner.monthly-update-review"
    name = "Monthly programme update review"
    department = "planner"
    signoff_by = "Planner"
    starred = False
    status = "spec"

    def get_data(self, ctx: RunContext):
        i = defaults(ctx)
        dd = {k: i["dates"][k] for k in ("rev03_data_date", "rev04_data_date")}
        built = json.dumps({"files": i.get("file_names") or ["previous update (logic)", "previous progress", "current progress"],
                            "data_dates": {"rev03": dd["rev03_data_date"], "rev04": dd["rev04_data_date"]},
                            "missing": ["no separate baseline file: the logic file is the comparison baseline",
                                        "no cost loading: earned schedule is duration-weighted"]})
        out = C.json_from(ask(ctx, "gather", {"files": ["rev02 logic", "rev03 progress", "rev04 progress"], "data_dates": dd}, built))
        for m in out.get("missing", []):
            what = str(m).split(":")[0].strip()  # "no cost loading: earned schedule is ..." -> "No cost loading"
            ctx.finding(Finding("low", f"Missing input: {what[:1].upper()}{what[1:]}", m))
        return out

    def normalise(self, ctx: RunContext):
        i = defaults(ctx)
        acts = calc.parse_activities(i["activities_csv"])
        p3, p4 = calc.parse_progress(i["rev03_progress_csv"]), calc.parse_progress(i["rev04_progress_csv"])
        calc.topo(acts)  # raises ModelError on a loop or unknown predecessor: the run stops, nothing is guessed
        oos = {"rev03": calc.out_of_sequence(acts, p3), "rev04": calc.out_of_sequence(acts, p4)}
        return {"project": i["project"], "activities": len(acts), "ids": [a["id"] for a in acts], "progress_rows": {"rev03": len(p3), "rev04": len(p4)},
                "data_dates": {k: i["dates"][k] for k in ("rev03_data_date", "rev04_data_date")}, "key_date": i["dates"]["key_date"],
                "out_of_sequence": oos,
                "nrm": ["calendar Monday to Friday, no holidays", "durations read as working days", "only finish-to-start logic with no lag is implemented"]}

    def study(self, ctx: RunContext):
        built = json.dumps({"changes": {"only_in_one_file": [], "likely_key_date_milestones": [ctx.input.get("key_milestone")],
                                        "out_of_sequence_progress": []}, "requests": []})
        return C.json_from(ask(ctx, "study", {"summary": ctx.results["normalise"]}, built))


    def _oos(self, ctx) -> dict:
        n = ctx.results.get("normalise") or {}
        return {k: v for k, v in (n.get("out_of_sequence") or {}).items() if v}

    def logic_choice_needed(self, ctx: RunContext) -> bool:
        """Spec sign-off 1: only when out-of-sequence progress is found and logic_mode was left as ask."""
        i = defaults(ctx)
        mode = str(i.get("logic_mode") or "ask").strip().lower()
        return bool(self._oos(ctx)) and mode in ("ask", "")

    def resolved_logic_mode(self, ctx: RunContext) -> str:
        a = C.answered(ctx, "logic_choice")
        if a:
            return "override" if "override" in str(a).lower() else "retained"
        mode = str(defaults(ctx).get("logic_mode") or "ask").strip().lower()
        return mode if mode in ("retained", "override") else "retained"

    def logic_choice(self, ctx: RunContext):
        oos = self._oos(ctx)
        a = C.answered(ctx, "logic_choice")
        if a:
            return {"answer": a, "logic_mode": self.resolved_logic_mode(ctx), "out_of_sequence": oos}
        return SignOff(
            "Out-of-sequence progress was found. Choose retained logic or progress override? "
            "This choice is used in the calculation that follows. It is not a contractual determination.",
            shows={"out_of_sequence": oos,
                   "note": "Activity IDs whose actual start precedes a predecessor finish, or whose predecessor is not complete."},
            options=["retained logic", "progress override"],
        )

    def calculate(self, ctx: RunContext):
        i = defaults(ctx)
        mode = self.resolved_logic_mode(ctx)
        res = calc.compare(i["activities_csv"], i["rev03_progress_csv"], i["rev04_progress_csv"], i["dates"], int(i["float_threshold"]), mode,
                           i.get("thresholds"))
        f = res["files"]["rev04"]
        if f["margin_to_key_date_cal"] < 0:
            ctx.finding(Finding("high", f"Forecast finish is {-f['margin_to_key_date_cal']} calendar days after the key date",
                                f"{res['key_milestone']} forecast {f['forecast_finish']} against key date {res['key_date']} (recalculated, example dates)."))
        mv = res["rev04_vs_rev03"]
        moved = f"{res['files']['rev03']['forecast_finish']} to {f['forecast_finish']}."
        if mv["cal"] > 0:  # later than last month: worth a look
            ctx.finding(Finding("medium", f"Finish moved {mv['cal']} calendar days / {mv['wd']} working days later since last month", moved))
        elif mv["cal"] < 0:
            ctx.finding(Finding("info", f"Finish moved {-mv['cal']} calendar days / {-mv['wd']} working days earlier since last month", moved))
        else:
            ctx.finding(Finding("info", "Finish unchanged since last month", moved))
        ctx.finding(Finding("info", "Driving path", " → ".join(p["id"] for p in res["driving_path"])))
        for tag, ids in (("Newly critical", res["newly_critical"]), ("Dropped off the critical set while incomplete", res["dropped_critical"])):
            if ids:
                ctx.finding(Finding("medium", tag, ", ".join(ids)))
        for c in res["rule_checks"]:
            if c["status"] == "fail":
                ctx.finding(Finding(c["severity"], "Rule failed: " + c["title"], c["text"] + " (rule " + c["rule"] + ")"))
        e = res["earned_schedule"]["rev04"]
        if e["spi_t"] < 0.9:
            ctx.finding(Finding("medium", f"SPI(t) {e['spi_t']:.2f}", "Earned time against the baseline. Not a finish forecast."))
        return res

    def check(self, ctx: RunContext):
        i = defaults(ctx)
        acts = calc.parse_activities(i["activities_csv"])
        chk = calc.check_inputs(acts, {"rev03": calc.parse_progress(i["rev03_progress_csv"]), "rev04": calc.parse_progress(i["rev04_progress_csv"])},
                                {"rev03": i["dates"]["rev03_data_date"], "rev04": i["dates"]["rev04_data_date"]})
        ctx.finding(Finding("info", "Calendar-reading note", chk["calendar_note"]))
        for m in chk["missing_ids"] + chk["actuals_after_data_date"]:
            ctx.finding(Finding("high", "Input check", m))
        for k, ids in chk["out_of_sequence"].items():
            if ids:
                ctx.finding(Finding("high", f"Out-of-sequence progress in {k}",
                                    f"{', '.join(ids)}. The comparison used {self.resolved_logic_mode(ctx)} logic."))
        return chk

    def narrative(self, ctx: RunContext):
        res = ctx.results["calculate"]
        text = ask(ctx, "narrative", {"result": res}, lambda: calc.narrative_text(res))
        bad = C.unsupported_figures(text, res)
        if bad:
            ctx.finding(Finding("high", "Draft short explanation used figures not in the code result", f"{sorted(bad)}; the short explanation may only use figures from the code result, so the code-written narrative is used."))
            return {"text": calc.narrative_text(res), "source": "code-fallback"}
        return {"text": text.strip(), "source": "agent (figure check passed)"}

    def produce(self, ctx: RunContext):
        res = ctx.results["calculate"]
        pack = calc.render_pack(res, ctx.results["narrative"]["text"], ctx.input.get("example_dates", True))
        return {"pack": pack, "pack_json": res, "disclaimer": calc.DISCLAIMER, "example_dates": calc.EXAMPLE_LABEL}

    def signoff(self, ctx: RunContext):
        if C.answered(ctx, "signoff"):
            return {"answer": ctx.answers["signoff"], "note": "accepts the comparison as the update record; not an award of time"}
        p, res = ctx.results["produce"], ctx.results["calculate"]
        f = res["files"]
        return SignOff("Planner: sign off, send back or annotate the narrative? Signing off accepts the comparison as the update record. "
                       "It is not an award of time and not a contractual or legal determination.",
                       shows={"forecast_finish": {"this_month": f["rev04"]["forecast_finish"], "last_month": f["rev03"]["forecast_finish"], "baseline": f["rev02"]["forecast_finish"]},
                              "slip": {"vs_last_month": res["rev04_vs_rev03"], "vs_baseline_cal": f["rev04"]["slip_vs_baseline_cal"], "vs_baseline_wd": f["rev04"]["slip_vs_baseline_wd"]},
                              "margin_to_key_date_cal": f["rev04"]["margin_to_key_date_cal"], "key_date": res["key_date"],
                              "driving_path_with_slip": res["driving_path"], "wbs_rollup": res["slip_by_wbs"],
                              "review_rules": res["rule_checks"], "review_rules_note": res["rules_note"],
                              "spi_t": {"value": res["earned_schedule"]["rev04"]["spi_t"], "sv_t_wd": res["earned_schedule"]["rev04"]["sv_t_wd"],
                                        "label": calc.SPI_NOTE},
                              "draft_narrative": ctx.results["narrative"]["text"], "pack": p["pack"], "input_checks": ctx.results["check"],
                              "disclaimer": p["disclaimer"], "example_dates": p["example_dates"]})

    def pm_ack(self, ctx: RunContext):
        if C.answered(ctx, "pm_ack"):
            return {"answer": ctx.answers["pm_ack"]}
        res = ctx.results["calculate"]
        f = res["files"]["rev04"]
        return SignOff("Project manager: acknowledge the signed pack? (You see the finish, margin and short narrative, not the relationship table. You do not recalculate dates.)",
                       shows={"forecast_finish": f["forecast_finish"], "margin_to_key_date_cal": f["margin_to_key_date_cal"], "key_date": res["key_date"],
                              "narrative": ctx.results["narrative"]["text"], "disclaimer": calc.DISCLAIMER, "example_dates": calc.EXAMPLE_LABEL},
                       options=["Acknowledge"])

    def steps(self) -> list[Step]:
        return [Step("get_data", "Get data", "agent", self.get_data),
                Step("normalise", "Normalise", "code", self.normalise),
                Step("study", "Study", "agent", self.study),
                Step("logic_choice", "Retained logic or progress override", "human", self.logic_choice, when=self.logic_choice_needed),
                Step("calculate", "Calculate in code", "code", self.calculate),
                Step("check", "Check", "code", self.check),
                Step("narrative", "Draft narrative", "agent", self.narrative),
                Step("produce", "Produce output", "code", self.produce),
                Step("signoff", "Planner sign-off", "human", self.signoff),
                Step("pm_ack", "Project manager acknowledges (optional)", "human", self.pm_ack)]
