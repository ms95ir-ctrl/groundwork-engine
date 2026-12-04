"""A1 Coordinator routing and A3 handover (brief 4 Dec), mock mode plus a faked provider. No network."""
import json
import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from engine import coordinator
from engine.runner import Engine
from engine.store import Store
from models.llm import SYSTEM, Llm

MATCH_PQC = "Please check the submitted programme for missing logic and open ends before it goes to the client"
MATCH_QL = "Level the supplier quotes for the steel package like for like and price the gaps"
NO_MATCH = "Book a table for dinner on Friday"


def _eng(tmp_path, llm=None):
    return Engine(Store(tmp_path / "e.db"), llm or Llm(mode="mock", cost_log=tmp_path / "c.jsonl", evidence_log=None))


def _client(tmp_path, llm=None, sync=True):
    e = _eng(tmp_path, llm)
    return TestClient(create_app(e, sync=sync)), e


def resp(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def fake_live(tmp_path, answers, seen=None):
    """A live Llm whose provider returns `answers` in order (no network)."""
    it = iter(answers)

    def comp(model, messages, mock_response=None, **k):
        if mock_response is not None:
            return resp(mock_response)
        if seen is not None:
            seen.append(messages)
        return resp(next(it))
    return Llm(mode="live", cost_log=tmp_path / "c.jsonl", evidence_log=None, completion=comp, cost_fn=lambda r: 0.0001)


def _handovers(eng, rid):
    return [{k: e[k] for k in e if k not in ("type", "run_id", "seq", "ts")}
            for e in eng.store.events(rid) if e["type"] == "agent.handover"]


# ---- A1: POST /api/route --------------------------------------------------------------------

def test_mock_route_two_matches_and_a_no_match(tmp_path):
    c, e = _client(tmp_path)
    a = c.post("/api/route", json={"text": MATCH_PQC}).json()
    b = c.post("/api/route", json={"text": MATCH_QL}).json()
    n = c.post("/api/route", json={"text": NO_MATCH}).json()
    assert set(a) == {"route_id", "tool_id", "department", "reason"}
    assert (a["tool_id"], a["department"]) == ("planner.programme-quality-check", "planner")
    assert (b["tool_id"], b["department"]) == ("buyer.quote-levelling", "buyer")
    assert n["tool_id"] is None and n["department"] is None and n["reason"]
    assert a["route_id"] != b["route_id"] and e.store.get_route(a["route_id"])["text"] == MATCH_PQC
    assert not (tmp_path / "c.jsonl").exists()          # mock routing is canned: no model call


def test_route_is_deterministic_in_mock(tmp_path):
    r1 = coordinator.route(_eng(tmp_path), MATCH_PQC)
    r2 = coordinator.route(_eng(tmp_path / "b"), MATCH_PQC)
    assert (r1["tool_id"], r1["reason"]) == (r2["tool_id"], r2["reason"])


def test_route_empty_text_is_400(tmp_path):
    c, _ = _client(tmp_path)
    assert c.post("/api/route", json={"text": "  "}).status_code == 400


def test_live_route_uses_model_pick_and_keeps_a_figure_free_reason(tmp_path):
    seen = []
    llm = fake_live(tmp_path, [json.dumps({"tool_id": "buyer.quote-levelling",
                                           "reason": "The request asks to compare supplier quotes like for like. Extra."})], seen)
    r = coordinator.route(_eng(tmp_path, llm), MATCH_QL)
    assert r["tool_id"] == "buyer.quote-levelling"
    assert r["reason"] == "The request asks to compare supplier quotes like for like."   # one sentence
    sys_msg = seen[0][0]["content"]
    assert sys_msg.startswith(coordinator.COORDINATOR_SYSTEM) and sys_msg.endswith(SYSTEM)
    assert "buyer.quote-levelling" in seen[0][1]["content"]                             # catalog in the data


def test_live_route_reason_with_invented_figure_is_replaced_by_canned(tmp_path):
    llm = fake_live(tmp_path, [json.dumps({"tool_id": "planner.programme-quality-check",
                                           "reason": "It finds the 14 open ends and the 2026-07-29 finish."})])
    r = coordinator.route(_eng(tmp_path, llm), MATCH_PQC)
    assert r["tool_id"] == "planner.programme-quality-check"
    assert "14" not in r["reason"] and "2026" not in r["reason"]
    assert r["reason"].startswith("Programme quality check in Planner fits best")
    assert _eng(tmp_path).store.get_route(r["route_id"])["source"] == "model+canned-reason"


def test_live_route_unknown_tool_or_null_is_no_match(tmp_path):
    for raw in [json.dumps({"tool_id": "planner.invented-tool", "reason": "x"}),
                json.dumps({"tool_id": None, "reason": "Nothing in the catalog books restaurants."})]:
        r = coordinator.route(_eng(tmp_path, fake_live(tmp_path, [raw])), NO_MATCH)
        assert r["tool_id"] is None and r["department"] is None


def test_live_route_garbage_or_provider_error_falls_back_to_canned_pick(tmp_path):
    r = coordinator.route(_eng(tmp_path, fake_live(tmp_path, ["not json at all"])), MATCH_PQC)
    assert r["tool_id"] == "planner.programme-quality-check"

    def boom(**k):
        if "mock_response" in k:
            return resp(k["mock_response"])
        raise ConnectionError("provider down")
    llm = Llm(mode="live", cost_log=tmp_path / "x.jsonl", evidence_log=None, completion=boom, cost_fn=lambda r: 0.0)
    r = coordinator.route(_eng(tmp_path, llm), MATCH_QL)
    assert r["tool_id"] == "buyer.quote-levelling"


# ---- A1: confirm = POST /api/runs {route_id} --------------------------------------------------

def test_confirm_route_runs_the_routed_tool_and_uses_the_reason(tmp_path):
    c, e = _client(tmp_path)
    r = c.post("/api/route", json={"text": MATCH_PQC}).json()
    rid = c.post("/api/runs", json={"route_id": r["route_id"]}).json()["run_id"]
    run = e.store.get_run(rid)
    assert run["tool_id"] == "planner.programme-quality-check"
    assert e.store.get_route(r["route_id"])["run_id"] == rid
    first = _handovers(e, rid)[0]
    assert first["from"] == "coordinator" and r["reason"] in first["text"]


def test_confirm_route_404_and_409s(tmp_path):
    c, _ = _client(tmp_path)
    assert c.post("/api/runs", json={"route_id": "rt-nope"}).status_code == 404
    n = c.post("/api/route", json={"text": NO_MATCH}).json()
    assert c.post("/api/runs", json={"route_id": n["route_id"]}).status_code == 409        # no match
    r = c.post("/api/route", json={"text": MATCH_PQC}).json()
    assert c.post("/api/runs", json={"route_id": r["route_id"], "tool_id": "buyer.quote-levelling"}).status_code == 409
    assert c.post("/api/runs", json={"route_id": r["route_id"], "tool_id": r["tool_id"]}).status_code == 201
    assert c.post("/api/runs", json={"route_id": r["route_id"]}).status_code == 409        # already used
    assert c.post("/api/runs", json={}).status_code == 400


def test_hand_pick_unchanged_and_inputs_alias(tmp_path):
    c, e = _client(tmp_path)
    r1 = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [1, 2]}})
    r2 = c.post("/api/runs", json={"tool_id": "demo.totals", "inputs": {"numbers": [3, 4]}})
    assert r1.status_code == r2.status_code == 201
    assert e.store.get_run(r1.json()["run_id"])["input"] == {"numbers": [1, 2]}
    assert e.store.get_run(r2.json()["run_id"])["input"] == {"numbers": [3, 4]}
    assert c.post("/api/runs", json={"tool_id": "planner.nope"}).status_code == 404
    first = _handovers(e, r1.json()["run_id"])[0]
    assert first["text"] == "Request received. Handing to Demo for demo.totals."


