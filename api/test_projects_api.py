"""R3: the project layer over HTTP. Project list and hover card, project detail, runs on a project's own data."""
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from engine import projects
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "projects" / "_build"))
import inputs as build_inputs  # noqa: E402  (the plants, to prove they are not served)


@pytest.fixture
def c(tmp_path):
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    return TestClient(create_app(e, sync=True))


def test_project_list_cards(c):
    ps = c.get("/api/projects").json()["projects"]
    assert [p["id"] for p in ps] == ["nordtor-stormwater", "lindenhof-office", "mainfeld-datacentre"]
    assert [p["sector"] for p in ps] == ["infrastructure", "superstructure", "high-tech"]
    tools = {t["id"] for t in c.get("/api/tools").json()["tools"]}
    for p in ps:
        m = p["maturity"]
        assert set(m) == {"word", "percent"} and m["word"] and 0 <= m["percent"] <= 100
        assert p["fictional"] is True
        assert set(p["data"]["tools_ready"]) == tools  # every one of the 18 tools has this project's data
        assert len(p["data"]["sets"]) == 18 and all(s["label"] and s["detail"] for s in p["data"]["sets"])
        assert len(p["objectives"]) == 4
        assert p["status"]["data_date"] == "2026-11-30"
        assert sum(p["status"]["activities"].values()) == p["data"]["activities"]


def test_objective_status_comes_from_the_facts(c):
    f = projects._load(str(projects._root()), "nordtor-stormwater")["facts"]
    o1 = next(o for o in c.get("/api/projects/nordtor-stormwater").json()["objectives"] if o["id"] == "O1")
    late = (projects._d(f["status_at_data_date"]["forecast_completion_date"])
            - projects._d(f["contract"]["baseline_completion_date"])).days
    assert late > 0 and o1["on_track"] is False and f"{late} calendar days after" in o1["status"]
    lf = next(o for o in c.get("/api/projects/lindenhof-office").json()["objectives"] if o["id"] == "O4")
    assert lf["on_track"] is True  # facade finished before winter


def test_planted_problems_are_never_served(c):
    served = json.dumps(c.get("/api/projects").json()) + "".join(
        json.dumps(c.get(f"/api/projects/{p}").json()) for p in build_inputs.PROJECTS)
    assert "PLANTED" not in served
    for pid in build_inputs.PROJECTS:
        for p in build_inputs.PLANTS[pid]:
            assert p["what"] not in served, p["what"]


def test_project_detail_and_404(c):
    d = c.get("/api/projects/mainfeld-datacentre").json()
    assert d["parties"]["client"] and len(d["people"]) == 6 and len(d["changes"]) == 6
    assert c.get("/api/projects/nowhere").status_code == 404


def test_run_on_project_data(c):
    r = c.post("/api/runs", json={"project_id": "lindenhof-office", "tool_id": "qs-office.quantity-reconciliation"})
    assert r.status_code == 201
    rid = r.json()["run_id"]
    run = c.get(f"/api/runs/{rid}").json()
    assert run["status"] in ("done", "waiting")  # the tool stops at the surveyor's sign-off
    assert run["input"]["project_id"] == "lindenhof-office"
    assert "L0" in json.dumps(run["steps"])  # the project's own activity ids, not the demo's
    listed = [x["id"] for x in c.get("/api/runs", params={"project_id": "lindenhof-office"}).json()]
    assert listed == [rid]
    assert c.get("/api/runs", params={"project_id": "nordtor-stormwater"}).json() == []


def test_given_input_overrides_single_fields(c):
    rid = c.post("/api/runs", json={"project_id": "nordtor-stormwater", "tool_id": "buyer.procurement-schedule",
                                    "input": {"long_lead_days": 120}}).json()["run_id"]
    inp = c.get(f"/api/runs/{rid}").json()["input"]
    assert inp["long_lead_days"] == 120 and len(inp["packages"]) == 4


def test_unknown_project_or_tool_data_is_404(c):
    assert c.post("/api/runs", json={"project_id": "nowhere", "tool_id": "buyer.procurement-schedule"}).status_code == 404
    assert c.post("/api/runs", json={"project_id": "nordtor-stormwater", "tool_id": "demo.totals"}).status_code == 404


def test_tool_only_path_still_works(c):
    rid = c.post("/api/runs", json={"tool_id": "qs-office.quantity-reconciliation"}).json()["run_id"]
    run = c.get(f"/api/runs/{rid}").json()
    assert run["status"] in ("done", "waiting") and "project_id" not in run["input"]


def test_tool_input_is_a_copy():
    a = projects.tool_input("nordtor-stormwater", "buyer.procurement-schedule")
    a["packages"].clear()
    assert projects.tool_input("nordtor-stormwater", "buyer.procurement-schedule")["packages"]
