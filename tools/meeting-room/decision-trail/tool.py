"""Decision trail (spec PR #56). Code orders, ages and counts; the agent classifies and drafts; the director confirms."""
import importlib.util
import json
import pathlib
import re

from engine.contract import Finding, SignOff, Step, Tool

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_trail_calc_tool", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

CONFIRM, OUT_OF_SCOPE, MISSING = "Confirm trail", "Mark row out of scope", "Note missing document"


def _classification(ctx, data):
    text = ctx.llm("study", data)
    out = None
    m = re.search(r"\{.*\}", text, re.S)
    if m and not text.startswith("[mock draft"):
        try:
            out = json.loads(m.group(0))
        except ValueError:
            out = None
    if isinstance(out, dict) and isinstance(out.get("classification"), list):
        return {"source": "model", "draft": text, "classification": out["classification"]}
    rp = ((ctx.input or {}).get("replay") or {}).get("classification")
    if rp is not None:  # a project run carries its own code-built classification; the demo's answer is never used on it
        ctx.finding(Finding("info", "Demo mode: project replay classification",
                            "No model JSON was returned; the project's code-built classification was used. Code checks it the same way."))
        return {"source": "replay", "draft": text, "classification": rp}
    ctx.finding(Finding("info", "Demo mode: canned classification",
                        "No model JSON was returned; the canned answer for the synthetic file was used. Code checks it the same way."))
    return {"source": "canned", "draft": text, "classification": DEMO["classification"]}


class DecisionTrail(Tool):
    id = "meeting-room.decision-trail"
    department = "meeting-room"
    signoff_by = "Director"

    @staticmethod
    def _inp(ctx):
        i = ctx.input or {}
        return (i.get("topic") or DEMO["topic"], i.get("documents") or DEMO["documents"],
                i.get("as_of") or DEMO["as_of"])

    def steps(self):
        def get_data(ctx):
            topic, docs, as_of = self._inp(ctx)
            listing = [{"id": d["id"], "date": d["date"], "kind": d["kind"]} for d in docs]
            return {"documents": docs, "draft": ctx.llm("get_data", {"topic": topic, "documents": listing})}

        def normalise(ctx):
            topic, docs, _ = self._inp(ctx)
            return {"draft": ctx.llm("normalise", {"topic": topic, "document_ids": [d["id"] for d in docs]}),
                    "scope_check_needed": False}

        def study(ctx):
            topic, docs, as_of = self._inp(ctx)
            return _classification(ctx, {"topic": topic, "documents": docs})

        def calculate(ctx):
            _, docs, as_of = self._inp(ctx)
            t = calc.build_trail(docs, ctx.results["study"]["classification"], as_of)
            t["counts_line"] = calc.counts_line(t)
            return t

        def check(ctx):
            t = ctx.results["calculate"]
            for f in t["failed"]:
                ctx.finding(Finding("medium", f"Cited text failed for {f['id']}", f["reason"]))
            for src in t["missing_sources"]:
                ctx.finding(Finding("medium" if src != "instruction" else "info", f"No {src} in the set (flag)",
                                    f"The set holds no {src}; shown as a flag, nothing is assumed."))
            for nf in t["not_found"]:
                sev = "high" if t["contradiction"] else "info"
                ctx.finding(Finding(sev, f"Missing class the director would expect: {nf['label']} (explicit 'not found' row, not omitted)",
                                    "A statement of intent sits next to a qualified in-principle agreement; no instruction in the file."
                                    if t["contradiction"] else "Expected class absent from the file."))
            return {"verified_rows": len(t["rows"]), "failed": t["failed"], "not_found": t["not_found"],
                    "contradiction": t["contradiction"]}

        def produce(ctx):
            t = ctx.results["calculate"]
            data = {"rows": t["rows"], "not_found": t["not_found"], "counts_line": t["counts_line"]}
            text = ctx.llm("produce", data)
            bad = calc.foreign_numbers(text, data)
            if bad:
                ctx.finding(Finding("high", "Status draft contains figures not in the code result", ", ".join(bad)))
            return text

        def director_confirms(ctx):
            topic, _, as_of = self._inp(ctx)
            t = ctx.results["calculate"]
            return SignOff("Is this trail a fair record of the file? Confirmation does not create an instruction.",
                           shows={"topic": topic, "as_of": as_of, "trail": t["rows"], "not_found": t["not_found"],
                                  "contradiction": ("Site email states intent to proceed; minutes still require written confirmation"
                                                    if t["contradiction"] else None),
                                  "counts_line": t["counts_line"], "status_draft": ctx.results["produce"]},
                           options=[CONFIRM, OUT_OF_SCOPE, MISSING])

        return [Step("get_data", "Get data (ai)", "agent", get_data),
                Step("normalise", "Normalise (ai)", "agent", normalise),
                Step("study", "Study (ai)", "agent", study),
                Step("calculate", "Calculate in code (calculated by code)", "code", calculate),
                Step("check", "Check cited text (calculated by code)", "code", check),
                Step("produce", "Produce output (ai)", "agent", produce),
                Step("director_confirms", "Director confirms trail", "human", director_confirms)]
