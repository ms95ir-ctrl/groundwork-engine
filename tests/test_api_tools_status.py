"""/api/tools returns each tool's `status` from the catalog YAML (which test_derived_status ties to the evidence)."""
import yaml
from fastapi.testclient import TestClient

from api.app import create_app
from engine.catalog_status import VOCABULARY, catalog_status
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm
from scripts.derive_status import ROOT


def _client(tmp_path):
    return TestClient(create_app(Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl")), sync=True))


def test_api_tools_status_equals_catalog_for_all_18(tmp_path, monkeypatch):
    monkeypatch.delenv("GW_DEMO_TOOLS", raising=False)
    want = {}
    for f in (ROOT / "catalog").glob("*/*.yaml"):
        d = yaml.safe_load(f.read_text())
        want[d["id"]] = d["status"]
    assert len(want) == 18
    tools = _client(tmp_path).get("/api/tools").json()["tools"]
    got = {t["id"]: t["status"] for t in tools}
    assert len(got) == 18 and "demo.totals" not in got
    for tid, st in want.items():
        assert got[tid] == st and st in VOCABULARY, tid


def test_catalog_lookup_is_the_same_source():
    assert len(catalog_status()) == 18


def test_tool_without_catalog_entry_keeps_its_own_status(tmp_path, monkeypatch):
    # default API list hides it; Engine.list_tools (and GW_DEMO_TOOLS=1) still expose it
    monkeypatch.delenv("GW_DEMO_TOOLS", raising=False)
    assert "demo.totals" not in {t["id"] for t in _client(tmp_path).get("/api/tools").json()["tools"]}
    t = next(t for t in Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl")).list_tools()
             if t["id"] == "demo.totals")
    assert t["status"] == "ready"
    monkeypatch.setenv("GW_DEMO_TOOLS", "1")
    assert {t["id"]: t for t in _client(tmp_path).get("/api/tools").json()["tools"]}["demo.totals"]["status"] == "ready"
