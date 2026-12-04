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


def test_live_handover_two_model_messages_with_department_prompt(tmp_path):
    seen = []
    llm = fake_live(tmp_path, ["Planner team, please review this programme; the Planner signs off.",
                               "Starting with the programme read; the Planner signs off at the end."] + ["draft"] * 10, seen)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[0]["text"] == "Planner team, please review this programme; the Planner signs off."
    assert h[1]["text"] == "Starting with the programme read; the Planner signs off at the end."
    from engine.departments import system_prompt
    assert seen[0][0]["content"].startswith(coordinator.COORDINATOR_SYSTEM)
    assert seen[1][0]["content"].startswith(system_prompt("planner")) and seen[1][0]["content"].endswith(SYSTEM)
    lines = [json.loads(l) for l in (tmp_path / "c.jsonl").read_text().splitlines()]
    assert [l["prompt"] for l in lines[:2]] == ["coordinator.handover", "planner.handover"]
    assert all(l["tool_id"] == "planner.programme-quality-check" for l in lines)   # handover lines carry the run's tool


def test_live_route_cost_line_is_tagged_coordinator(tmp_path):
    llm = fake_live(tmp_path, [json.dumps({"tool_id": None, "reason": "No tool books tables."})])
    coordinator.route(_eng(tmp_path, llm), NO_MATCH)
    line = json.loads((tmp_path / "c.jsonl").read_text().splitlines()[0])
    assert (line["tool_id"], line["mode"], line["prompt"]) == ("coordinator", "live", "coordinator.route")


def test_live_handover_with_invented_figure_falls_back_to_canned(tmp_path):
    llm = fake_live(tmp_path, ["Planner, the finish is 2026-07-29 with 61 days negative float.",
                               "We will fix all 9 failing checks by Friday 12th."] + ["draft"] * 10)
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
    llm = fake_live(tmp_path, [coord, "I'll start the tool. " + coord] + ["draft"] * 10)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    h = _handovers(e, rid)
    assert h[0]["text"] == coord
    assert h[1]["text"].startswith("Planner takes planner.programme-quality-check: starting with")


def test_live_department_handover_with_any_digit_falls_back_to_canned(tmp_path):
    llm = fake_live(tmp_path, ["Planner, over to you.",
                               "Get data runs first and checks the open ends in step 2; the Planner signs off."] + ["draft"] * 10)
    e = _eng(tmp_path, llm)
    rid = e.start("planner.programme-quality-check")
    e.execute(rid)
    assert _handovers(e, rid)[1]["text"].startswith("Planner takes planner.programme-quality-check")


def test_repeats_detects_copies_and_paraphrase_but_not_new_content():
    a = "Please proceed with the Programme quality check. The Planner department will conduct the inspection."
    assert coordinator.repeats("I'll initiate it. " + a, a)
    assert coordinator.repeats("The Planner department will conduct the inspection: proceed with the Programme quality check.", a)
    assert not coordinator.repeats("Get data reads the programme file for missing logic; the Planner signs off.", a)
