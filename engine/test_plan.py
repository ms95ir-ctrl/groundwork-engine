"""R4: the project manager turns a prompt into a plan (engine/plan.py), with profiles from config/team.yaml."""
import json

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from engine import plan, team
from engine.coordinator import catalog
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

P = "planner."; Q = "qs-office."; S = "site-gate."; B = "buyer."; C = "contracts."; M = "meeting-room."

# every example prompt, and the tools it must produce, in order (the same on every project unless noted)
EXPECT = {
    "schedule-delay": [P + "programme-quality-check", P + "monthly-update-review"],
    "delay-claim": [P + "monthly-update-review", C + "notice-deadline-tracking", C + "delay-claim-build-up"],
    "payment-application": [C + "change-register", Q + "quantity-reconciliation", Q + "monthly-valuation-check"],
    "contracts-risk": [C + "change-register", C + "notice-deadline-tracking"],
    "client-meeting": [P + "monthly-update-review", Q + "budget-against-forecast", M + "minutes-action-tracker"],
    "site-week": [S + "labour-and-plant-records", S + "weekly-progress-report"],
    "disputed-change": [C + "change-register", M + "decision-trail"],
    "programme-check": [P + "programme-quality-check"],
    "look-ahead": [P + "three-week-look-ahead"],
    "long-leads": [B + "procurement-schedule"],
    "quotes": [B + "quote-levelling"],
    "invoices": [B + "po-invoice-matching"],
    "daily-report": [S + "daily-site-report"],
    "budget": [Q + "budget-against-forecast"],
    "open-actions": [M + "minutes-action-tracker"],
    "handover": [M + "handover-pack"],
}
# the dashboard: the tools that measure the project's objectives, plus the one its PM always looks at
DASHBOARD = {
    "nordtor-stormwater": [P + "monthly-update-review", C + "notice-deadline-tracking", Q + "quantity-reconciliation",
                           Q + "budget-against-forecast"],
    "lindenhof-office": [P + "monthly-update-review", C + "change-register", Q + "budget-against-forecast",
                         M + "minutes-action-tracker"],
    "mainfeld-datacentre": [P + "monthly-update-review", P + "three-week-look-ahead", B + "procurement-schedule",
                            Q + "budget-against-forecast"],
}
PROJECTS = list(DASHBOARD)