# ---- A3: handover ----------------------------------------------------------------------------

def test_handover_events_in_order_with_only_from_to_text(tmp_path):
    e = _eng(tmp_path)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    evs = e.store.events(rid)
    types = [x["type"] for x in evs]
    assert types[:6] == ["run.started", "node.status", "agent.handover", "node.status", "agent.handover", "node.status"]
    h = _handovers(e, rid)
    assert [(x["from"], x["to"]) for x in h] == [("coordinator", "department:planner"),
                                                  ("department:planner", "step:get-data")]
    assert all(set(x) == {"from", "to", "text"} for x in h)
    nodes = [(x["node"], x["status"]) for x in evs[:6] if x["type"] == "node.status"]
    assert nodes == [("coordinator", "running"), ("coordinator", "done"), ("department:planner", "running")]


def test_handover_not_repeated_on_resume(tmp_path):
    e = _eng(tmp_path)
    rid = e.start("demo.totals", {"numbers": [1, 2]})
    assert e.execute(rid)["status"] == "waiting"
    assert len(_handovers(e, rid)) == 2
    assert e.resume(rid, "Sign off")["status"] == "done"
    assert len(_handovers(e, rid)) == 2


def test_mock_handover_makes_no_model_call(tmp_path):
    e = _eng(tmp_path)
    rid = e.start("demo.totals", {"numbers": [5]})
    e.execute(rid)
    prompts = [json.loads(l)["prompt"] for l in (tmp_path / "c.jsonl").read_text().splitlines()]
    assert not any("handover" in p for p in prompts)


