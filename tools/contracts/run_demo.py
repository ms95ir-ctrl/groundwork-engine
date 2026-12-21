"""Run a contracts tool end to end in DEMO mode: canned model answers (no model call, no key), real code maths.

    uv run --no-project --python 3.12 --with pyyaml python -m tools.contracts.run_demo notice-deadline-tracking [--answers confirm_awareness=confirm,decision=send]

Without answers the run stops at the first human step and prints what the person would see.
This is a stand-in until Platform's run loop is wired; it uses the engine.contract names only.
"""
import json
import sys

from engine.contract import RunContext
from lib import common as C

PLANNER = {"monthly-update-review": "MonthlyUpdateReview"}
TOOLS = {"change-register": "ChangeRegister", "notice-deadline-tracking": "NoticeDeadlineTracking",
         "delay-claim-build-up": "DelayClaimBuildUp"}


def run(tool_dir: str, answers: dict | None = None, log=print):
    if tool_dir in PLANNER:
        import importlib.util
        from pathlib import Path
        d = Path(__file__).resolve().parents[1] / "planner" / tool_dir
        sp = importlib.util.spec_from_file_location("planner_demo_tool", d / "tool.py")
        mod = importlib.util.module_from_spec(sp)
        sys.modules["planner_demo_tool"] = mod
        sp.loader.exec_module(mod)
        tool = getattr(mod, PLANNER[tool_dir])()
        llm = lambda n, data: (d / "fixtures" / "canned" / n).with_suffix(".json" if (d / "fixtures" / "canned" / f"{n}.json").exists() else ".txt").read_text()
    else:
        mod = C.load(tool_dir, "tool")
        tool = getattr(mod, TOOLS[tool_dir])()
        llm = C.canned_llm(tool_dir)
    ctx = RunContext(run_id=f"demo-{tool_dir}", tool_id=tool.id, _llm=llm,
                     _on_finding=lambda f: log(f"        finding [{f.severity}] {f.title}"))
    status, ctx, at = C.run_steps(tool, ctx, answers, log)
    return status, ctx, at


def main(argv):
    tool_dir = argv[1]
    answers = {}
    if "--answers" in argv:
        answers = dict(kv.split("=") for kv in argv[argv.index("--answers") + 1].split(","))
    print(f"DEMO MODE: canned model answers (no model call, no API key). Code steps calculate for real.\n"
          f"Answers supplied for human steps: {answers or 'none (the run will wait)'}\n")
    status, ctx, at = run(tool_dir, answers)
    print(f"\nRUN STATUS: {status}" + (f" at human step '{at}'" if at else ""))
    last = ctx.results[at] if at else None
    if last:
        sh = last["shows"]
        print("\n=== WHAT THE PERSON SEES ===")
        print(f"Question: {last['question']}\nOptions: {last['options']}\n")
        if isinstance(sh, dict):
            for k, v in sh.items():
                print(f"--- {k} ---")
                print(v if isinstance(v, str) else json.dumps(v, indent=1, ensure_ascii=False, default=str))
    print(f"\nFindings: {len(ctx.findings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