@pytest.fixture
def e(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


def _tools(p):
    return [s["tool_id"] for s in p["steps"]]


def test_profiles():
    pms = team.pms()
    assert [p["sector"] for p in pms] == ["infrastructure", "superstructure", "high-tech"]
    ids = {t["id"] for t in catalog()}
    for p in pms:
        assert p["name"] and p["title"] and p["background"] and p["stance"] and p["concern_tool"] in ids
    ag = team.agents()
    assert [a["id"] for a in ag] == ["planner", "qs-office", "site-gate", "buyer", "contracts", "meeting-room"]
    assert sorted(t["id"] for a in ag for t in a["tools"]) == sorted(ids)  # 6 x 3 = the 18 tools
    assert all(len(a["tools"]) == 3 and a["name"] and a["specialty"] for a in ag)
    names = [x["name"] for x in pms + ag]
    assert len(set(names)) == len(names)


def test_agent_names_are_not_project_people():
    from engine import projects
    people = {p["name"].split()[-2 if p["name"].startswith("Dr.") else 0] for pid in PROJECTS
              for p in projects.get_project(pid)["people"]}
    assert not people & {x["name"] for x in team.pms() + team.agents()}


def test_example_prompts_are_covered():
    ex = {p["id"]: p for p in team.example_prompts()}
    assert set(ex) == set(EXPECT) | {"objectives-dashboard"}
    assert {p["kind"] for p in ex.values()} == {"single", "team"}
    for pid, p in ex.items():
        n = len(EXPECT.get(pid, [1, 2]))
        assert (p["kind"] == "single") == (n == 1), pid


@pytest.mark.parametrize("pid", PROJECTS)
@pytest.mark.parametrize("ex", team.example_prompts(), ids=lambda p: p["id"])
def test_every_example_prompt_gives_a_sensible_plan(e, pid, ex):
    p = plan.make_plan(e, pid, ex["text"])
    want = DASHBOARD[pid] if ex["id"] == "objectives-dashboard" else EXPECT[ex["id"]]
    assert _tools(p) == want
    assert p["source"] == "code" and p["pm"]["sector"] == plan.projects.get_project(pid)["sector"] and p["pm_sector_fits"]
    for s in p["steps"]:
        assert s["why"] and s["agent"]["id"] == s["tool_id"].split(".")[0] and s["signoff"]["role"]
        assert all(a < s["n"] for a in s["after"])  # a tool runs after every tool that feeds it
    assert [x["id"] for x in p["organigram"]["agents"]] == list(dict.fromkeys(s["agent"]["id"] for s in p["steps"]))
    assert p["intro"].startswith(p["pm"]["name"] + ":") and p["project_name"] in p["intro"]
    assert not p["missing_agents"] and not p["left_out"]


def test_handoffs_say_what_passes(e):
    p = plan.make_plan(e, "nordtor-stormwater", "Build up our delay claim for the hindrance, and check the notices are on file.")
    claim = p["steps"][2]
    assert claim["after"] == [1, 2]
    assert {r["from"] for r in claim["receives"]} == {1, 2}
    assert any("notice on file" in r["what"] for r in claim["receives"])
    assert len(p["handoffs"]) == 2


def test_dashboard_steps_name_the_objective(e):
    p = plan.make_plan(e, "mainfeld-datacentre", "How is the project doing?")
    mu = p["steps"][0]
    assert {m["id"] for m in mu["measures"]} == {"O1", "O2"}  # completion and energisation, both read in the update
    assert "objective O1" in mu["why"]
    la = next(s for s in p["steps"] if s["tool_id"].endswith("look-ahead"))
    assert la["why"].startswith("Hana adds this")
    n = plan.make_plan(e, "nordtor-stormwater", "Give me an overview")
    assert all(m["id"] != "O4" for s in n["steps"] for m in s["measures"])  # the tank test result is in no tool


def test_signoff_names_the_project_person(e):
    p = plan.make_plan(e, "lindenhof-office", "Check whether the contractor's programme holds together.")
    assert p["steps"][0]["signoff"] == {"role": "Planner", "person": "Mira Okafor", "as_catalogued": "Planner"}


def test_department_words_and_no_match(e):
    assert _tools(plan.make_plan(e, "mainfeld-datacentre", "review the contracts")) == [
        C + "change-register", C + "notice-deadline-tracking"]
    assert _tools(plan.make_plan(e, "mainfeld-datacentre", "what is our procurement schedule")) == [B + "procurement-schedule"]
    p = plan.make_plan(e, "mainfeld-datacentre", "make me a coffee")
    assert p["steps"] == [] and "could not tie" in p["intro"]


def test_agents_not_in_the_box_are_named(e):
    p = plan.make_plan(e, "nordtor-stormwater", "Build up our delay claim for the hindrance.", agents=["contracts"])
    assert p["missing_agents"] == ["planner"]
    assert [s["agent_ready"] for s in p["steps"]] == [False, True, True]
    with pytest.raises(KeyError):
        plan.make_plan(e, "nordtor-stormwater", "x", agents=["nobody"])


def test_other_pm_on_a_project(e):
    p = plan.make_plan(e, "nordtor-stormwater", "Give me a dashboard", pm_id="pm-high-tech")
    assert p["pm"]["name"] == "Hana" and not p["pm_sector_fits"] and "usually run high-tech" in p["intro"]
    assert _tools(p)[-1] == Q + "budget-against-forecast" and P + "three-week-look-ahead" in _tools(p)


def test_at_most_six_tools(e):
    p = plan.make_plan(e, "lindenhof-office",
                       "Dashboard, delay claim, payment application, quotes, invoices and the handover pack please")
    assert len(p["steps"]) == plan.MAX_TOOLS and p["left_out"]
    assert all(x["tool_id"] not in _tools(p) for x in p["left_out"])


def test_order_follows_handoffs():
    every = list(plan.ORDER)
    o = plan.order(list(reversed(every)))
    for a, b, _ in plan.HANDOFFS:
        assert o.index(a) < o.index(b), (a, b)


def test_plan_is_stored(e):
    p = plan.make_plan(e, "lindenhof-office", "Are we within budget?")
    assert plan.get_plan(e, p["id"]) == json.loads(json.dumps(p))
    assert plan.get_plan(e, "pl-none") is None


class _FakeLive:
    mode = "live"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def complete(self, *a, **k):
        self.calls += 1
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_live_model_picks_tools_code_orders_them(e):
    e.llm = _FakeLive(json.dumps({"tools": [C + "delay-claim-build-up", P + "monthly-update-review"]}))
    p = plan.make_plan(e, "nordtor-stormwater", "Something only a model would understand")
    assert p["source"] == "model" and _tools(p) == [P + "monthly-update-review", C + "delay-claim-build-up"]
    assert p["handoffs"] == [{"from": 1, "to": 2, "what": plan.HANDOFFS[8][2]}]


@pytest.mark.parametrize("reply", ['{"tools": ["made.up-tool"]}', "not json", '{"tools": []}', RuntimeError("down")])
def test_live_failure_falls_back_to_code(e, reply):
    e.llm = _FakeLive(reply)
    p = plan.make_plan(e, "nordtor-stormwater", "Which long-lead items must we order now?")
    assert e.llm.calls == 1 and p["source"] == "code" and _tools(p) == [B + "procurement-schedule"]


def test_api(tmp_path):
    eng = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    c = TestClient(create_app(eng, sync=True))
    t = c.get("/api/team").json()
    assert len(t["project_managers"]) == 3 and len(t["agents"]) == 6
    assert len(c.get("/api/prompts").json()["prompts"]) == len(EXPECT) + 1
    r = c.post("/api/plans", json={"project_id": "lindenhof-office", "prompt": "Check this month's payment application"})
    assert r.status_code == 201 and r.json()["pm"]["name"] == "Sven"
    assert c.get(f"/api/plans/{r.json()['id']}").json() == r.json()
    assert c.get("/api/plans/pl-none").status_code == 404
    assert c.post("/api/plans", json={"project_id": "nowhere", "prompt": "x"}).status_code == 404
    assert c.post("/api/plans", json={"project_id": "lindenhof-office", "prompt": "x", "pm_id": "pm-x"}).status_code == 404
    assert c.post("/api/plans", json={"project_id": "lindenhof-office", "prompt": "  "}).status_code == 400