def _one_tool_per_department():
    by = {}
    for tid in sorted(c["id"] for c in coordinator.catalog()):
        by.setdefault(tid.split(".", 1)[0], tid)
    return [by[d] for d in ("planner", "buyer", "contracts", "meeting-room", "qs-office", "site-gate")]


@pytest.mark.parametrize("tool_id", _one_tool_per_department())
def test_live_handover_two_model_messages_with_department_prompt(tmp_path, tool_id):
    dept = tool_id.split(".", 1)[0]
    name, signer = coordinator.dept_name(dept), coordinator.catalog_entry(tool_id)["signoff_by"]
    c_say = f"{name} team, please take this request; {signer} signs off."
    d_say = f"Starting with the first step of this tool; {signer} signs off at the end."
    seen = []
    llm = fake_live(tmp_path, [c_say, d_say] + ["draft"] * 40, seen)
    e = _eng(tmp_path, llm)
    rid = e.start(tool_id)
    e.execute(rid)
    h = _handovers(e, rid)
    assert [(x["from"], x["to"]) for x in h][0] == ("coordinator", f"department:{dept}")
    assert h[0]["text"] == c_say and h[1]["text"] == d_say and e.store.handover_notes(rid) == []
    from engine.departments import system_prompt
    assert seen[0][0]["content"].startswith(coordinator.COORDINATOR_SYSTEM)
    assert seen[1][0]["content"].startswith(system_prompt(dept)) and seen[1][0]["content"].endswith(SYSTEM)
    assert c_say not in seen[1][-1]["content"]                       # the coordinator's text is not sent on
    lines = [json.loads(l) for l in (tmp_path / "c.jsonl").read_text().splitlines()]
    assert [l["prompt"] for l in lines[:2]] == ["coordinator.handover", f"{dept}.handover"]
    assert all(l["tool_id"] == tool_id for l in lines)                 # handover lines carry the run's tool


def test_department_text_never_contains_the_coordinator_text_even_if_the_model_echoes_its_data(tmp_path):
    """A fake model that answers the department call by echoing everything it was given: the coordinator's
    sentence is not in that data, so it cannot come back."""
    coord = "Planner, please check this submitted programme before it goes out."
    seen = []

    def comp(model, messages, mock_response=None, **k):
        if mock_response is not None:
            return resp(mock_response)
        user = messages[-1]["content"]
        task = user.split("\n", 1)[0]
        seen.append((task, user))
        if task == "Task: coordinator.route.":
            return resp(json.dumps({"tool_id": "planner.programme-quality-check", "reason": "It reviews programmes."}))
        if task == "Task: coordinator.handover.":
            return resp(coord)
        if task == "Task: planner.handover.":
            data = json.loads(user.split("DATA:\n", 1)[1])
            return resp(f"{data['tool']['name']} starts with {data['first_step']['title']}; "
                        f"route reason: {data.get('route_reason') or 'none'}; {data['tool']['signoff_by']} signs off.")
        return resp("draft")
    llm = Llm(mode="live", cost_log=tmp_path / "c.jsonl", evidence_log=None, completion=comp, cost_fn=lambda r: 0.0)
    c, e = _client(tmp_path, llm)
    rt = c.post("/api/route", json={"text": MATCH_PQC}).json()
    rid = c.post("/api/runs", json={"route_id": rt["route_id"]}).json()["run_id"]
    h = _handovers(e, rid)
    assert h[0]["text"] == coord and coord not in h[1]["text"] and not coordinator.repeats(h[1]["text"], coord)
    dept_user = next(u for task, u in seen if task == "Task: planner.handover.")
    assert coord not in dept_user and "coordinator_message" not in dept_user
    assert "route reason: It reviews programmes." in h[1]["text"]       # the route reason is passed on


