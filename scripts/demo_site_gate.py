"""Run site-gate.daily-site-report end to end in demo (mock) mode: no key, no network."""
import shutil, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp(prefix="gw-sg-"))
    try:
        llm = Llm(mode="mock", cost_log=tmp / "cost.jsonl")
        eng = Engine(Store(tmp / "e.db"), llm)
        rid = eng.start("site-gate.daily-site-report")
        run = eng.execute(rid)
        print("status after execute:", run["status"])
        d = eng.detail(rid)
        for s in d["steps"]:
            print(f"  step {s['step_id']:10} [{s['kind']:5}] {s['status']}")
        so = d["signoffs"][0]
        print("SIGN-OFF:", so["question"], so["options"])
        print(so["shows"]["report"])
        for f in d["findings"]:
            print(f"  finding [{f['severity']}] {f['title']}")
        run = eng.resume(rid, "sign")
        d = eng.detail(rid)
        print("after 'sign':", run["status"], d["steps"][-1]["result"])
        print(f"cost USD {llm.total_cost():.2f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

main()
