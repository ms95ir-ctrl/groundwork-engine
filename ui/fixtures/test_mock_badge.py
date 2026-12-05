"""UI badge for a draft that came from the mock during a model run (review item 2 on 7fcf11a).

The API contract (SSE `llm.mode` plus flat `llm_mode` / `llm_mode_reason` on agent.message,
step.finished and GET /api/runs/{id} steps) is Platform's to land on engine. Until that SHA
is in, the API assertions are skipped with reason 'waiting on Platform llm.mode' — not a
weakened assert. The bundle check always runs.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui"


def platform_emits_llm_mode() -> bool:
    """True only when Platform's engine/api code actually emits the confirmed contract."""
    needles = ("llm_mode_reason", "'llm.mode'", '"llm.mode"')
    for folder in ("engine", "api", "models", "lib"):
        d = ROOT / folder
        if not d.exists():
            continue
        for p in d.rglob("*.py"):
            text = p.read_text(errors="ignore")
            if any(n in text for n in needles):
                return True
    return False


def test_built_bundle_contains_mock_badge_renderer():
    dist_js = list((UI / "dist" / "assets").glob("index-*.js"))
    if not dist_js:
        subprocess.check_call(["npm", "run", "build"], cwd=UI)
        dist_js = list((UI / "dist" / "assets").glob("index-*.js"))
    assert dist_js, "ui/dist has no index-*.js after build"
    text = "\n".join(p.read_text(errors="ignore") for p in dist_js)
    assert "mock-badge" in text
    assert "Synthetic text, not a model" in text
    assert "no model key set" in text
    assert "model call cap reached" in text
    assert "phase call cap reached" in text
    # visitor copy must not use the banned word as a label (testid is fine; it is not rendered text)
    assert "demo text" not in text.lower()


@pytest.mark.skipif(not platform_emits_llm_mode(), reason="waiting on Platform llm.mode")
def test_api_fallback_events_and_step_fields_match_contract():
    """Drive a model-run fallback with no key; the wire shape must match Platform's contract.

    This test is skipped until Platform lands `llm.mode` / `llm_mode_reason` on engine.
    When that SHA arrives, this must pass as written — do not weaken the asserts.
    """
    import tempfile

    from fastapi.testclient import TestClient

    from api.app import create_app
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm

    data = Path(tempfile.mkdtemp(prefix="gw-llm-mode-"))
    # Live mode, no key: the engine's documented fallback reason is 'no key'.
    os.environ.pop("OPENROUTER_API_KEY", None)
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ.pop("ANTHROPIC_API_KEY", None)
    os.environ.pop("GW_MOCK", None)
    os.environ["GW_LIVE"] = "1"
    llm = Llm(mode="live", cost_log=data / "cost-log.jsonl")
    app = create_app(Engine(Store(str(data / "engine.db")), llm))
    c = TestClient(app)
    r = c.post("/api/runs", json={"tool_id": "qs-office.monthly-valuation-check"})
    assert r.status_code in (200, 201), r.text
    run_id = r.json()["run_id"]

    events = []
    # Stream stays open until a terminal event or a wait; collect for a few seconds.
    with c.stream("GET", f"/api/runs/{run_id}/events") as stream:
        start = time.time()
        buf = ""
        for chunk in stream.iter_text():
            buf += chunk
            while "\n\n" in buf:
                frame, buf = buf.split("\n\n", 1)
                for line in frame.splitlines():
                    if line.startswith("data:"):
                        events.append(json.loads(line[5:].strip()))
            types = {e.get("type") for e in events}
            if "llm.mode" in types and any(e.get("type") == "agent.message" and e.get("llm_mode") == "mock" for e in events):
                break
            if "run.waiting" in types or "run.finished" in types or "run.failed" in types:
                break
            if time.time() - start > 30:
                break

    mode_events = [e for e in events if e.get("type") == "llm.mode"]
    assert mode_events, f"expected SSE event llm.mode, got {[e.get('type') for e in events]}"
    ev = mode_events[0]
    assert ev["mode"] == "mock"
    assert ev["reason"] in ("cap reached", "phase cap reached", "no key")
    assert "step_id" in ev  # may be null

    agent = [e for e in events if e.get("type") in ("agent.message", "step.finished") and e.get("llm_mode") == "mock"]
    assert agent, "agent.message / step.finished must carry llm_mode='mock' after the fallback"
    for e in agent:
        assert e["llm_mode"] == "mock"
        assert e["llm_mode_reason"] == ev["reason"]

    body = c.get(f"/api/runs/{run_id}").json()
    steps = body.get("steps") or []
    stamped = [st for st in steps if st.get("llm_mode") == "mock"]
    assert stamped, "GET /api/runs/{id} steps must carry flat llm_mode / llm_mode_reason"
    for st in stamped:
        assert st["llm_mode"] == "mock"
        assert st["llm_mode_reason"] == ev["reason"]