def test_live_route_cost_line_is_tagged_coordinator(tmp_path):
    llm = fake_live(tmp_path, [json.dumps({"tool_id": None, "reason": "No tool books tables."})])
    coordinator.route(_eng(tmp_path, llm), NO_MATCH)
    line = json.loads((tmp_path / "c.jsonl").read_text().splitlines()[0])
    assert (line["tool_id"], line["mode"], line["prompt"]) == ("coordinator", "live", "coordinator.route")


def test_live_handover_with_invented_figure_falls_back_to_canned(tmp_path):
    c_bad, d_bad = "Planner, the finish is 2026-07-29 with 61 days negative float.", "We will fix all 9 failing checks by Friday 12th."
    llm = fake_live(tmp_path, [c_bad, c_bad, d_bad, d_bad] + ["draft"] * 10)   # each rejected draft gets one retry
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[0]["text"] == "Request received. Handing to Planner for planner.programme-quality-check."
    assert h[1]["text"].startswith("Planner takes planner.programme-quality-check: starting with")


def test_department_prompt_falls_back_to_catalog_when_files_missing(tmp_path, monkeypatch):
    import engine.departments as d
    monkeypatch.setattr(d, "DEPT_DIR", tmp_path / "no-such-dir")
    prompt, src = coordinator.department_system_prompt("qs-office")
    assert src == "fallback"
    assert "qs-office.monthly-valuation-check" in prompt and "never produce a figure" in prompt
    monkeypatch.undo()
    prompt, src = coordinator.department_system_prompt("qs-office")
    assert src == "config" and prompt == d.system_prompt("qs-office")


@pytest.mark.parametrize("dept", ["planner", "meeting-room", "qs-office", "buyer", "contracts", "site-gate"])
def test_every_department_prompt_loads_from_programmes_files(dept):
    prompt, src = coordinator.department_system_prompt(dept)
    assert src == "config" and prompt.strip()


# ---- A3 v2: the department message adds to the coordinator's, never repeats it --------------

def test_mock_handover_texts_differ_and_department_adds_tool_step_check_signoff(tmp_path):
    c, e = _client(tmp_path)
    for body in ({"tool_id": "planner.programme-quality-check"},
                 {"route_id": c.post("/api/route", json={"text": MATCH_PQC}).json()["route_id"]}):
        rid = c.post("/api/runs", json=body).json()["run_id"]
        h = _handovers(e, rid)
        a, b = h[0]["text"], h[1]["text"]
        assert a != b and not coordinator.repeats(b, a)
        assert "planner.programme-quality-check" in b and "Get data" in b and "Planner signs off" in b
        assert "missing logic" in b                                     # what it checks, from the catalog purpose
        assert not re.search(r"\d", b)                                  # rule 2: no numbers or dates


def test_live_department_handover_does_not_get_the_coordinator_message(tmp_path):
    seen = []
    llm = fake_live(tmp_path, ["Planner, please take this programme review.",
                               "Programme quality check starts with Get data, which reads the programme for missing "
                               "logic and open ends; the Planner signs off."] + ["draft"] * 10, seen)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[1]["text"].startswith("Programme quality check starts with Get data")
    user = seen[1][-1]["content"]
    assert "Planner, please take this programme review." not in user and "coordinator_message" not in user
    assert "do not repeat or paraphrase" in seen[1][0]["content"]
    assert '"first_step"' in user and '"purpose"' in user


