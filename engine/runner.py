"""Run loop. Steps run in order; code steps call calc, agent steps call ctx.llm,
human steps persist a sign-off and the run PAUSES (status 'waiting'). resume() records
the answer and continues from the next step. State lives in SQLite, so a restart loses nothing.

A sign-off choice acts through its explicit outcome (continue/annotate/send_back/rerun/end), never its name. Every step emits events for SSE.
"""
from __future__ import annotations

import os
import threading
import time
import uuid
from typing import Any

from engine.coordinator import handover
from engine.contract import DEFAULT_OUTCOMES, Answer, Finding, RunContext, SignOff, Tool
from engine.catalog_status import catalog_starred, catalog_status
from engine.figure_guard import _check_agent_output
from engine.registry import discover
from engine import chat as chat_mod
from engine.store import Store
from models.llm import CURRENT_TOOL, Llm, ON_LIVE_FALLBACK


DEPT_NAMES = {"planner": "Planner", "meeting-room": "Meeting room", "qs-office": "QS office",
              "buyer": "Buyer", "contracts": "Contracts", "site-gate": "Site gate", "demo": "Demo"}


class RunError(Exception):
    pass


class Engine:
    def __init__(self, store: Store | None = None, llm: Llm | None = None,
                 tools: dict[str, type[Tool]] | None = None):
        self.store = store or Store()
        self.llm = llm or Llm()
        self.tools = tools if tools is not None else discover()
        # Pause after each agent step so a person can watch the war room (GW_MOCK_STEP_MS; 0 = none).
        self.step_delay_ms = float(os.environ.get("GW_MOCK_STEP_MS", 0))
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()
        self._watchers: dict = {}  # run id -> callback(event); a job follows its tool runs (engine/job.py)

    def _lock(self, run_id):
        with self._guard:
            return self._locks.setdefault(run_id, threading.Lock())

    def list_tools(self):
        cat = catalog_status()  # catalog YAML status (display value); falls back to the tool's own attribute
        stars = catalog_starred()  # catalog YAML star/starred; catalog wins over the class attribute
        out = []
        for c in self.tools.values():
            slug = c.id.split(".", 1)[-1]
            out.append({"id": c.id, "name": getattr(c, "name", "") or slug.replace("-", " ").capitalize(),
                        "department": c.department, "department_name": DEPT_NAMES.get(c.department, c.department),
                        "signoff_by": c.signoff_by,
                        "starred": stars.get(c.id, bool(getattr(c, "starred", False))),
                        "status": cat.get(c.id) or getattr(c, "status", "ready"),
                        "steps": [{"id": s.id, "title": s.title, "kind": s.kind} for s in c().steps()]})
        return out

    def start(self, tool_id: str, input_: dict | None = None, route_id: str | None = None) -> str:
        if tool_id not in self.tools:
            raise RunError(f"unknown tool {tool_id}")
        run_id = uuid.uuid4().hex[:12]
        self.store.create_run(run_id, tool_id, input_ or {})
        if route_id:
            self.store.link_route(route_id, run_id)
        return run_id

    def _ev(self, run_id, type_, **data):
        ev = self.store.add_event(run_id, type_, data)
        cb = self._watchers.get(run_id)
        if cb:
            try:
                cb(ev)
            except Exception:  # noqa: BLE001  a watcher never breaks a run
                pass
        return ev

    def watch(self, run_id: str, callback) -> None:
        self._watchers[run_id] = callback

    def unwatch(self, run_id: str) -> None:
        self._watchers.pop(run_id, None)

    def _node(self, run_id, node, status):
        self._ev(run_id, "node.status", node=node, status=status)

    def _ctx(self, run, tool_cls, steps_done) -> RunContext:
        run_id = run["id"]
        dept = tool_cls.department
        ctx = RunContext(run_id=run_id, tool_id=run["tool_id"], input=run["input"])
        cur = {"step": ""}

        def on_finding(f: Finding):
            fid = self.store.add_finding(run_id, cur["step"], f)
            self._ev(run_id, "finding.created", step_id=cur["step"], finding={
                "id": fid, "severity": f.severity, "title": f.title, "detail": f.detail, "status": "Open",
                **({"code": f.code, "step_id": cur["step"]} if f.code else {})})
        ctx._on_finding = on_finding
        def call_llm(name, data):
            tok = CURRENT_TOOL.set(run["tool_id"])
            try:
                return self.llm.complete(name, data, dept)
            finally:
                CURRENT_TOOL.reset(tok)
        ctx._llm = call_llm
        ctx._cur = cur  # type: ignore[attr-defined]
        for s in steps_done:
            ctx.results[s["step_id"]] = s["result"]
            if "verified" in s:  # agent step with a figure-check verdict (Store.steps)
                ctx.checks[s["step_id"]] = {k: s[k] for k in ("verified", "unsupported_figures", "retried")}
            if s["kind"] == "human" and isinstance(s["result"], dict):
                r = s["result"]
                ctx.answers[s["step_id"]] = Answer(r.get("answer"), r.get("note", ""), r.get("payload"))
                ctx.notes[s["step_id"]] = r.get("note", "")
                ctx.payloads[s["step_id"]] = r.get("payload")
        return ctx

    def _fail(self, run_id, dept, step_id, i, kind, error, status="failed"):
        self.store.save_step(run_id, i, step_id, kind, "failed", {"error": error})
        self._ev(run_id, "step.failed", step_id=step_id, error=error)
        self._node(run_id, f"step:{step_id}", "failed")
        self._node(run_id, f"department:{dept}", "failed")
        self.store.set_run(run_id, status=status, next_step=i)
        self._ev(run_id, "run.failed", error=error)

    def _on_live_fallback(self, run_id, ctx, reason: str) -> None:
        """SSE `llm.mode` when a live call falls back to mock (docs/api/llm-mode.md)."""
        ctx._llm_fallback["reason"] = reason
        step_id = (getattr(ctx, "_cur", None) or {}).get("step") or None
        self._ev(run_id, "llm.mode", mode="mock", reason=reason, step_id=step_id)

    def execute(self, run_id: str) -> dict:
        """Run until the next sign-off or the end. No-op unless queued/running."""
        with self._lock(run_id):
            run = self.store.get_run(run_id)
            if not run:
                raise RunError("unknown run")
            if run["status"] not in ("queued", "running"):
                return run
            tool_cls = self.tools[run["tool_id"]]
            dept = tool_cls.department
            dname = DEPT_NAMES.get(dept, dept)
            steps = tool_cls().steps()
            ctx = self._ctx(run, tool_cls, self.store.steps(run_id))
            ctx._llm_fallback = {"reason": None}  # last live→mock reason in the current step
            tok = ON_LIVE_FALLBACK.set(lambda reason: self._on_live_fallback(run_id, ctx, reason))
            try:
                return self._execute_locked(run_id, run, tool_cls, steps, ctx, dept, dname)
            finally:
                ON_LIVE_FALLBACK.reset(tok)

    def _execute_locked(self, run_id, run, tool_cls, steps, ctx, dept, dname) -> dict:
            fresh = run["status"] == "queued"
            self.store.set_run(run_id, status="running")
            if fresh:
                self._ev(run_id, "run.started", tool_id=run["tool_id"], department=dept,
                         signoff_by=tool_cls.signoff_by, steps=[{"id": s.id, "kind": s.kind, "title": s.title} for s in steps])
                handover(self, run_id, run, tool_cls, steps)  # A3: coordinator -> department -> first step
            self._node(run_id, f"department:{dept}", "running")
            i = run["next_step"]
            while i < len(steps):
                st = steps[i]
                ctx._cur["step"] = st.id  # type: ignore[attr-defined]
                ctx._llm_fallback["reason"] = None
                if st.when is not None and not st.when(ctx):
                    self.store.save_step(run_id, i, st.id, st.kind, "skipped", None)
                    self._node(run_id, f"step:{st.id}", "skipped")
                    ctx.results[st.id] = None
                    i += 1
                    self.store.set_run(run_id, next_step=i)
                    continue
                self.store.save_step(run_id, i, st.id, st.kind, "running")
                self._ev(run_id, "step.started", step_id=st.id, kind=st.kind, title=st.title)
                self._node(run_id, f"step:{st.id}", "running")
                try:
                    out = st.run(ctx)
                except Exception as e:  # noqa: BLE001
                    self._fail(run_id, dept, st.id, i, st.kind, str(e))
                    return self.store.get_run(run_id)
                fig = {}  # figure rule for every agent step (engine/figure_guard.py): {verified, unsupported_figures, retried}
                if st.kind == "agent":
                    out, fig = _check_agent_output(ctx, st, out)
                    reason = ctx._llm_fallback.get("reason")
                    if reason:
                        fig["llm_mode"] = "mock"
                        fig["llm_mode_reason"] = reason
                if st.kind == "human":
                    if not isinstance(out, SignOff):
                        self._fail(run_id, dept, st.id, i, st.kind, "human step must return SignOff")
                        return self.store.get_run(run_id)
                    self.store.open_signoff(run_id, st.id, out)
                    self.store.save_step(run_id, i, st.id, st.kind, "waiting")
                    self.store.set_run(run_id, status="waiting", next_step=i)
                    self._node(run_id, f"step:{st.id}", "waiting")
                    self._ev(run_id, "signoff.requested", signoff_id=f"so-{st.id}", step_id=st.id,
                             by=tool_cls.signoff_by, question=out.question, shows=out.shows, options=out.options,
                             outcomes={o: out.outcome_for(o) for o in out.options})
                    self._ev(run_id, "run.waiting", step_id=st.id)
                    return self.store.get_run(run_id)
                self.store.save_step(run_id, i, st.id, st.kind, "done", out)
                if fig:
                    self.store.save_check(run_id, st.id, fig)
                if st.kind == "agent":
                    self._ev(run_id, "agent.message", step_id=st.id, actor=dname, text=str(out), **fig)
                    if self.step_delay_ms and self.llm.mode == "mock":
                        time.sleep(self.step_delay_ms / 1000)
                else:
                    self._ev(run_id, "code.result", step_id=st.id, text=f"{st.title}: done",
                             data=out if isinstance(out, dict) else {"value": out})
                self._ev(run_id, "step.finished", step_id=st.id, **fig)
                self._node(run_id, f"step:{st.id}", "done")
                ctx.results[st.id] = out
                i += 1
                self.store.set_run(run_id, next_step=i)
            self.store.set_run(run_id, status="done", next_step=i)
            self._node(run_id, f"department:{dept}", "done")
            self._ev(run_id, "run.finished", summary=f"{len(steps)} steps done, "
                     f"{len(self.store.findings(run_id))} findings.", results=ctx.results)
            return self.store.get_run(run_id)

    def resume(self, run_id: str, answer: str, step_id: str | None = None, note: str = "",
               payload: dict | None = None) -> dict:
        """Resume rule: record the choice in ctx.answers/ctx.notes, re-call the human step, then act on the
        option's explicit outcome (SignOff.outcome_for), never on the option's name."""
        with self._lock(run_id):
            run = self.store.get_run(run_id)
            if not run:
                raise RunError("unknown run")
            if run["status"] != "waiting":
                raise RunError(f"run is {run['status']}, not waiting for sign-off")
            tool_cls = self.tools[run["tool_id"]]
            i = run["next_step"]
            step = tool_cls().steps()[i]
            if step_id and step_id not in (step.id, f"so-{step.id}"):
                raise RunError(f"run is waiting at {step.id}, not {step_id}")
            so = next(s for s in self.store.signoffs(run_id) if s["step_id"] == step.id)
            if answer not in so["options"]:
                raise RunError(f"choice must be one of {so['options']}")
            outcome = so["outcomes"].get(answer) or DEFAULT_OUTCOMES.get(answer, "continue")
            ctx = self._ctx(run, tool_cls, self.store.steps(run_id))
            ctx._cur["step"] = step.id  # type: ignore[attr-defined]
            ctx.answers[step.id] = Answer(answer, note, payload)
            ctx.notes[step.id] = note
            ctx.payloads[step.id] = payload
            try:
                out = step.run(ctx)  # resume rule: re-call with the answer set
            except Exception as e:  # noqa: BLE001  mirror execute(): fail the run, never leave it 'waiting'
                self.store.answer_signoff(run_id, step.id, answer, note)  # closed: can't be answered again
                self._ev(run_id, "signoff.resolved", signoff_id=f"so-{step.id}", by=tool_cls.signoff_by,
                         choice=answer, note=note, payload=payload, outcome="error")
                self._fail(run_id, tool_cls.department, step.id, i, "human", str(e))
                return self.store.get_run(run_id)
            result = dict(out) if isinstance(out, dict) else {}
            result.setdefault("answer", answer)
            result.setdefault("note", note)
            result.setdefault("payload", payload)
            result["outcome"] = outcome
            self.store.answer_signoff(run_id, step.id, answer, note)
            self.store.save_step(run_id, i, step.id, "human", "done", result)
            self._ev(run_id, "signoff.resolved", signoff_id=f"so-{step.id}", by=tool_cls.signoff_by,
                     choice=answer, note=note, payload=payload, outcome=outcome)
            dept = tool_cls.department
            if outcome == "send_back":
                self._fail(run_id, dept, step.id, i, "human", f"Sent back by {tool_cls.signoff_by}", status="rejected")
                return self.store.get_run(run_id)
            self._ev(run_id, "step.finished", step_id=step.id)
            self._node(run_id, f"step:{step.id}", "done")
            if outcome == "end":
                self.store.set_run(run_id, status="ended", next_step=i + 1)
                self._node(run_id, f"department:{dept}", "done")
                self._ev(run_id, "run.finished", summary=f"Ended at sign-off by {tool_cls.signoff_by}: {answer}.")
                return self.store.get_run(run_id)
            if outcome == "rerun":
                self.store.clear_steps(run_id)
                self._ev(run_id, "agent.message", actor="Coordinator",
                         text=f"{tool_cls.signoff_by} asked for a re-run ({answer}). Starting again from step 1.")
                self.store.set_run(run_id, status="running", next_step=0)
            else:  # continue / annotate
                self.store.set_run(run_id, status="running", next_step=i + 1)
        return self.execute(run_id)

    def rerun_from(self, run_id: str, step_id: str) -> dict:
        """Re-run from a step: earlier results kept, that step and later ones recomputed by execute()."""
        with self._lock(run_id):
            info = chat_mod.prepare_rerun(self, run_id, step_id)
        return {**self.execute(run_id), "rerun": info}

    def chat(self, run_id: str, text: str, **kw) -> dict:
        return chat_mod.chat(self, run_id, text, **kw)  # answers from the run's own data; see engine/chat.py

    def set_finding(self, run_id: str, fid: str, status: str) -> None:
        if status not in ("Open", "Confirmed", "Dismissed"):
            raise RunError("status must be Open, Confirmed or Dismissed")
        if not self.store.set_finding_status(run_id, fid, status):
            raise RunError("unknown finding")
        self._ev(run_id, "finding.updated", finding_id=fid, status=status)

    def run_async(self, run_id: str, fn=None) -> threading.Thread:
        t = threading.Thread(target=fn or (lambda: self.execute(run_id)), daemon=True)
        t.start()
        return t

    def detail(self, run_id: str) -> dict | None:
        run = self.store.get_run(run_id)
        if not run:
            return None
        return {**run, "steps": self.store.steps(run_id), "findings": self.store.findings(run_id),
                "signoffs": self.store.signoffs(run_id)}
