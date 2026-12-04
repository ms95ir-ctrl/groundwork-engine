import json
import time
from fastapi.testclient import TestClient
from api.app import create_app
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm


def mk(tmp_path, sync=False):
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    return TestClient(create_app(e, sync=sync))


def parse_sse(text):
    out = []
    for block in text.strip().split("\n\n"):
        d = dict(l.split(": ", 1) for l in block.splitlines())
        ev = json.loads(d["data"])
        assert d["event"] == ev["type"] and int(d["id"]) == ev["seq"]  # wire rules
        assert {"type", "run_id", "seq", "ts"} <= ev.keys()
        out.append(ev)
    return out


def wait_status(c, rid, status):
    for _ in range(200):
        if c.get(f"/api/runs/{rid}").json()["status"] == status:
            return
        time.sleep(0.02)
    raise AssertionError(f"never reached {status}")


def test_tools_and_cost(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_DEMO_TOOLS", raising=False)
    c = mk(tmp_path)
    tools = c.get("/api/tools").json()["tools"]
    ids = [t["id"] for t in tools]
    assert "demo.totals" not in ids
    assert len(tools) == 18
    assert c.get("/api/cost").json()["total_usd"] == 0.0
    # still registered on the engine, and listed when the flag is set
    assert "demo.totals" in c.app.state.engine.tools
    monkeypatch.setenv("GW_DEMO_TOOLS", "1")
    t = next(t for t in c.get("/api/tools").json()["tools"] if t["id"] == "demo.totals")
    assert t["id"] == "demo.totals" and t["department_name"] == "Demo" and t["starred"] is False


def test_end_to_end_event_sequence_over_http(tmp_path):
    c = mk(tmp_path)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [10, 20]}}).json()["run_id"]
    wait_status(c, rid, "waiting")
    # stream is open while waiting: read what exists so far
    mid = parse_sse(c.get(f"/api/runs/{rid}/events", params={"timeout": 0.3, "poll": 0.02}).text)
    assert mid[-1]["type"] == "run.waiting"
    req = [e for e in mid if e["type"] == "signoff.requested"][0]
    assert req["options"] == ["Sign off", "Send back", "Annotate"] and req["outcomes"]["Send back"] == "send_back" and req["by"] == "Demo"
    assert req["shows"]["sum"] == 30 and req["signoff_id"] == "so-signoff"
    # bad choice / wrong state
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "maybe"}).status_code == 400
    assert c.post(f"/api/runs/{rid}/signoff", json={"signoff_id": req["signoff_id"], "choice": "Annotate", "note": "ok"}).json() == {"ok": True}
    wait_status(c, rid, "done")
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"}).status_code == 409
    evs = parse_sse(c.get(f"/api/runs/{rid}/events", params={"poll": 0.02, "timeout": 10}).text)
    assert [e["seq"] for e in evs] == list(range(1, len(evs) + 1))
    seq = [(e["type"], e.get("node") or e.get("step_id") or "") for e in evs
           if e["type"] != "finding.created"]
    hand = [(e["from"], e["to"]) for e in evs if e["type"] == "agent.handover"]
    assert hand == [("coordinator", "department:demo"), ("department:demo", "step:calc")]
    assert seq == [
        # A3 (brief 4 Dec): the fixed Coordinator sentence became two agent.handover events
        ("run.started", ""), ("node.status", "coordinator"), ("agent.handover", ""), ("node.status", "coordinator"),
        ("agent.handover", ""),
        ("node.status", "department:demo"),
        ("step.started", "calc"), ("node.status", "step:calc"), ("code.result", "calc"),
        ("step.finished", "calc"), ("node.status", "step:calc"),
        ("step.started", "draft"), ("node.status", "step:draft"), ("agent.message", "draft"),
        ("step.finished", "draft"), ("node.status", "step:draft"),
        ("step.started", "signoff"), ("node.status", "step:signoff"), ("node.status", "step:signoff"),
        ("signoff.requested", "signoff"), ("run.waiting", "signoff"),
        ("signoff.resolved", ""), ("step.finished", "signoff"), ("node.status", "step:signoff"),
        ("node.status", "department:demo"),
        ("step.started", "publish"), ("node.status", "step:publish"), ("code.result", "publish"),
        ("step.finished", "publish"), ("node.status", "step:publish"),
        ("node.status", "department:demo"), ("run.finished", ""),
    ], seq
    fin = [e for e in evs if e["type"] == "finding.created"][0]["finding"]
    assert fin == {"id": "f1", "severity": "info", "title": "Counted", "detail": "2 numbers", "status": "Open"}
    resolved = [e for e in evs if e["type"] == "signoff.resolved"][0]
    assert resolved["choice"] == "Annotate" and resolved["note"] == "ok"
    # Last-Event-ID replay
    rep = parse_sse(c.get(f"/api/runs/{rid}/events", headers={"Last-Event-ID": "5"}).text)
    assert [e["seq"] for e in rep] == [e["seq"] for e in evs if e["seq"] > 5]