def test_live_department_handover_that_repeats_the_coordinator_falls_back_to_canned(tmp_path):
    coord = "Please proceed with the Programme quality check; the Planner department will conduct it and sign off."
    llm = fake_live(tmp_path, [coord, "I'll start the tool. " + coord, "I'll start the tool. " + coord] + ["draft"] * 10)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[0]["text"] == coord
    assert h[1]["text"].startswith("Planner takes planner.programme-quality-check: starting with")


def test_live_department_handover_with_any_digit_falls_back_to_canned(tmp_path):
    digit = "Get data runs first and checks the open ends in step 2; the Planner signs off."
    llm = fake_live(tmp_path, ["Planner, over to you.", digit, digit] + ["draft"] * 10)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    assert _handovers(e, rid)[1]["text"].startswith("Planner takes planner.programme-quality-check")


def test_repeats_detects_copies_and_paraphrase_but_not_new_content():
    a = "Please proceed with the Programme quality check. The Planner department will conduct the inspection."
    assert coordinator.repeats("I'll initiate it. " + a, a)
    assert coordinator.repeats("The Planner department will conduct the inspection: proceed with the Programme quality check.", a)
    assert not coordinator.repeats("Get data reads the programme file for missing logic; the Planner signs off.", a)


# ---- A3 v3: purpose words do not count as a repeat; rejected drafts kept off the wire ----------

PQC_PURPOSE = ("A reviewer inspects a submitted programme for missing logic, open ends, odd constraints and "
               "unrealistic durations, then decides what to return to the planner.")


def test_repeats_ignores_the_tools_own_description_words():
    coord = ("Please proceed with the Programme quality check, reviewing missing logic, open ends, odd constraints "
             "and unrealistic durations; the Planner signs off.")
    dept = ("Get data starts the Programme quality check: it reads the submitted programme so the later steps can "
            "test missing logic, open ends, odd constraints and unrealistic durations; the Planner signs off.")
    assert coordinator.repeats(dept, coord)                                    # without the exclusion: a repeat
    assert not coordinator.repeats(dept, coord, "Programme quality check " + PQC_PURPOSE)
    assert coordinator.repeats("I'll start. " + coord, coord, PQC_PURPOSE)    # a verbatim copy still is


def test_mock_handover_has_no_notes_and_wire_shape_unchanged(tmp_path):
    c, e = _client(tmp_path)
    rid = c.post("/api/runs", json={"tool_id": "planner.programme-quality-check"}).json()["run_id"]
    assert e.store.handover_notes(rid) == []
    for ev in e.store.events(rid):
        if ev["type"] == "agent.handover":
            assert set(ev) - {"type", "run_id", "seq", "ts"} == {"from", "to", "text"}


def test_rejected_department_draft_is_stored_beside_the_event_not_on_the_wire(tmp_path):
    coord = "Please proceed with the Programme quality check; the Planner department will conduct it and sign off."
    copy = "I'll start the tool. " + coord
    c, e = _client(tmp_path, fake_live(tmp_path, [coord, copy, copy] + ["draft"] * 10))
    rid = c.post("/api/runs", json={"tool_id": "planner.programme-quality-check"}).json()["run_id"]
    h = [ev for ev in e.store.events(rid) if ev["type"] == "agent.handover"]
    notes = e.store.handover_notes(rid)
    assert [(n["seq"], n["src"], n["dst"], n["fallback"], n["rejected"], n["reason"]) for n in notes] == \
        [(h[1]["seq"], "department:planner", "step:get-data", True, copy, "repeats the coordinator")]
    assert h[1]["text"].startswith("Planner takes planner.programme-quality-check")   # canned on the wire
    sse = c.get(f"/api/runs/{rid}/events", params={"timeout": 0.2, "poll": 0.02}).text
    datas = [json.loads(l[6:]) for l in sse.splitlines() if l.startswith("data: ")]
    for d in datas:
        if d["type"] == "agent.handover":
            assert set(d) - {"type", "run_id", "seq", "ts"} == {"from", "to", "text"}
    assert "I'll start the tool." not in sse and "fallback" not in sse


