"""Run one tool on one project's input in demo (mock) mode and print what it found.

    uv run python projects/_build/try_tool.py <project-id> <tool-id> [--answer TEXT] [--json]
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402


def run(project: str, tool: str, answers: list[str] | None = None) -> dict:
    inp = json.loads((ROOT / "projects" / project / "inputs" / f"{tool}.json").read_text())
    tmp = Path(tempfile.mkdtemp())
    eng = Engine(Store(tmp / "e.db"), Llm(mode="mock", cost_log=tmp / "c.jsonl"))
    rid = eng.start(tool, inp)
    run = eng.execute(rid)
    queue = list(answers or [])
    for _ in range(12):  # answer each sign-off: the given answers first, then the first (default) option
        if run["status"] != "waiting":
            break
        pending = [s for s in eng.detail(rid)["signoffs"] if s.get("answer") is None]
        run = eng.resume(rid, queue.pop(0) if queue else pending[-1]["options"][0])
    d = eng.detail(rid)
    d["status"] = run["status"]
    return d


if __name__ == "__main__":
    proj, tool = sys.argv[1], sys.argv[2]
    ans = sys.argv[sys.argv.index("--answer") + 1:sys.argv.index("--answer") + 2] if "--answer" in sys.argv else []
    d = run(proj, tool, ans)
    print("STATUS", d["status"])
    for f in d["findings"]:
        print(f"  [{f['severity']}] {f['title']}")
    if "--json" in sys.argv:
        for s in d["steps"]:
            print("STEP", s["step_id"], json.dumps(s.get("result"), default=str)[:600])
