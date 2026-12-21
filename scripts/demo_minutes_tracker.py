"""Run the star tool end to end in demo (mock) mode: no key, no network.
Headline path: chair confirms 12.1, rejects 12.2, then confirms the agenda."""
import pathlib, shutil, sys, tempfile, json
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.registry import prompt_loader_for  # noqa: E402
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402

TID = "meeting-room.minutes-action-tracker"
tmp = pathlib.Path(tempfile.mkdtemp(prefix="gw-mr-"))
try:
    llm = Llm(mode="mock", cost_log=tmp / "cost.jsonl",
              prompt_loader=prompt_loader_for(ROOT / "tools/meeting-room/minutes-action-tracker"))
    eng = Engine(Store(tmp / "e.db"), llm)
    print(f"Meeting room / Project information: minutes action tracker (mode={llm.mode})")
    rid = eng.start(TID)
    run = eng.execute(rid)
    d = eng.detail(rid)
    print(f"run {rid}: {run['status']} at {d['steps'][-1]['step_id']}")
    print("count line (before chair):", next(s for s in d["steps"] if s["step_id"] == "count_overdue")["result"]["count_line"])
    for r in next(s for s in d["steps"] if s["step_id"] == "count_overdue")["result"]["rows"]:
        print(f"  {r['id']:5} due {r['due']} {r['status']:36} vs_due={r['days_vs_due_text']} overdue={r['overdue_days']}")
    for answer in ["Confirm closure", "Reject match (stays open)", "Confirm agenda"]:
        so = [s for s in eng.detail(rid)["signoffs"] if s["answer"] is None][0]
        print(f"sign-off [{so['step_id']}] {so['question']}\n   shows: {json.dumps(so['shows'], ensure_ascii=False)[:330]}\n   chair answers: {answer}")
        run = eng.resume(rid, answer)
    d = eng.detail(rid)
    rc = next(s for s in d["steps"] if s["step_id"] == "recalc_after_chair")["result"]
    print("count line (after chair):", rc["count_line"])
    for r in rc["rows"]:
        print(f"  {r['id']:5} {r['status']:36} overdue={r['overdue_days']}")
    print("agenda draft:", next(s for s in d["steps"] if s["step_id"] == "draft_agenda")["result"][:300], "...")
    for f in d["findings"]:
        print(f"finding [{f['severity']}] {f['title']}")
    print("events:", " > ".join(e["type"] for e in eng.store.events(rid)))
    print(f"run status: {run['status']}; cost USD {llm.total_cost():.2f}")
    assert run["status"] == "done" and llm.total_cost() == 0
finally:
    shutil.rmtree(tmp, ignore_errors=True)