def test_rejected_coordinator_draft_with_a_figure_is_noted(tmp_path):
    bad = "Planner, the finish is 2026-07-29 with 61 days negative float."
    e = _eng(tmp_path, fake_live(tmp_path, [bad, bad, "Get data starts; the Planner signs off."] + ["draft"] * 10))
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    (n,) = e.store.handover_notes(rid)
    assert (n["src"], n["fallback"], n["rejected"], n["reason"]) == ("coordinator", True, bad, "unsupported figure")
    assert _handovers(e, rid)[1]["text"] == "Get data starts; the Planner signs off."


def test_handover_notes_table_added_to_an_old_database(tmp_path):
    import sqlite3
    db = tmp_path / "old.db"
    Store(db)
    con = sqlite3.connect(db); con.execute("DROP TABLE handover_notes"); con.commit(); con.close()
    assert Store(db).handover_notes("r") == []


# ---- A3 guard: no claimed sign-off or result, at most two sentences, only the routed tool ---------

# Exact department handover texts recorded live on 4 Dec 2026 (a3-handover-v3.md and a3-handover-<dept>.md)
INVENTED_SIGNOFFS = {
    'planner.programme-quality-check': 'The tool that runs is planner.programme-quality-check, and the step that starts is Get data (agent), which will check for missing logic, open ends, odd constraints, and unrealistic durations; the Planner signs off. Planner Sign-off: I confirm that I have conducted a quality check on the submitted programme and found it to be free of missing logic, open ends, odd constraints, and unrealistic durations.',
    'buyer.po-invoice-matching': 'The buyer.po-invoice-matching tool runs, and the first step is "Get data (agent)," which will check the necessary data for matching purchase orders, delivery notes, and supplier invoices line by line; it is signed off by Accounts payable, with the project buyer if a flag is raised. Please sign off on the following: "I confirm that all necessary data for the Purchase order and invoice matching has been accurately gathered and is ready for the next steps."',
    'meeting-room.decision-trail': 'The tool that runs is meeting-room.handover-pack and the first step is get_data. This step will check the contents necessary for the handover, and the Director confirms the pack. **Draft for sign off:** I confirm that the data necessary for the handover-pack has been collected and is ready for review. Signed, [Your Name] Director',
    'qs-office.budget-against-forecast': 'The qs-office.budget-against-forecast tool runs, starting with the Get data step, which will check progress, earned value, and forecasts per package; the Commercial manager signs off. --- [Draft for Commercial manager sign-off] This is the draft recommendation for the budget against forecast comparison, encompassing progress, earned value, commitment-based EAC, and CPI-style EAC, including a divergence flag and unaccepted risk lines at full allowance. Please review and sign off accordingly.',
    'site-gate.daily-site-report': 'The tool that runs is site-gate.daily-site-report, and the first step that starts is "Get data: notes, headcount sheet, weather log," which will check the day\'s notes, headcount, and weather reading, and the Site manager signs off. Draft for sign off: "I confirm that the daily report accurately reflects the notes, headcount, and weather log for the day. Site Manager Signature: ______________________ Date: ______________________"',
}
CLEAN_CONTRACTS = 'The tool that runs is the contracts.change-register, and it starts with the "Get data" step to check for potential changes logged from the incoming file, which will be signed off by the Commercial manager.'


@pytest.mark.parametrize("tool_id", sorted(INVENTED_SIGNOFFS))
def test_recorded_invented_signoffs_are_rejected(tool_id):
    why = coordinator.handover_problem(INVENTED_SIGNOFFS[tool_id], tool_id)
    assert why and why.startswith("claims a sign-off or result"), why


def test_recorded_meeting_room_text_names_the_wrong_tool():
    text = INVENTED_SIGNOFFS["meeting-room.decision-trail"]
    assert coordinator.other_tool_named(text, "meeting-room.decision-trail") == "meeting-room.handover-pack"
    one = "The tool that runs is meeting-room.handover-pack and the first step is get_data."
    assert coordinator.handover_problem(one, "meeting-room.decision-trail").startswith("names another tool")
    assert coordinator.handover_problem("Decision trail starts with Get data; the Director signs off.",
                                        "meeting-room.decision-trail") is None


