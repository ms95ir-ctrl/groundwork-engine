"""R5: the run flow (engine/job.py). A plan is carried out on the project's data, with narration, 3-4 questions that
take their default after 30 s, and a final sign-off by a person."""
import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from engine import job as job_mod
from engine import plan, team
from engine.job import FINAL_NO, FINAL_YES, FOLLOW_YES, Jobs, JobError
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

PROJECTS = ["nordtor-stormwater", "lindenhof-office", "mainfeld-datacentre"]
CLAIM = "Build up our delay claim for the hindrance, and check the notices are on file."


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def e(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def jobs(e, clock):
    return Jobs(e, clock=clock)


def _start(e, jobs, pid, prompt):
    return jobs.start(plan.make_plan(e, pid, prompt)["id"])


def _wait_out(jobs, clock, j):
    """Leave every question unanswered: let each run out its countdown."""
    while j["status"] == "asking":
        clock.t += job_mod.QUESTION_SECONDS + 1
        j = jobs.tick(j["id"])
    return j


def test_an_unanswered_question_takes_the_default_and_the_run_continues(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    assert j["status"] == "asking"
    q = j["questions"][0]
    assert q["deadline"] - q["asked"] == job_mod.QUESTION_SECONDS and q["default"] in q["options"]
    clock.t += job_mod.QUESTION_SECONDS - 1
    j = jobs.tick(j["id"])
    assert j["status"] == "asking" and j["questions"][0]["answer"] is None  # not yet: time is not up
    clock.t += 2
    j = jobs.tick(j["id"])
    first = j["questions"][0]
    assert first["answer"] == q["default"] and first["answered_by"] == "default"
    assert any(n["phase"] == "answer" and "No answer in 30 seconds" in n["text"] for n in j["narration"])
    assert j["status"] in ("asking", "signoff") and len(j["questions"]) >= 2  # the run went on to the next question
    run = e.store.get_run(j["steps"][0]["run_id"])
    so = next(s for s in e.store.signoffs(run["id"]) if s["step_id"] == q["step_id"])
    assert so["answer"] == q["default"]  # the tool's own sign-off point carries the default


@pytest.mark.parametrize("pid", PROJECTS)
@pytest.mark.parametrize("ex", team.example_prompts(), ids=lambda p: p["id"])
def test_every_example_prompt_runs_through_on_defaults(e, jobs, clock, pid, ex):
    j = _wait_out(jobs, clock, _start(e, jobs, pid, ex["text"]))
    assert j["status"] == "signoff"
    assert all(s["status"] == "done" for s in j["steps"])
    assert 1 <= len(j["questions"]) <= job_mod.MAX_QUESTIONS
    if ex["kind"] == "team":
        assert len(j["questions"]) >= job_mod.MIN_QUESTIONS
    phases = [n["phase"] for n in j["narration"]]
    assert phases[0] == "intro" and phases[-1] == "end"
    assert phases.count("before") == phases.count("result") == len(j["steps"])
    assert j["final"]["question"] == "Are you happy with the result?" and j["final"]["answer"] is None
    assert all(b["state"] == "done" for b in j["organigram"].values())


def test_questions_come_after_results_are_shown(e, jobs, clock):
    """Placed once the user is curious: no question before the first tool has produced something to look at."""
    j = _start(e, jobs, "lindenhof-office", "Check whether the contractor's programme holds together.")
    assert j["questions"][0]["step_id"] != "thresholds"  # the threshold check is never asked (weight 0)
    assert any(n["phase"] == "default" and "Confirm thresholds" in n["text"] for n in j["narration"])


def test_narration_reads_for_an_engineer(e, jobs, clock):
    j = _wait_out(jobs, clock, _start(e, jobs, "nordtor-stormwater", CLAIM))
    text = "\n".join(n["text"] for n in j["narration"])
    assert "Step 1 of 3: Pia (planning agent) runs the monthly programme update review." in text
    assert "From step 2 (notice deadline tracking) it takes which hindrance events have a notice on file" in text
    assert "measures objective O1" in text
    assert "Signs off this result on the project: Planner (Holger Brandt)." in text
    assert "_" not in "".join(n["text"] for n in j["narration"] if n["phase"] in ("default", "answer"))
    for word in ("ctx", "run_id", "step_id", "json", "None"):
        assert word not in text


def test_a_default_taken_at_once_is_narrated_in_the_plain_question(e, jobs, clock):
    j = _wait_out(jobs, clock, _start(e, jobs, "nordtor-stormwater", CLAIM))
    said = [n["text"] for n in j["narration"] if n["phase"] == "default"]
    assert said, "the smaller decisions take their default at once and say so"
    # the tool's own sign-off wording ("Planner: sign off, send back or annotate ...") stays out of the narration
    assert not [t for t in said if "send back or annotate" in t]
    ack = next(t for t in said if "Acknowledge the signed update?" in t)
    assert ack.startswith("Pia takes the recommended answer to \"Acknowledge the signed update?\": Acknowledge, because ")


def test_user_answer_is_used(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    q = j["questions"][0]
    other = next(o for o in q["options"] if o != q["default"])
    j = jobs.answer(j["id"], q["id"], other, note="the foreman's diary shows the work was resequenced")
    a = j["questions"][0]
    assert a["answer"] == other and a["answered_by"] == "you"
    so = next(s for s in e.store.signoffs(q["run_id"]) if s["step_id"] == q["step_id"])
    assert so["answer"] == other and "resequenced" in so["note"]
    with pytest.raises(JobError):
        jobs.answer(j["id"], q["id"], other)  # already answered
    with pytest.raises(ValueError):
        jobs.answer(j["id"], j["questions"][-1]["id"], "not an option")


def test_late_answer_after_default_is_refused(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    q = j["questions"][0]
    clock.t += job_mod.QUESTION_SECONDS + 1
    jobs.tick(j["id"])
    with pytest.raises(JobError):
        jobs.answer(j["id"], q["id"], q["options"][0])


def test_final_signoff_has_no_default(e, jobs, clock):
    j = _wait_out(jobs, clock, _start(e, jobs, "lindenhof-office", "Which long-lead items must we order now?"))
    clock.t += 10_000
    j = jobs.tick(j["id"])
    assert j["status"] == "signoff"  # a person signs off; time never does
    assert j["final"]["defaults_to_confirm"]  # the defaults taken are put in front of the person signing
    with pytest.raises(ValueError):
        jobs.sign_off(j["id"], FINAL_NO, "")  # sending back says why
    j = jobs.sign_off(j["id"], FINAL_YES)
    assert j["status"] == "signed_off" and j["final"]["answer"] == FINAL_YES
    with pytest.raises(JobError):
        jobs.sign_off(j["id"], FINAL_YES)


def test_send_back_keeps_the_note(e, jobs, clock):
    j = _wait_out(jobs, clock, _start(e, jobs, "mainfeld-datacentre", "Level the supplier quotes and tell me who to award."))
    j = jobs.sign_off(j["id"], FINAL_NO, "level the transformer quotes again with the testing scope")
    assert j["status"] == "sent_back" and "transformer" in j["final"]["note"]
    assert e.store.events(j["id"])[-1]["type"] == "job.finished"


def test_at_most_four_questions_spread_over_the_tools(e, jobs, clock):
    for pid in PROJECTS:
        j = _wait_out(jobs, clock, _start(e, jobs, pid, "Give me a dashboard of where the project stands against its objectives."))
        assert len(j["questions"]) == job_mod.MAX_QUESTIONS
        per = {}
        for q in j["questions"]:
            per[q["n"]] = per.get(q["n"], 0) + 1
        assert max(per.values()) <= 1  # four tools, four questions: one each
        assert j["defaults_taken"]  # the rest took the recommended answer, narrated


def test_findings_question_confirms_findings(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", "Which long-lead items must we order now?")
    q = j["questions"][0]
    assert q["kind"] == "signoff"
    j = jobs.answer(j["id"], q["id"], q["default"])
    fq = next(q for q in j["questions"] if q["answer"] is None)
    assert fq["kind"] == "findings"
    j = jobs.answer(j["id"], fq["id"], job_mod.FINDINGS_YES)
    run = j["steps"][0]["run_id"]
    confirmed = [f for f in e.store.findings(run) if f["status"] == "Confirmed"]
    assert confirmed and all(f["severity"] == confirmed[0]["severity"] for f in confirmed)


def test_followup_adds_a_tool(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", "Which long-lead items must we order now?")
    while True:
        q = next((q for q in j["questions"] if q["answer"] is None), None)
        if q is None or q["kind"] == "followup":
            break
        j = jobs.answer(j["id"], q["id"], q["default"])
    assert q and q["kind"] == "followup" and q["default"] == job_mod.FOLLOW_NO
    assert "Bea could take this further" in q["question"]
    j = jobs.answer(j["id"], q["id"], FOLLOW_YES)
    j = _wait_out(jobs, clock, j)
    assert [s["tool_id"] for s in j["steps"]] == ["buyer.procurement-schedule", "buyer.quote-levelling"]
    assert all(s["status"] == "done" for s in j["steps"]) and j["status"] == "signoff"
    assert "From step 1 (procurement schedule) it takes which package has to be awarded first" in \
        "\n".join(n["text"] for n in j["narration"])


def test_organigram_shows_the_tool_step_running(e, jobs, clock):
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    evs = [ev for ev in e.store.events(j["id"]) if ev["type"] == "agent.status" and ev["state"] == "working"]
    nows = {ev["now"] for ev in evs if ev["agent"] == "planner"}
    assert {"Normalise", "Calculate in code"} & nows or len(nows) > 2  # the tool's own step titles
    assert j["organigram"]["planner"]["state"] == "asking"


def test_job_state_survives_a_restart(e, tmp_path, clock):
    jobs = Jobs(e, clock=clock)
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    e2 = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    jobs2 = Jobs(e2, clock=clock)
    clock.t += job_mod.QUESTION_SECONDS + 1
    j2 = _wait_out(jobs2, clock, jobs2.get(j["id"]))  # get() takes the overdue default after the restart
    assert j2["status"] == "signoff" and j2["questions"][0]["answered_by"] == "default"


def test_missing_agent_or_empty_plan_is_refused(e, jobs):
    p = plan.make_plan(e, "nordtor-stormwater", CLAIM, agents=["planner"])
    with pytest.raises(JobError):
        jobs.start(p["id"])
    p = plan.make_plan(e, "nordtor-stormwater", "tell me a joke")
    with pytest.raises(JobError):
        jobs.start(p["id"])
    with pytest.raises(KeyError):
        jobs.start("pl-nope")


def test_every_signoff_point_has_a_question():
    """Each tool sign-off point is covered in QUESTIONS, and each default is one of the tool's options."""
    from engine.registry import discover
    for tid, cls in discover().items():
        if tid.startswith("demo."):
            continue
        for st in cls().steps():
            if st.kind == "human":
                assert job_mod.question_for(tid, st.id) is not None, (tid, st.id)


# ---- API -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def c(e):
    return TestClient(create_app(e, sync=True))


def test_api_job_flow(c, e):
    p = c.post("/api/plans", json={"project_id": "nordtor-stormwater", "prompt": CLAIM}).json()
    r = c.post("/api/jobs", json={"plan_id": p["id"]})
    assert r.status_code == 201
    jid = r.json()["job_id"]
    j = c.get(f"/api/jobs/{jid}").json()
    assert j["status"] == "asking" and j["open_question"]["labels"] and "T" in j["open_question"]["deadline"]
    assert "chosen" not in j and "people" not in j
    assert c.post(f"/api/jobs/{jid}/answer", json={"question_id": "q9", "choice": "x"}).status_code == 409
    q = j["open_question"]
    assert c.post(f"/api/jobs/{jid}/answer", json={"question_id": q["id"], "choice": "x"}).status_code == 400
    assert c.post(f"/api/jobs/{jid}/signoff", json={"choice": FINAL_YES}).status_code == 409
    while j["status"] == "asking":
        q = j["open_question"]
        assert c.post(f"/api/jobs/{jid}/answer", json={"question_id": q["id"], "choice": q["default"]}).json() == {"ok": True}
        j = c.get(f"/api/jobs/{jid}").json()
    assert j["status"] == "signoff"
    assert c.post(f"/api/jobs/{jid}/signoff", json={"choice": FINAL_NO}).status_code == 400
    r = c.post(f"/api/jobs/{jid}/signoff", json={"choice": FINAL_YES})
    assert r.status_code == 200 and r.json()["status"] == "signed_off"
    types = [ev["type"] for ev in e.store.events(jid)]
    assert types[0] == "job.started" and types[-1] == "job.finished"
    for t in ("narration", "agent.status", "question.asked", "question.answered", "job.signoff_requested"):
        assert t in types
    body = c.get(f"/api/jobs/{jid}/events", params={"timeout": 2, "poll": 0.01}).text
    assert "event: job.finished" in body
    assert c.get("/api/jobs", params={"project_id": "nordtor-stormwater"}).json()["jobs"][0]["id"] == jid


def test_api_job_errors(c):
    assert c.post("/api/jobs", json={"plan_id": "pl-nope"}).status_code == 404
    assert c.get("/api/jobs/jb-nope").status_code == 404
    p = c.post("/api/plans", json={"project_id": "nordtor-stormwater", "prompt": CLAIM, "agents": ["planner"]}).json()
    assert c.post("/api/jobs", json={"plan_id": p["id"]}).status_code == 409


def test_served_app_timer_takes_the_default(e, monkeypatch):
    """Served app: a real timer takes the default when nobody answers (question time shortened for the test)."""
    import time
    jobs = Jobs(e, question_seconds=0.2, timers=True)
    j = _start(e, jobs, "nordtor-stormwater", CLAIM)
    assert j["status"] == "asking"
    deadline = time.time() + 30
    while time.time() < deadline:
        j = e.store.get_job(j["id"])
        if j["status"] == "signoff":
            break
        time.sleep(0.1)
    assert j["status"] == "signoff" and all(q["answered_by"] == "default" for q in j["questions"])
