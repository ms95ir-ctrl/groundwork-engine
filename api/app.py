"""FastAPI routes in Studio's v0 wire format (ui/README.md). Run: uvicorn api.app:app

  GET   /api/tools                          -> {tools:[...]}  (18 catalogued tools;
                                            demo.totals is omitted unless GW_DEMO_TOOLS=1)
  POST  /api/route {text}                  -> {route_id, tool_id, department, reason}  (A1 Coordinator pick;
                                            tool_id null when nothing fits; canned pick in mock)
  POST  /api/runs {tool_id?, input|inputs?, route_id?} -> {run_id}  (route_id confirms a route: 404 unknown,
                                            409 no match / tool_id differs / already used; tool_id alone = pick by hand)
  GET   /api/runs/:id/events                SSE: event:=type, id:=seq, data=JSON(type,run_id,seq,ts,...)
                                            replays from Last-Event-ID (or ?after=)
  POST  /api/runs/:id/signoff {signoff_id, choice, note, payload?}
                                            409 if the run is not waiting for a sign-off (e.g. still
                                            running its agent steps: wait for run.waiting, then post);
                                            400 if choice is not one of the offered options
  POST  /api/runs/:id/chat {text, action?, step_id?, finding_id?, detail?}  reply on SSE chat.message; detail=true also returns it (docs/api/chat.md)
  PATCH /api/runs/:id/findings/:fid {status}
  GET   /api/projects                       -> {projects:[card]}  the demo projects (box + hover: key facts, objectives,
                                            data sets, maturity); planted problems are never served
  GET   /api/projects/:id                   -> card + parties, people, changes (404 unknown)
  POST  /api/runs {project_id, tool_id|route_id, input?} runs the tool on the project's own data; a given input
                                            overrides single fields; 404 unknown project or no data for that tool
  GET   /api/team                           -> {project_managers:[...], agents:[... with their tools]}  (config/team.yaml)
  GET   /api/prompts                        -> {prompts:[{id, text, kind}]}  example prompts (config/prompts.yaml)
  POST  /api/plans {project_id, prompt, pm_id?, agents?} -> plan: the PM's steps (agent, tool, why, hand-offs,
                                            sign-off person), organigram, missing agents (engine/plan.py); 404 unknown
                                            project, PM or agent; 400 empty prompt
  GET   /api/plans/:id                      -> the stored plan (404 unknown)
  POST  /api/jobs {plan_id}                 -> {job_id}  carry out a plan (engine/job.py): tools run on the project's
                                            data, narration, 3-4 questions with a 30 s countdown, final sign-off;
                                            404 unknown plan, 409 plan without steps or with agents missing
  GET   /api/jobs/:id                       -> the job: status (starting|running|asking|signoff|signed_off|sent_back),
                                            steps, organigram, narration, questions, open_question, final
  POST  /api/jobs/:id/answer {question_id, choice, note?}   409 no open question / another is open, 400 bad choice
  POST  /api/jobs/:id/signoff {choice, note?}  the final "Are you happy with the result?"; sending back needs a note
  GET   /api/jobs/:id/events                SSE: job.started, narration, agent.status, question.asked,
                                            question.answered, job.step_added, job.signoff_requested, job.finished
Extras: GET /api/health, /api/cost, /api/runs[?project_id=], /api/runs/:id
"""
from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from engine import plan as pm_plan
from engine import projects, team
from engine.job import JobError, Jobs, public as public_job
from engine.runner import Engine, RunError
from engine.store import Store
from models.llm import Llm

DEFAULT_ORIGINS = ["http://localhost:5173", "http://localhost:4173",
                   "http://127.0.0.1:5173", "http://127.0.0.1:4173"]
TERMINAL = {"run.finished", "run.failed"}
UI_DIST = Path(__file__).resolve().parent.parent / "ui" / "dist"  # Studio's built UI; served at / when present


class StartBody(BaseModel):
    tool_id: str | None = None
    input: dict = {}
    inputs: dict | None = None  # Studio's name; same as input (inputs wins when both are sent)
    route_id: str | None = None
    project_id: str | None = None  # run on this project's data (projects/<id>/inputs/<tool_id>.json)


