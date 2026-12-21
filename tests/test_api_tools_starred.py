"""/api/tools and Engine.list_tools report `starred` from the catalog YAML (canonical key `starred`, synonym `star`)."""
from fastapi.testclient import TestClient

from api.app import create_app
from engine.catalog_status import catalog_starred
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm


STARRED = {
    "planner.programme-quality-check",
    "meeting-room.minutes-action-tracker",
    "qs-office.monthly-valuation-check",
    "buyer.quote-levelling",
    "contracts.notice-deadline-tracking",
    "site-gate.daily-site-report",
}


def _client(tmp_path):
    return TestClient(create_app(Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl")), sync=True))


def _starred_ids(tools):
    return {t["id"] for t in tools if t["starred"] is True}


def test_list_tools_reports_exactly_the_six_catalog_stars():
    eng = Engine()
    tools = eng.list_tools()
    assert _starred_ids(tools) == STARRED
    # every tool has a boolean starred field
    assert all(isinstance(t["starred"], bool) for t in tools)
    # catalog is the source; lookup covers both YAML keys
    assert {tid for tid, v in catalog_starred().items() if v} == STARRED


def test_api_tools_reports_exactly_the_six_catalog_stars(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_DEMO_TOOLS", raising=False)
    tools = _client(tmp_path).get("/api/tools").json()["tools"]
    assert len(tools) == 18 and "demo.totals" not in {t["id"] for t in tools}
    assert _starred_ids(tools) == STARRED
    assert all(isinstance(t["starred"], bool) for t in tools)


def test_tool_without_catalog_entry_keeps_its_own_starred(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_DEMO_TOOLS", "1")
    t = {t["id"]: t for t in _client(tmp_path).get("/api/tools").json()["tools"]}["demo.totals"]
    assert t["starred"] is False
    assert "demo.totals" not in catalog_starred()