@pytest.mark.parametrize("text", [
    "I confirm the programme is ready.", "I, the undersigned, hereby sign off on the following decision.",
    "Sign-off: the data has been gathered.", "**Sign-off Confirmation** By signing below, I acknowledge the review.",
    "The register is approved.", "The quotes have been checked and are free of gaps.", "There are no issues with the file.",
    "Draft for sign off: all good.", "Please sign off on the following.", "Signature: ______",
])
def test_claimed_signoff_or_result_is_rejected(text):
    assert coordinator.handover_problem(text, "planner.programme-quality-check").startswith("claims a sign-off or result")


@pytest.mark.parametrize("text", [
    CLEAN_CONTRACTS,
    "Please proceed with the Decision trail tool. This request will be signed off by Mira Lang, the Director.",
    "Programme quality check starts with Get data; the Planner signs off after the checks.",
    "Over to Planner: this is to be signed off by the Planner once the steps have run.",
])
def test_saying_a_named_person_will_sign_off_later_is_allowed(text):
    tool = "contracts.change-register" if text == CLEAN_CONTRACTS else (
        "meeting-room.decision-trail" if "Decision trail" in text else "planner.programme-quality-check")
    assert coordinator.handover_problem(text, tool) is None


def test_more_than_two_sentences_is_rejected():
    three = "Over to Planner. Get data starts. The Planner signs off."
    assert coordinator.handover_problem(three, "planner.programme-quality-check") == "3 sentences; at most 2"
    assert coordinator.handover_problem("Over to Planner. Get data starts.", "planner.programme-quality-check") is None


def test_department_task_says_nothing_has_run_and_no_signoff():
    t = coordinator.DEPT_HANDOVER_TASK
    assert "No step has run yet" in t and "Do not write a sign-off" in t and "At most two sentences" in t


def test_rejected_department_draft_retried_once_with_the_reason_then_kept_on_success(tmp_path):
    bad = INVENTED_SIGNOFFS["planner.programme-quality-check"]
    good = "Programme quality check starts with Get data; the Planner signs off after the checks."
    seen = []
    e = _eng(tmp_path, fake_live(tmp_path, ["Over to Planner for a programme review.", bad, good] + ["draft"] * 10, seen))
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    assert _handovers(e, rid)[1]["text"] == good
    (n,) = e.store.handover_notes(rid)
    assert (n["src"], n["fallback"], n["retried"], n["rejected"], n["retry_rejected"]) == \
        ("department:planner", False, True, bad, None)
    assert n["reason"].startswith("claims a sign-off or result")
    retry_sys, retry_user = seen[2][0]["content"], seen[2][-1]["content"]
    assert "Your previous draft was rejected: claims a sign-off or result" in retry_sys
    assert '"rejected_draft_reason"' in retry_user and bad not in retry_user       # the reason, not the draft


def test_rejected_twice_falls_back_to_canned_and_keeps_both_drafts(tmp_path):
    one = INVENTED_SIGNOFFS["site-gate.daily-site-report"]
    two = "The tool that runs is site-gate.weekly-progress-report, starting with Get data."
    e = _eng(tmp_path, fake_live(tmp_path, ["Over to Site gate for today's report.", one, two] + ["draft"] * 10))
    rid = e.start("site-gate.daily-site-report")
    e.execute(rid)
    assert _handovers(e, rid)[1]["text"].startswith("Site gate takes site-gate.daily-site-report")   # canned
    (n,) = e.store.handover_notes(rid)
    assert (n["fallback"], n["retried"], n["rejected"], n["retry_rejected"]) == (True, True, one, two)
    assert n["reason"].startswith("claims a sign-off") and n["retry_reason"].startswith("names another tool")


def test_coordinator_text_is_guarded_too(tmp_path):
    claim = "I confirm the programme has been checked; over to Planner."
    e = _eng(tmp_path, fake_live(tmp_path, [claim, claim, "Get data starts; the Planner signs off."] + ["draft"] * 10))
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[0]["text"] == "Request received. Handing to Planner for planner.programme-quality-check."
    (n,) = e.store.handover_notes(rid)
    assert (n["src"], n["fallback"], n["retried"], n["rejected"], n["retry_rejected"]) == ("coordinator", True, True, claim, claim)
    assert set(h[0]) == {"from", "to", "text"}                      # wire shape unchanged