def test_send_back_fails_run(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    c.post(f"/api/runs/{rid}/signoff", json={"choice": "Send back"})
    evs = parse_sse(c.get(f"/api/runs/{rid}/events").text)
    assert [e["type"] for e in evs][-5:] == ["signoff.resolved", "step.failed", "node.status", "node.status", "run.failed"]
    assert evs[-1]["type"] == "run.failed" and "Sent back by Demo" in evs[-1]["error"]


def test_chat_and_findings(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [500]}}).json()["run_id"]
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "why?"}).json() == {"ok": True}
    r = c.patch(f"/api/runs/{rid}/findings/f1", json={"status": "Confirmed"})
    assert r.json()["status"] == "Confirmed" and r.json()["severity"] == "medium"
    assert c.patch(f"/api/runs/{rid}/findings/f1", json={"status": "Bad"}).status_code == 400
    assert c.patch(f"/api/runs/{rid}/findings/f9", json={"status": "Open"}).status_code == 404
    types = [e["type"] for e in c.app.state.engine.store.events(rid)]
    assert types.count("chat.message") == 2 and "finding.updated" in types


def test_404s(tmp_path):
    c = mk(tmp_path, sync=True)
    assert c.post("/api/runs", json={"tool_id": "no.such"}).status_code == 404
    for url in ("/api/runs/zzz", "/api/runs/zzz/events"):
        assert c.get(url).status_code == 404
    assert c.post("/api/runs/zzz/signoff", json={"choice": "x"}).status_code == 404
    assert c.post("/api/runs/zzz/chat", json={"text": "x"}).status_code == 404


def test_module_level_app_for_uvicorn(tmp_path, monkeypatch):
    import api.app as m
    monkeypatch.setenv("GROUNDWORK_DATA", str(tmp_path / "d"))
    monkeypatch.delitem(m.__dict__, "app", raising=False)
    assert TestClient(m.app).get("/api/health").json()["ok"] is True
    monkeypatch.delitem(m.__dict__, "app", raising=False)


def test_sse_generator_ends_on_client_disconnect(tmp_path):
    import asyncio
    c = mk(tmp_path)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    wait_status(c, rid, "waiting")  # a waiting run never reaches a terminal event
    route = next(r for r in c.app.routes if getattr(r, "path", "") == "/api/runs/{rid}/events")

    class Req:
        def __init__(self): self.n = 0
        async def is_disconnected(self):
            self.n += 1
            return self.n > 2  # connected for two passes, then gone

    async def go():
        resp = await route.endpoint(rid, Req(), after=0, poll=0.01, timeout=30, last_event_id=None)
        return [chunk async for chunk in resp.body_iterator]

    t0 = time.time()
    chunks = asyncio.run(asyncio.wait_for(go(), 5))
    assert time.time() - t0 < 5 and chunks  # replayed events, then stopped without waiting for the timeout
    assert "run.waiting" in "".join(chunks)


