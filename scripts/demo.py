"""make demo: no key, no network. Runs the dummy tool end to end in mock mode and prints a summary."""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp(prefix="gw-demo-"))
    try:
        llm = Llm(mode="mock", cost_log=tmp / "cost-log.jsonl")
        eng = Engine(Store(tmp / "engine.db"), llm)
        print(f"Groundwork engine demo (mode={llm.mode}, no key needed)")
        print("tools:", ", ".join(t["id"] for t in eng.list_tools()))
        rid = eng.start("demo.totals", {"numbers": [12, 30, 58]})
        run = eng.execute(rid)
        print(f"run {rid}: {run['status']} (paused for sign-off)")
        so = eng.detail(rid)["signoffs"][0]
        print(f"  sign-off asked: {so['question']} shows sum={so['shows']['sum']} options={so['options']}")
        run = eng.resume(rid, "Sign off")
        print(f"  person answered 'Sign off' -> run {run['status']}")
        d = eng.detail(rid)
        for s in d["steps"]:
            print(f"  step {s['step_id']:8} [{s['kind']:5}] {s['status']}")
        for f in d["findings"]:
            print(f"  finding [{f['severity']}] {f['title']}: {f['detail']}")
        print("  events:", " > ".join(e["type"] for e in eng.store.events(rid)))
        print(f"cost log: {llm.cost_log}")
        print(f"cost log total: USD {llm.total_cost():.2f} (cap USD {llm.cap_usd:.2f}/night)")
        assert run["status"] == "done" and (llm.mode == "live" or llm.total_cost() == 0.0)
        print("DEMO OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