def test_handover_notes_retry_columns_added_to_a_file_from_earlier_tonight(tmp_path):
    import sqlite3
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE handover_notes(run_id TEXT, seq INTEGER, src TEXT, dst TEXT, fallback INTEGER, "
                "rejected TEXT, reason TEXT, PRIMARY KEY(run_id, seq))")
    con.execute("INSERT INTO handover_notes VALUES('r', 3, 'coordinator', 'department:x', 1, 'old', 'unsupported figure')")
    con.commit(); con.close()
    s = Store(db)
    (n,) = s.handover_notes("r")
    assert (n["rejected"], n["retried"], n["retry_rejected"]) == ("old", False, None)
    s.save_handover_note("r", 5, "department:x", "step:a", True, "d1", "r1", retried=True, retry_rejected="d2", retry_reason="r2")
    assert s.handover_notes("r")[1]["retry_rejected"] == "d2"


# ---- A3 guard: sign-off timing (C&C follow-up on d3582c5) ---------------------------------------
# Exact department sentences recorded live on 4 Dec 2026 (a3-handover-planner-v2.md:15, a3-handover-meeting-room-v2.md:15)
WRONG_TIMING = {
    "planner.programme-quality-check": 'planner.programme-quality-check will run, starting with the step "Get data (agent)" to check for submitted programme details. The Planner signs off on this step.',
    "meeting-room.decision-trail": "Running the meeting-room.decision-trail tool, the first step will check what was agreed, when, and what is still missing from the file. The Director will sign off on this step.",
}


@pytest.mark.parametrize("tool_id", sorted(WRONG_TIMING))
def test_recorded_signoff_on_this_step_is_rejected(tool_id):
    why = coordinator.handover_problem(WRONG_TIMING[tool_id], tool_id)
    assert why and why.startswith("puts the sign-off on this step or now"), why


@pytest.mark.parametrize("text", [
    "The Planner signs off on this step.", "The Director will sign off on this step.",
    "Get data starts; the Planner signs off now.", "The Site manager will now sign off.",
    "Sign-off happens now, before the checks.", "The Commercial manager signs off at this step.",
    "The Planner will sign off after the first step.",
])
def test_signoff_on_this_step_or_now_is_rejected(text):
    assert coordinator.handover_problem(text, "planner.programme-quality-check").startswith(
        "puts the sign-off on this step or now")


@pytest.mark.parametrize("text", [
    "Programme quality check starts with Get data; the Planner signs off at the end of the run.",
    "Get data checks the submitted programme; the Planner signs off once all the steps have run.",
    "The first step checks the programme for open ends, and the Planner signs off at the end.",
    "Over to Planner: this is to be signed off by the Planner after the last step.",
])
def test_naming_who_signs_off_at_the_end_still_passes(text):
    assert coordinator.handover_problem(text, "planner.programme-quality-check") is None


@pytest.mark.parametrize("second,expect_canned", [
    ("The Planner will sign off on this step.", True),
    ("Programme quality check starts with Get data; the Planner signs off at the end of the run.", False),
])
def test_wrong_timing_retries_once_then_falls_back_to_canned(monkeypatch, second, expect_canned):
    tool = "planner.programme-quality-check"
    drafts = iter([WRONG_TIMING[tool], second])
    seen = []

    def fake_draft(engine, prompt_name, data, dept, system, tool_id):
        seen.append(data.get("rejected_draft_reason"))
        return next(drafts), None

    monkeypatch.setattr(coordinator, "_live_draft", fake_draft)
    text, note = coordinator._live_text(None, "planner.handover", {}, "planner", "sys", "CANNED", tool,
                                        lambda s: coordinator.handover_problem(s, tool))
    assert len(seen) == 2 and seen[1].startswith("puts the sign-off on this step or now")  # exactly one retry
    assert note["reason"].startswith("puts the sign-off on this step or now") and note["retried"] is True
    assert (text == "CANNED") is expect_canned and note["fallback"] is expect_canned
    if not expect_canned:
        assert text == second
