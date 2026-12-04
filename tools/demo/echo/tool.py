"""Dummy tool: proves code -> agent -> sign-off -> code end to end. Not one of the 18."""
from engine.contract import Tool, Step, SignOff, Finding, RunContext


def total(numbers):
    return {"count": len(numbers), "sum": sum(numbers)}


class DemoTotals(Tool):
    id = "demo.totals"
    department = "demo"
    signoff_by = "Demo"

    def steps(self):
        def calc(ctx: RunContext):
            nums = ctx.input.get("numbers", [3, 5, 8])
            r = total(nums)
            if r["sum"] > 100:
                ctx.finding(Finding("medium", "Large total", f"Sum is {r['sum']}"))
            ctx.finding(Finding("info", "Counted", f"{r['count']} numbers"))
            return r

        def draft(ctx: RunContext):
            return ctx.llm("summary", ctx.results["calc"])

        def ask(ctx: RunContext):
            if ctx.answers.get("signoff"):  # resume rule: answered -> return the answer
                return {"answer": ctx.answers["signoff"], "note": ctx.notes.get("signoff", "")}
            return SignOff("Is this summary right?", shows={"draft": ctx.results["draft"], **ctx.results["calc"]})

        def publish(ctx: RunContext):
            return {"published": True, "sum": ctx.results["calc"]["sum"], "approved_by": ctx.answers["signoff"]}

        return [Step("calc", "Add the numbers (code)", "code", calc),
                Step("draft", "Draft the summary (agent)", "agent", draft),
                Step("signoff", "Demo signs off (human)", "human", ask),
                Step("publish", "Publish (code)", "code", publish)]
