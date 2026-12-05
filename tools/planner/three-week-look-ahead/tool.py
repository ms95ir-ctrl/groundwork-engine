"""Three-week look-ahead (spec PR #69). Code selects, counts and flags; the agent drafts; the site manager signs."""
import importlib.util
import json
import pathlib

from engine.contract import Finding, SignOff, Step, Tool

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("pl_lookahead_calc_tool", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

SIDE_OK, SIDE_BLANK = "Confirm assignments", "Proceed with blanks flagged"
SIGN, SEND_BACK = "Sign look-ahead as working list", "Send back to planner"



def _iso(value):
    """ISO date string; date/datetime objects are converted so comparisons stay string-safe."""
    if value is None or value == "":
        return None
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


def study_data(acts, data_date, weeks):
    """Code lists for the study prompt: started_before, no_crew, no_material, crew_on_two.

    Dates are compared as ISO strings. crew_on_two is any crew named on two or more selected
    activities (with their ids and early starts as given); it does not test date overlap —
    calc has no overlap check, and the study prompt asks only for crews named on two or more
    activities with those ids and dates.
    """
    sel = [{k: a.get(k) for k in ("id", "name", "early_start", "crew", "material")}
           for a in calc.select(acts, data_date, weeks)]
    dd = _iso(data_date)
    started_before = [{"id": a["id"], "name": a["name"], "early_start": _iso(a.get("early_start")),
                       "material": a.get("material")}
                      for a in sel if _iso(a.get("early_start")) and _iso(a.get("early_start")) < dd]
    no_crew = [{"id": a["id"], "name": a["name"]} for a in sel if not a.get("crew")]
    no_material = [{"id": a["id"], "name": a["name"]} for a in sel if not a.get("material")]
    by_crew = {}
    for a in sel:
        if a.get("crew"):
            by_crew.setdefault(a["crew"], []).append({"id": a["id"], "early_start": _iso(a.get("early_start"))})
    crew_on_two = [{"crew": crew, "activities": rows} for crew, rows in by_crew.items() if len(rows) >= 2]
    crew_on_two.sort(key=lambda x: x["crew"])
    return {"data_date": dd, "activities": sel, "started_before": started_before,
            "no_crew": no_crew, "no_material": no_material, "crew_on_two": crew_on_two}


class ThreeWeekLookAhead(Tool):
    id = "planner.three-week-look-ahead"
    department = "planner"
    signoff_by = "Site manager"

    @staticmethod
    def _inp(ctx):
        i = ctx.input or {}
        g = lambda k: i[k] if i.get(k) is not None else DEMO[k]
        return (g("activities"), g("data_date"), g("lookahead_weeks"),
                i.get("capacity_crew_days_per_week", DEMO["capacity_crew_days_per_week"]), g("key_date"))

    def steps(self):
        def get_data(ctx):
            acts, dd, weeks, cap, key = self._inp(ctx)
            start, end = calc.window(dd, weeks)
            return {"data_date": dd, "window": [start.isoformat(), end.isoformat()], "weeks": weeks,
                    "activities_in_file": len(acts), "capacity": cap,
                    "capacity_source": DEMO["capacity_source"] if cap == DEMO["capacity_crew_days_per_week"] else "supplied by user",
                    "note": "crews and materials from the network's assignment fields; dates recomputed by lib/cpm.py in the calculate step"}

        def normalise(ctx):
            acts, dd, weeks, *_ = self._inp(ctx)
            miss = calc.missing_assignments(acts, dd, weeks)
            for m in miss:
                ctx.finding(Finding("medium", f"{m['id']}: crew or material missing", "Shown blank and flagged."))
            return {"missing": miss, "selected": [a["id"] for a in calc.select(acts, dd, weeks)]}

        def confirm_assignments(ctx):
            n = ctx.results["normalise"]
            return SignOff("Crews and materials: confirm the side table, or proceed with blanks flagged.",
                           shows={"activities_with_missing_assignment": n["missing"], "selected": n["selected"],
                                  "all_assigned": not n["missing"]},
                           options=[SIDE_OK, SIDE_BLANK])

        def study(ctx):
            acts, dd, weeks, *_ = self._inp(ctx)
            return ctx.llm("study", study_data(acts, dd, weeks))

        def calculate(ctx):
            acts, dd, weeks, cap, key = self._inp(ctx)
            net = (ctx.input or {}).get("network") or DEMO["network"]
            rows = calc.recompute(net)                       # lib/cpm.py: early/late dates, float, critical
            diffs = calc.compare_with_input(rows, acts)      # input schedule as stated vs recomputed
            L = calc.build_lookahead(rows, dd, weeks, cap, key)
            L["cpm"] = {"source": "lib/cpm.py recompute of the network", "differences_from_input": diffs,
                        "input_activities_compared": len([a for a in acts if not a.get("milestone")])}
            L["rule_checks"] = calc.rule_checks(L["activities"], rows, net["relationships"], dd, (ctx.input or {}).get("thresholds"))
            return L

        def check(ctx):
            L = ctx.results["calculate"]
            for d in L["cpm"]["differences_from_input"]:
                ctx.finding(Finding("medium", f"{d['id']}: recomputed {d['field']} differs from the input schedule",
                                    f"input {d['input']}, recomputed {d['recomputed']}; the recomputed value is used."))
            for c in L["constraints"]:
                if c["breached"]:
                    ctx.finding(Finding(c["severity"],
                        f"{c['id']} {c['name']}: computed finish {c['computed_early_finish']} is {c['slip_calendar_days']} calendar days "
                        f"({c['slip_working_days']} working days) after the {c['constraint_type']} constraint {c['stated_constraint_date']}",
                        f"Stated constraint {c['stated_constraint_date']} ({c['constraint_type']}); computed early finish "
                        f"{c['computed_early_finish']}; total float {c['total_float_wd']} working days. "
                        f"Contractual: {'yes' if c['contractual'] else 'no'} ({c['contractual_basis']}). "
                        "Dates are recalculated by our own code, not verified against P6."))
            for f in L["flags"]["capacity_over"]:
                ctx.finding(Finding("medium", f"{f['crew']} over capacity in {f['week']}",
                                    f"{f['crew_days']} crew-days against an assumed {f['capacity']} (assumption, not a P6 limit)."))
            for f in L["flags"]["need_by_past"]:
                ctx.finding(Finding("medium", f"{f['id']}: material need-by {f['need_by']} is before the data date",
                                    f"{f['material']}: check it is on site (work already started)."))
            for c in L["rule_checks"]["checks"]:
                if c["status"] == "fail":
                    ctx.finding(Finding(c["severity"], "Rule failed: " + c["title"], c["text"] + " (rule " + c["rule"] + ")"))
            for i in L["flags"]["no_crew"]:
                ctx.finding(Finding("medium", f"{i}: no crew assigned", ""))
            ctx.finding(Finding("info", f"{L['counts']['critical']} of {L['counts']['in_window']} window activities are critical",
                                ", ".join(L["counts"]["critical_ids"])))
            if L["outside_window"]:
                ctx.finding(Finding("info", "Outside the cut", ", ".join(L["outside_window"])))
            return L["flags"]

        def draft_note(ctx):
            L = ctx.results["calculate"]
            data = {k: L[k] for k in ("window", "activities", "crew_loading", "weekly_loading", "materials",
                                      "flags", "counts", "outside_window", "constraints")}
            text = ctx.llm("draft_note", data)
            bad = calc.foreign_numbers(text, {**data, "disclaimer": L["disclaimer"]})
            if bad:
                ctx.finding(Finding("high", "Make-ready note contains figures not in the code result", ", ".join(bad)))
            return text

        def produce(ctx):
            L = ctx.results["calculate"]
            return {"activities": L["activities"], "constraints": L["constraints"], "crew_loading": L["crew_loading"],
                    "weekly_loading": L["weekly_loading"], "materials": L["materials"],
                    "draft_note": ctx.results["draft_note"],
                    "disclaimer": L["disclaimer"], "capacity_note": L["capacity_note"], "cpm": L["cpm"],
                    "check_on_site": L["flags"]["need_by_past"], "outside_the_cut": L["outside_window"],
                    "review_rules": L["rule_checks"]["checks"], "review_rules_note": L["rule_checks"]["note"],
                    "editable_copy": "adjustments stay on the look-ahead; the master programme is not changed"}

        def site_manager_signs(ctx):
            p = ctx.results["produce"]
            return SignOff("Adjust and sign the look-ahead as the working list for the next three weeks. "
                           "Signing accepts it as a site plan, not a change to the contract programme.",
                           shows={"activities": p["activities"], "constraints": p["constraints"], "crew_loading": p["crew_loading"],
                                  "weekly_loading": p["weekly_loading"], "materials": p["materials"],
                                  "draft_note": p["draft_note"], "disclaimer": p["disclaimer"],
                                  "capacity_note": p["capacity_note"],
                                  "cpm_differences_from_input": p["cpm"]["differences_from_input"],
                                  "check_on_site": p["check_on_site"], "outside_the_cut": p["outside_the_cut"],
                                  "review_rules": p["review_rules"], "review_rules_note": p["review_rules_note"]},
                           options=[SIGN, SEND_BACK])

        return [Step("get_data", "Get data", "code", get_data),
                Step("normalise", "Normalise (crews and materials filled or marked missing)", "code", normalise),
                Step("confirm_assignments", "Planner confirms crews and materials", "human", confirm_assignments),
                Step("study", "Study: likely make-ready issues (ai)", "agent", study),
                Step("calculate", "Calculate in code (calculated by code)", "code", calculate),
                Step("check", "Check (calculated by code)", "code", check),
                Step("draft_note", "Draft make-ready note (ai)", "agent", draft_note),
                Step("produce", "Produce output", "code", produce),
                Step("site_manager_signs", "Site manager adjusts and signs", "human", site_manager_signs)]