def test_served_app_default_step_delay_and_env(tmp_path, monkeypatch):
    monkeypatch.setenv("GROUNDWORK_DATA", str(tmp_path / "d1"))
    monkeypatch.delenv("GW_MOCK_STEP_MS", raising=False)
    assert create_app().state.engine.step_delay_ms == 1500
    monkeypatch.setenv("GW_MOCK_STEP_MS", "0")
    monkeypatch.setenv("GROUNDWORK_DATA", str(tmp_path / "d2"))
    assert create_app().state.engine.step_delay_ms == 0


def test_demo_step_title_matches_signoff_by(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_DEMO_TOOLS", "1")
    c = mk(tmp_path)
    t = next(t for t in c.get("/api/tools").json()["tools"] if t["id"] == "demo.totals")
    assert t["signoff_by"] == "Demo"
    assert next(s for s in t["steps"] if s["kind"] == "human")["title"] == "Demo signs off (human)"


def test_cors_origins_default_and_env(tmp_path, monkeypatch):
    def preflight(client, origin):
        return client.options("/api/tools", headers={"Origin": origin, "Access-Control-Request-Method": "GET"})
    monkeypatch.delenv("GW_CORS_ORIGINS", raising=False)
    c = mk(tmp_path)
    for o in ("http://localhost:5173", "http://localhost:4173", "http://127.0.0.1:5173", "http://127.0.0.1:4173"):
        assert preflight(c, o).headers.get("access-control-allow-origin") == o
    assert "access-control-allow-origin" not in preflight(c, "http://evil.example").headers
    monkeypatch.setenv("GW_CORS_ORIGINS", "http://a.test, *")
    c = mk(tmp_path / "x") if (tmp_path / "x").mkdir() is None else None
    assert preflight(c, "http://a.test").headers.get("access-control-allow-origin") == "http://a.test"
    assert "access-control-allow-origin" not in preflight(c, "http://localhost:5173").headers
    assert preflight(c, "http://anything").headers.get("access-control-allow-origin") != "*"


def test_signoff_409_while_running_and_400_bad_choice(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "nope"}).status_code == 400
    c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"})
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"}).status_code == 409


def test_signoff_payload_over_http(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "Annotate", "note": "n", "payload": {"row": 3, "value": 9}}).status_code == 200
    ev = [e for e in c.app.state.engine.store.events(rid) if e["type"] == "signoff.resolved"][0]
    assert ev["payload"] == {"row": 3, "value": 9} and ev["choice"] == "Annotate"


# ---- risk paths (added without changing behaviour) -------------------------------------

def test_runs_listing_and_unknown_signoff_run(tmp_path):
    c = mk(tmp_path, sync=True)
    assert c.get("/api/runs").json() == []
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    assert [r["id"] for r in c.get("/api/runs").json()] == [rid]
    assert c.post("/api/runs/none/signoff", json={"choice": "Sign off"}).status_code == 404
    assert c.post("/api/runs", json={"tool_id": "no.such"}).status_code == 404


def test_signoff_runerror_from_engine_becomes_409(tmp_path, monkeypatch):
    from engine.runner import RunError
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    c = TestClient(create_app(e, sync=True))
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    def refuse(*a, **k):
        raise RunError("someone else signed first")
    monkeypatch.setattr(e, "resume", refuse)
    r = c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"})
    assert r.status_code == 409 and "someone else" in r.json()["detail"]
    assert c.get(f"/api/runs/{rid}").json()["status"] == "waiting"