class PlanBody(BaseModel):
    project_id: str
    prompt: str = ""
    pm_id: str | None = None
    agents: list[str] | None = None  # the agents dragged into the run box; None = the whole team


class JobBody(BaseModel):
    plan_id: str


class AnswerBody(BaseModel):
    question_id: str
    choice: str
    note: str = ""


class FinalBody(BaseModel):
    choice: str
    note: str = ""


class RouteBody(BaseModel):
    text: str = ""


class SignoffBody(BaseModel):
    signoff_id: str | None = None
    choice: str
    note: str = ""
    payload: dict | None = None  # optional, e.g. a corrected value; stored in ctx.answers[step_id].payload


class ChatBody(BaseModel):
    text: str
    detail: bool = False  # additive: true returns the reply and its check in the response (it is always on SSE)
    action: str | None = None  # additive: 'rerun' (with step_id) or 'explain' (with finding_id); wins over the text
    step_id: str | None = None
    finding_id: str | None = None


class FindingBody(BaseModel):
    status: str


def sse(ev: dict) -> str:
    return f"id: {ev['seq']}\nevent: {ev['type']}\ndata: {json.dumps(ev)}\n\n"


def include_demo_tools() -> bool:
    """demo.totals is a skeleton/test tool: hidden from GET /api/tools unless GW_DEMO_TOOLS=1.

    Starting a run of demo.totals (POST /api/runs, or Engine.start) still works either way.
    """
    return os.environ.get("GW_DEMO_TOOLS") == "1"


def public_tools(engine: Engine) -> list[dict]:
    tools = engine.list_tools()
    if include_demo_tools():
        return tools
    return [t for t in tools if t["id"] != "demo.totals"]


