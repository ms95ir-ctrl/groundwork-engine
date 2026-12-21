"""Demo-mode run of buyer.quote-levelling: offline, mock model, signs off as the Buyer.

    uv run python tools/buyer/quote-levelling/run_demo.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(ROOT))
from engine.registry import discover, prompt_loader_for  # noqa: E402
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402


def main(answer: str = "approve") -> None:
    tmp = Path(tempfile.mkdtemp(prefix="gw-ql-"))
    try:
        llm = Llm(mode="mock", cost_log=tmp / "cost-log.jsonl", prompt_loader=prompt_loader_for(HERE))
        tools = {k: v for k, v in discover().items() if k == "buyer.quote-levelling"}
        eng = Engine(Store(tmp / "engine.db"), llm, tools)
        print(f"buyer.quote-levelling demo (mode={llm.mode}, offline, no key)")
        rid = eng.start("buyer.quote-levelling", {})
        run = eng.execute(rid)
        print(f"run {rid}: {run['status']}")
        d = eng.detail(rid)
        for s in d["steps"]:
            print(f"  step {s['step_id']:10} [{s['kind']:5}] {s['status']}")
        print()
        print(next(s for s in d["steps"] if s["step_id"] == "output")["result"]["sheet"])
        so = d["signoffs"][0]
        print(f"SIGN-OFF ASKED ({so['question']}) options={so['options']}")
        print("  shows.comparison:", so["shows"]["comparison"])
        print("  shows.provisional_ranking:", so["shows"]["provisional_ranking"])
        run = eng.resume(rid, answer)
        print(f"Buyer answered '{answer}' -> run {run['status']}")
        d = eng.detail(rid)
        print("  record:", next(s for s in d["steps"] if s["step_id"] == "record")["result"])
        print("findings:")
        for f in d["findings"]:
            print(f"  [{f['severity']}] {f['title']}: {f['detail']}")
        print(f"cost log total: USD {llm.total_cost():.2f}")
        assert run["status"] == "done" and llm.total_cost() == 0.0
        print("DEMO OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main(*sys.argv[1:2])