def test_second_signoff_over_http_is_409_and_event_log_has_one_resolution(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"}).status_code == 200
    assert c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"}).status_code == 409
    evs = parse_sse(c.get(f"/api/runs/{rid}/events").text)
    assert [e["type"] for e in evs].count("signoff.resolved") == 1
    assert [e["seq"] for e in evs] == list(range(1, len(evs) + 1))


def test_sse_replays_only_events_after_last_event_id(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals"}).json()["run_id"]
    c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"})
    full = parse_sse(c.get(f"/api/runs/{rid}/events").text)
    cut = full[3]["seq"]
    rest = parse_sse(c.get(f"/api/runs/{rid}/events", headers={"Last-Event-ID": str(cut)}).text)
    assert [e["seq"] for e in rest] == [e["seq"] for e in full if e["seq"] > cut]


# ---- A2 chat over HTTP ---------------------------------------------------------------------

def test_chat_detail_reply_and_errors_over_http(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [500]}}).json()["run_id"]
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "status"}).json() == {"ok": True}      # default shape kept
    r = c.post(f"/api/runs/{rid}/chat", json={"text": "explain finding f1", "detail": True}).json()
    assert r["ok"] is True and r["intent"] == "explain_finding" and r["verified"] is True and "Sum is 500" in r["reply"]
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "explain finding f9"}).status_code == 404
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "re-run from step nope"}).status_code == 404
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "re-run from step publish"}).status_code == 409   # not run yet


def test_chat_rerun_over_http_and_sse_order(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [500]}}).json()["run_id"]
    c.post(f"/api/runs/{rid}/signoff", json={"choice": "Sign off"})
    mark = parse_sse(c.get(f"/api/runs/{rid}/events").text)[-1]["seq"]
    r = c.post(f"/api/runs/{rid}/chat", json={"text": "re-run from step draft", "detail": True}).json()
    assert r["intent"] == "rerun_from" and r["run"]["status"] == "waiting" and r["rerun"]["kept"] == ["calc"]
    evs = parse_sse(c.get(f"/api/runs/{rid}/events", headers={"Last-Event-ID": str(mark)}, params={"timeout": 0.3}).text)
    t = [e["type"] for e in evs]
    assert t[0] == "chat.message" and evs[0]["actor"] == "You"
    assert t.index("run.rerun") < t.index("signoff.requested") < len(t) - 1
    assert evs[-1]["type"] == "chat.message" and evs[-1]["actor"] == "Coordinator" and evs[-1]["intent"] == "rerun_from"
    assert [e["seq"] for e in evs] == list(range(mark + 1, mark + 1 + len(evs)))


def test_chat_structured_action_and_refs_over_http(tmp_path):
    c = mk(tmp_path, sync=True)
    rid = c.post("/api/runs", json={"tool_id": "demo.totals", "input": {"numbers": [500]}}).json()["run_id"]
    r = c.post(f"/api/runs/{rid}/chat", json={"text": "", "action": "explain", "finding_id": "f1", "detail": True}).json()
    assert r["intent"] == "explain_finding" and {"type": "finding", "id": "f1", "label": "Large total"} in r["refs"]
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "", "action": "rerun"}).status_code == 400
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "", "action": "nuke"}).status_code == 400
    assert c.post(f"/api/runs/{rid}/chat", json={"text": "", "action": "rerun", "step_id": "zzz"}).status_code == 404
    r = c.post(f"/api/runs/{rid}/chat", json={"text": "go", "action": "rerun", "step_id": "calc", "detail": True}).json()
    assert r["intent"] == "rerun_from" and r["run"]["status"] == "waiting"
    ev = [e for e in parse_sse(c.get(f"/api/runs/{rid}/events", params={"timeout": 0.3}).text) if e["type"] == "chat.message"][-1]
    assert ev["actor"] == "Coordinator" and isinstance(ev["refs"], list) and ev["refs"][0]["type"] == "step"


def test_cost_reports_total_cap_and_phase(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_PHASE", raising=False)
    monkeypatch.delenv("GW_PHASE_CAP_USD", raising=False)
    d = mk(tmp_path).get("/api/cost").json()
    assert d["cap_usd"] == 10.0 and d["cap_scope"] == "total"
    assert d["spent_total_usd"] >= 0.0 and d["phase"] is None and d["phase_cap_usd"] is None
    monkeypatch.setenv("GW_PHASE", "B1")
    monkeypatch.setenv("GW_PHASE_CAP_USD", "2")
    d = mk(tmp_path).get("/api/cost").json()
    assert d["phase"] == "B1" and d["phase_cap_usd"] == 2.0 and d["phase_usd"] == 0.0
