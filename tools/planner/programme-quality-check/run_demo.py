"""Demo mode, fully offline and deterministic (mock model, no key, cost USD 0).
Run from the repo root:  python tools/planner/programme-quality-check/run_demo.py [answer]
Saves the output to demo-output.txt next to this file."""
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

TID = "planner.programme-quality-check"


def main(answer: str = "Return") -> list[str]:
    out: list[str] = []
    p = out.append
    tmp = Path(tempfile.mkdtemp(prefix="gw-qc-"))
    try:
        llm = Llm(mode="mock", cost_log=tmp / "cost-log.jsonl", prompt_loader=prompt_loader_for(HERE))
        eng = Engine(Store(tmp / "engine.db"), llm, {k: v for k, v in discover().items() if k == TID})
        p(f"planner.programme-quality-check demo (mode={llm.mode}, offline, no key)")
        rid = eng.start(TID, {})
        run = eng.execute(rid)
        p(f"run {rid}: {run['status']} (first sign-off: threshold set)")
        so = next(x for x in eng.detail(rid)["signoffs"] if x["step_id"] == "thresholds")
        p(f"SIGN-OFF 1 ASKED: {so['question']} options={so['options']}")
        run = eng.resume(rid, "Confirm thresholds")
        p(f"Reviewer answered 'Confirm thresholds' -> run {run['status']}")
        d = eng.detail(rid)
        p(f"(run {run['status']} at the reviewer decision)")
        for s in d["steps"]:
            p(f"  step {s['step_id']:10} [{s['kind']:5}] {s['status']}")
        pack = next(s for s in d["steps"] if s["step_id"] == "output")["result"]
        p("")
        p(f"HEADLINE: {pack['headline']}")
        p(f"Recomputed finish {pack['recomputed_finish']}; key date {pack['key_date']}; margin {pack['margin_calendar_days']} calendar days")
        p("Longest path: " + " -> ".join(pack["longest_path"]))
        for r in pack["rows"]:
            p(f"  [{r['status'].upper():4}] {r['id']:20} {r['value']:>6} {r['unit']:3} (limit {r['limit']})")
        p("Draft comment list (reviewer decides):")
        for c in pack["draft_comment_list"]:
            p(f"  {c['n']}. {c['check']}: {', '.join(c['ids'])}")
        p("Threshold note: " + pack["threshold_note"])
        p("Disclaimer: " + pack["disclaimer"])
        so = next(x for x in eng.detail(rid)["signoffs"] if x["step_id"] == "signoff")
        p(f"SIGN-OFF 2 ASKED: {so['question']} options={so['options']}")
        p("  shows.critical_path_test_why: " + so["shows"]["critical_path_test_why"])
        run = eng.resume(rid, answer)
        p(f"Reviewer answered '{answer}' -> run {run['status']}")
        d = eng.detail(rid)
        p("  record: " + str(next(s for s in d["steps"] if s["step_id"] == "record")["result"]))
        p("findings:")
        for f in d["findings"]:
            p(f"  [{f['severity']}] {f['title']}: {f['detail']}")
        p(f"cost log total: USD {llm.total_cost():.2f}")
        assert run["status"] == "done" and llm.total_cost() == 0.0
        p("DEMO OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


if __name__ == "__main__":
    lines = main(*sys.argv[1:2])
    text = "\n".join(lines)
    print(text)
    (HERE / "demo-output.txt").write_text(text + "\n")