def create_app(engine: Engine | None = None, sync: bool = False) -> FastAPI:
    """sync=True executes runs inline (tests); default runs in a background thread."""
    data = os.environ.get("GROUNDWORK_DATA", "data")
    if engine is None:
        engine = Engine(Store(f"{data}/engine.db"), Llm())  # cost log: <repo>/var/cost-log.jsonl (GW_COST_LOG overrides)
        # served app: watchable pace unless GW_MOCK_STEP_MS says otherwise (demo.sh sets 0)
        engine.step_delay_ms = float(os.environ.get("GW_MOCK_STEP_MS", 1500))
    app = FastAPI(title="Groundwork engine")
    origins = [o.strip() for o in os.environ.get("GW_CORS_ORIGINS", "").split(",") if o.strip()] or DEFAULT_ORIGINS
    app.add_middleware(CORSMiddleware, allow_origins=[o for o in origins if o != "*"],  # never a wildcard
                       allow_methods=["*"], allow_headers=["*"])
    app.state.engine = engine
    jobs = Jobs(engine, timers=not sync)  # served app: a timer takes a question's default when its time is up
    app.state.jobs = jobs

    def job_call(fn, *a):
        """Run a job call: inline in tests, in a background thread in the served app (tools take time)."""
        if sync:
            return fn(*a)
        engine.run_async("", lambda: fn(*a))
        return None

    def need_job(jid):
        j = jobs.get(jid)
        if j is None:
            raise HTTPException(404, "unknown job")
        return j

    def need_run(rid):
        if not engine.store.get_run(rid):
            raise HTTPException(404, "unknown run")

    @app.get("/api/health")
    def health():
        return {"ok": True, "llm_mode": engine.llm.mode, "tools": len(engine.tools)}

    @app.get("/api/tools")
    def tools():
        return {"tools": public_tools(engine)}

    @app.get("/api/cost")
    def cost():
        return {"mode": engine.llm.mode, "total_usd": engine.llm.total_cost(),
                "tonight_usd": engine.llm.spent_tonight(), "cap_usd": engine.llm.cap_usd,
                "spent_total_usd": engine.llm.spent_total(), "cap_scope": "total",
                "phase": engine.llm.phase() or None, "phase_cap_usd": engine.llm.phase_cap(),
                "phase_usd": engine.llm.spent_phase() if engine.llm.phase() else None}

    @app.post("/api/route")
    def route_request(body: RouteBody):
        from engine.coordinator import route
        try:
            return route(engine, body.text)
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/runs", status_code=201)
    def start(body: StartBody):
        tool_id, route_id = body.tool_id, body.route_id
        if route_id:
            r = engine.store.get_route(route_id)
            if not r:
                raise HTTPException(404, "unknown route")
            if not r["tool_id"]:
                raise HTTPException(409, "route has no matching tool; pick a tool by hand")
            if tool_id and tool_id != r["tool_id"]:
                raise HTTPException(409, f"route picked {r['tool_id']}, not {tool_id}")
            if r["run_id"]:
                raise HTTPException(409, "route already used for a run")
            tool_id = r["tool_id"]
        if not tool_id:
            raise HTTPException(400, "tool_id or route_id is required")
        given = body.inputs if body.inputs is not None else body.input
        if body.project_id:
            try:
                given = {**projects.tool_input(body.project_id, tool_id), **(given or {}), "project_id": body.project_id}
            except KeyError as e:
                raise HTTPException(404, str(e).strip("'"))
        try:
            rid = engine.start(tool_id, given, route_id=route_id)
        except RunError as e:
            raise HTTPException(404, str(e))
        engine.execute(rid) if sync else engine.run_async(rid)
        return {"run_id": rid}

    @app.get("/api/runs")
    def runs(project_id: str | None = None):
        rs = engine.store.list_runs()
        if project_id is None:
            return rs
        return [r for r in rs if (engine.store.get_run(r["id"])["input"] or {}).get("project_id") == project_id]

    @app.get("/api/projects")
    def project_list():
        return {"projects": projects.list_projects()}

    @app.get("/api/projects/{pid}")
    def project(pid: str):
        try:
            return projects.get_project(pid)
        except KeyError:
            raise HTTPException(404, "unknown project")

    @app.get("/api/team")
    def team_list():
        return {"project_managers": team.pms(), "agents": team.agents()}

    @app.get("/api/prompts")
    def prompts():
        return {"prompts": team.example_prompts()}

    @app.post("/api/plans", status_code=201)
    def make_plan(body: PlanBody):
        try:
            return pm_plan.make_plan(engine, body.project_id, body.prompt, body.pm_id, body.agents)
        except KeyError as e:
            raise HTTPException(404, str(e).strip("'\""))
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/plans/{plan_id}")
    def get_plan(plan_id: str):
        p = pm_plan.get_plan(engine, plan_id)
        if p is None:
            raise HTTPException(404, "unknown plan")
        return p

    # R5: a job carries out a plan; questions with a countdown; the final sign-off (engine/job.py)
    @app.post("/api/jobs", status_code=201)
    def start_job(body: JobBody):
        p = pm_plan.get_plan(engine, body.plan_id)
        if p is None:
            raise HTTPException(404, "unknown plan")
        if not p["steps"]:
            raise HTTPException(409, "the plan has no steps")
        if p.get("missing_agents"):
            raise HTTPException(409, "agents missing from the run box: " + ", ".join(p["missing_agents"]))
        job_id = jobs.new_id()
        job_call(jobs.start, body.plan_id, job_id)
        return {"job_id": job_id}

    @app.get("/api/jobs")
    def job_list(project_id: str | None = None):
        return {"jobs": engine.store.list_jobs(project_id)}

    @app.get("/api/jobs/{jid}")
    def job(jid: str):
        j = jobs.get(jid)
        if j is None:
            if jobs.starting(jid):
                return {"id": jid, "status": "starting"}
            raise HTTPException(404, "unknown job")
        return public_job(j)

    @app.post("/api/jobs/{jid}/answer")
    def answer(jid: str, body: AnswerBody):
        j = need_job(jid)
        q = next((q for q in j["questions"] if q["answer"] is None), None)
        if j["status"] != "asking" or q is None:
            raise HTTPException(409, f"job is {j['status']}, no question is open")
        if body.question_id != q["id"]:
            raise HTTPException(409, f"the open question is {q['id']}, not {body.question_id}")
        if body.choice not in q["options"]:
            raise HTTPException(400, f"choice must be one of {q['options']}")
        try:
            job_call(jobs.answer, jid, body.question_id, body.choice, body.note)
        except JobError as e:  # sync only: the answer raced a timeout
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/jobs/{jid}/signoff")
    def job_signoff(jid: str, body: FinalBody):
        need_job(jid)
        try:
            return public_job(jobs.sign_off(jid, body.choice, body.note))
        except JobError as e:
            raise HTTPException(409, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/jobs/{jid}/events")
    async def job_events(jid: str, request: Request, after: int = 0, poll: float = 0.1, timeout: float = 900,
                         last_event_id: str | None = Header(default=None)):
        """Like a run's stream; closes after job.finished. A job waiting on a question or the sign-off stays open."""
        if jobs.get(jid) is None and not jobs.starting(jid):
            raise HTTPException(404, "unknown job")
        start = int(last_event_id) if last_event_id and last_event_id.isdigit() else after

        async def gen():
            last, t0 = start, time.time()
            while time.time() - t0 < timeout:
                if await request.is_disconnected():
                    return
                for ev in engine.store.events(jid, last):
                    last = ev["seq"]
                    yield sse(ev)
                    if ev["type"] == "job.finished":
                        return
                await asyncio.sleep(poll)
        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/api/runs/{rid}")
    def run(rid: str):
        need_run(rid)
        return engine.detail(rid)

    @app.post("/api/runs/{rid}/signoff")
    def signoff(rid: str, body: SignoffBody):
        need_run(rid)
        r = engine.store.get_run(rid)
        if r["status"] != "waiting":
            raise HTTPException(409, f"run is {r['status']}, not waiting for sign-off")
        pending = [s for s in engine.store.signoffs(rid) if s["answer"] is None]
        if body.choice not in (pending[0]["options"] if pending else []):
            raise HTTPException(400, "invalid choice")
        try:
            if sync:
                engine.resume(rid, body.choice, body.signoff_id, body.note, body.payload)
            else:
                engine.run_async(rid, lambda: engine.resume(rid, body.choice, body.signoff_id, body.note, body.payload))
        except RunError as e:
            raise HTTPException(409, str(e))
        return {"ok": True}

    @app.post("/api/runs/{rid}/chat")
    def chat(rid: str, body: ChatBody):
        need_run(rid)
        try:
            out = engine.chat(rid, body.text, action=body.action, step_id=body.step_id, finding_id=body.finding_id)
        except RunError as e:
            msg = str(e)
            raise HTTPException(404 if "unknown" in msg else 400 if msg.startswith("bad ") else 409, msg)
        return out if body.detail else {"ok": True}

    @app.patch("/api/runs/{rid}/findings/{fid}")
    def finding(rid: str, fid: str, body: FindingBody):
        need_run(rid)
        try:
            engine.set_finding(rid, fid, body.status)
        except RunError as e:
            raise HTTPException(404 if "unknown" in str(e) else 400, str(e))
        return next(f for f in engine.store.findings(rid) if f["id"] == fid)

    @app.get("/api/runs/{rid}/events")
    async def events(rid: str, request: Request, after: int = 0, poll: float = 0.1, timeout: float = 600,
                     last_event_id: str | None = Header(default=None)):
        """Replays persisted events after Last-Event-ID, then follows. Closes after run.finished /
        run.failed, when the client disconnects, or at `timeout`; a run waiting for sign-off keeps
        the stream open."""
        need_run(rid)
        start = int(last_event_id) if last_event_id and last_event_id.isdigit() else after

        async def gen():
            last, t0 = start, time.time()
            while time.time() - t0 < timeout:
                if await request.is_disconnected():
                    return
                for ev in engine.store.events(rid, last):
                    last = ev["seq"]
                    yield sse(ev)
                    if ev["type"] in TERMINAL:
                        return
                await asyncio.sleep(poll)
        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    if UI_DIST.is_dir():  # mounted last so every /api/* route above wins
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=str(UI_DIST), html=True), name="ui")

    return app


def __getattr__(name):  # lazy: importing api.app never opens data/engine.db (uvicorn api.app:app works)
    global app
    if name == "app":
        app = create_app()
        return app
    raise AttributeError(name)
