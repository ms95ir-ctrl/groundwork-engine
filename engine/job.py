"""R5: the run flow. A job carries out a plan (engine/plan.py): the agents run their tools one after another on the
project's own data, the display window explains each step in an engineer's words, 3-4 questions are put to the user
along the way, and at the end the user is asked "Are you happy with the result?" and signs off.

  jobs = Jobs(engine)                     clock and question time are injectable (tests)
  jobs.start(plan_id)          -> job     runs until the first question (or the final sign-off)
  jobs.answer(job_id, qid, choice, note)  the user's answer; the job carries on
  jobs.tick(job_id)                       takes the default of a question whose time is up; the job carries on
  jobs.sign_off(job_id, choice, note)     the final "happy?" answer
  jobs.get(job_id)             -> job     (calls tick first, so a restart or a missed timer never leaves a job stuck)

Events go to the store under the job id (SSE like a run): job.started, narration, agent.status, question.asked,
question.answered, job.signoff_requested, job.finished.

Where the questions come from. Every sign-off point in a tool (a human step) has an entry in QUESTIONS: how
interesting it is to the user (weight; 0 = never asked), the plain question, the recommended answer and why. At the
start the job picks the MAX_QUESTIONS most interesting sign-off points in the plan, spread over the tools. The others
take their recommended answer at once; it is narrated and held for the user's sign-off at the end. A question waits
QUESTION_SECONDS; then the recommended answer is taken and the job carries on. When the plan has fewer than
MIN_QUESTIONS sign-off points worth asking, the user is also asked to confirm a tool's high findings.

Rules kept: code writes every word shown (templates below, figures only from tool results and project facts); no
figure or date comes from a model. The final sign-off has no countdown: a person signs off, never a default.
"""
from __future__ import annotations

import json
import math
import threading
import time
import uuid
from datetime import datetime, timezone

from engine import plan as pm_plan
from engine import projects, team
from engine.coordinator import catalog_entry
from engine.runner import RunError

MAX_QUESTIONS = 4
MIN_QUESTIONS = 3
QUESTION_SECONDS = 30
FINAL_YES, FINAL_NO = "Yes, sign off", "Not yet, send back"
FINDINGS_YES, FINDINGS_NO = "Confirm them as issues to act on", "Leave them open for now"
FOLLOW_YES, FOLLOW_NO = "Yes, run it", "No, finish here"
SEV_ORDER = {"high": 0, "medium": 1, "low": 2, "info": 3}


def _sev_count(findings, *sevs) -> int:
    return sum(1 for f in findings if f["severity"] in sevs)


def _serious(findings) -> bool:
    return _sev_count(findings, "high", "medium") > 0


# (tool id, step id) -> weight, question (plain), default option (or a function of the run's findings -> option), why.
# `why` may be a dict option -> reason when the default depends on the findings.
QUESTIONS = {
    ("planner.programme-quality-check", "thresholds"): dict(
        weight=0, ask="Use the usual limits for the programme check?", default="Confirm thresholds",
        why="these are the usual limits for a programme check; nothing is calculated until they are set"),
    ("planner.programme-quality-check", "signoff"): dict(
        weight=2, ask="Pia has checked the programme's logic. What goes back to the planner?",
        default=lambda fs: "Return" if _sev_count(fs, "high") else "Accept with comments",
        why={"Return": "there are high findings, so the programme goes back to the planner to be fixed",
             "Accept with comments": "only minor findings; accept and pass the comments on"}),
    ("planner.monthly-update-review", "logic_choice"): dict(
        weight=3, ask=("Some activities were reported as progressing before the work they depend on was finished. "
                       "Should Pia keep the planned logic, or let the reported progress override it?"),
        default="retained logic",
        why=("retained logic is the cautious reading: the remaining work still waits for its predecessors, so the "
             "forecast is not flattered")),
    ("planner.monthly-update-review", "signoff"): dict(
        weight=1, ask="Pia has compared this month's update with last month's. Accept it as the update of record?",
        default="Sign off", why="the comparison is calculated in code; the findings stay listed next to it"),
    ("planner.monthly-update-review", "pm_ack"): dict(
        weight=0, ask="Acknowledge the signed update?", default="Acknowledge",
        why="it only records that the project manager has seen the update"),
    ("planner.three-week-look-ahead", "confirm_assignments"): dict(
        weight=2, ask=("Some activities in the next three weeks have no crew or material confirmed. Confirm the "
                       "assignments as they stand, or go ahead with the gaps flagged?"),
        default="Proceed with blanks flagged", why="the gaps stay visible on the list instead of being guessed"),
    ("planner.three-week-look-ahead", "site_manager_signs"): dict(
        weight=1, ask="Use this look-ahead as the working list for the next three weeks?",
        default="Sign look-ahead as working list", why="the conflicts found are listed on it for the site team"),
    ("qs-office.monthly-valuation-check", "signoff"): dict(
        weight=3, ask=("Quentin has checked the payment application line by line against the measured quantities "
                       "and the instructed changes. Accept his recommended amount?"),
        default="Accept",
        why=("the recommended amount is calculated from the measured quantities and the instructed changes; "
             "the differences stay listed as findings")),
    ("qs-office.quantity-reconciliation", "signoff"): dict(
        weight=2, ask=("Quentin has compared the billed quantities with what was measured. Accept the rows that "
                       "agree within the tolerance, and keep the rest open?"),
        default="Accept within-band rows", why="the rows outside the tolerance stay open as findings"),
    ("qs-office.budget-against-forecast", "signoff"): dict(
        weight=3, ask=("The cost forecast can be read two ways: from the orders already placed, or from the "
                       "estimate to complete. Which forecast do you believe, and what about the open risks?"),
        default="Accept commitment forecast",
        why="the forecast built from orders actually placed is the firmer of the two"),
    ("site-gate.daily-site-report", "signoff"): dict(
        weight=1, ask="Sam has turned the foremen's notes into the daily report. Sign it for that day?",
        default="sign", why="the gaps found are listed in the report itself"),
    ("site-gate.labour-and-plant-records", "signoff"): dict(
        weight=1, ask="Confirm the week's labour and plant register?",
        default="confirm", why="the totals are added up in code from the timesheets and plant logs"),
    ("site-gate.weekly-progress-report", "signoff"): dict(
        weight=2, ask="Sam has rolled the week's daily reports into the weekly progress report. Issue it?",
        default="issue", why="the issues found are part of the report, so issuing it puts them in front of the team"),
    ("buyer.procurement-schedule", "signoff"): dict(
        weight=3, ask=("Bea has worked back from the dates material is needed on site to the dates it must be "
                       "ordered. Use these as the buying deadlines?"),
        default="confirm", why="a late order is what this check exists to catch; confirming puts the deadlines in front of the buyers now"),
    ("buyer.quote-levelling", "signoff"): dict(
        weight=3, ask=("The supplier quotes are levelled on the same scope. Sign the sheet so the best bidder can "
                       "go forward, or ask the bidders to clarify first?"),
        default=lambda fs: "clarify" if _serious(fs) else "approve",
        why={"clarify": "the levelling found gaps or exclusions; clarify them before anyone is taken forward to award",
             "approve": "the quotes cover the same scope; the sheet can go forward"}),
    ("buyer.po-invoice-matching", "signoff"): dict(
        weight=3, ask=("Bea has matched the invoices to the order and the delivery notes. Some lines do not match. "
                       "Approve, hold or part-pay?"),
        default=lambda fs: "hold" if _serious(fs) else "approve",
        why={"hold": "hold the invoices until the mismatches are explained; nothing is paid on an unmatched line",
             "approve": "every line matches an order and a delivery"}),
    ("contracts.change-register", "decision"): dict(
        weight=3, ask=("Conrad has logged every potential change from the letters, instructions and minutes. "
                       "Pursue them, or ask for more information first?"),
        default="pursue",
        why="pursuing keeps the entitlement alive; a change not pursued now is hard to recover later"),
    ("contracts.notice-deadline-tracking", "confirm_awareness"): dict(
        weight=2, ask=("The notice clocks start from the day the team became aware of each event. Confirm the "
                       "awareness dates Conrad read from the records?"),
        default="confirm", why="the dates come from the site records and letters; no clock runs until they are confirmed"),
    ("contracts.notice-deadline-tracking", "decision"): dict(
        weight=3, ask="Notices are due or overdue. Send Conrad's draft notices, hold them, or take advice first?",
        default="send",
        why=("a notice sent costs little and a notice missed can lose the time; 'send' stays a proposal until the "
             "director confirms")),
    ("contracts.delay-claim-build-up", "review"): dict(
        weight=3, ask="Conrad has built up the delay claim. Is it ready to issue, or does it need more records first?",
        default=lambda fs: "needs_more_records" if _serious(fs) else "ready_to_issue",
        why={"needs_more_records": "the build-up has gaps in its evidence; a claim is only as strong as its records",
             "ready_to_issue": "the time and cost are backed by the programme and the site records"}),
    ("meeting-room.minutes-action-tracker", "*chair_action"): dict(
        weight=2, ask="Mina matched a later document to an action from the minutes. Does it really close the action?",
        default="Reject match (stays open)",
        why="an action stays open until someone has read the reply and agrees it closes it"),
    ("meeting-room.minutes-action-tracker", "chair_agenda"): dict(
        weight=1, ask="Put the open actions on the next meeting's agenda?", default="Confirm agenda",
        why="open actions belong on the next agenda"),
    ("meeting-room.decision-trail", "director_confirms"): dict(
        weight=2, ask="Mina has traced who decided what on the question. Is the trail a fair record of the file?",
        default=lambda fs: "Note missing document" if _serious(fs) else "Confirm trail",
        why={"Note missing document": "a document the trail needs is not in the file; note it rather than confirm a gap",
             "Confirm trail": "every step of the decision is on file"}),
    ("meeting-room.handover-pack", "outgoing_manager_confirms"): dict(
        weight=1, ask="Is this a fair list of what is handed over?", default="Confirm pack",
        why="confirming the list closes no item; the open items go to the new manager"),
}


def question_for(tool_id: str, step_id: str) -> dict | None:
    q = QUESTIONS.get((tool_id, step_id))
    if q is None and tool_id == "meeting-room.minutes-action-tracker" and step_id.startswith("chair_") \
            and step_id != "chair_agenda":
        q = QUESTIONS[(tool_id, "*chair_action")]
    return q


def label(option: str) -> str:
    """An option as the user reads it: 'needs_more_records' -> 'Needs more records'."""
    t = str(option).replace("_", " ").replace("-", " ").strip()
    return t[:1].upper() + t[1:]


def _now_iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _first_sentence(text: str) -> str:
    text = " ".join(str(text or "").split())
    cut = text.find(". ")
    return text if cut < 0 else text[:cut + 1]


def _count_line(findings: list[dict]) -> str:
    if not findings:
        return "no findings"
    parts = [f"{n} {s}" for s in ("high", "medium", "low") if (n := _sev_count(findings, s))]
    info = _sev_count(findings, "info")
    head = f"{len(findings)} finding{'s' if len(findings) != 1 else ''}"
    if parts:
        head += " (" + ", ".join(parts) + (f", and {info} for information" if info else "") + ")"
    elif info:
        head += " (all for information)"
    return head


def _top(findings: list[dict], n: int = 3) -> list[dict]:
    """The findings that matter, most serious first; information lines are noise on this screen (SENSE-CHECK 2)."""
    serious = [f for f in findings if f["severity"] != "info"]
    seen, out = set(), []
    for f in sorted(serious, key=lambda f: SEV_ORDER.get(f["severity"], 9)):
        if f["title"] in seen:
            continue
        seen.add(f["title"])
        out.append(f)
    return out[:n]


class JobError(Exception):
    pass


class Jobs:
    def __init__(self, engine, clock=time.time, question_seconds: float = QUESTION_SECONDS, timers: bool = False):
        self.engine = engine
        self.clock = clock
        self.question_seconds = question_seconds
        self.timers = timers  # served app: a timer takes the default when a question's time is up
        self._locks: dict[str, threading.RLock] = {}
        self._guard = threading.Lock()
        self._starting: set[str] = set()
        self._live: dict[str, dict] = {}  # job id -> the job dict being driven (the organigram watcher updates it)

    # ---- plumbing -----------------------------------------------------------------------------------------------
    def _lock(self, job_id):
        with self._guard:
            return self._locks.setdefault(job_id, threading.RLock())

    def _ev(self, job, type_, **data):
        return self.engine.store.add_event(job["id"], type_, data)

    def _say(self, job, text, phase, n=None, agent=None):
        job["narration"].append({"phase": phase, "n": n, "agent": agent, "text": text})
        self._ev(job, "narration", phase=phase, n=n, agent=agent, text=text)

    def _save(self, job):
        self.engine.store.save_job(job)

    def _agent(self, job, agent_id, state, now=None):
        box = job["organigram"][agent_id]
        box["state"], box["now"] = state, now
        self._ev(job, "agent.status", agent=agent_id, state=state, now=now, n=job["step"] + 1)

    # ---- start --------------------------------------------------------------------------------------------------
    def new_id(self) -> str:
        """A job id handed out before the job starts (the served app starts it in the background)."""
        jid = "jb-" + uuid.uuid4().hex[:12]
        with self._guard:
            self._starting.add(jid)
        return jid

    def starting(self, job_id: str) -> bool:
        return job_id in self._starting

    def start(self, plan_id: str, job_id: str | None = None) -> dict:
        try:
            return self._start(plan_id, job_id)
        finally:
            self._starting.discard(job_id)

    def _start(self, plan_id: str, job_id: str | None) -> dict:
        plan = self.engine.store.get_plan(plan_id)
        if plan is None:
            raise KeyError(f"unknown plan {plan_id}")
        if not plan["steps"]:
            raise JobError("the plan has no steps; there is nothing to run")
        if plan.get("missing_agents"):
            raise JobError("agents missing from the run box: " + ", ".join(plan["missing_agents"]))
        card = projects.get_project(plan["project_id"])
        job = {
            "id": job_id or "jb-" + uuid.uuid4().hex[:12], "plan_id": plan_id, "project_id": plan["project_id"],
            "project_name": plan["project_name"], "prompt": plan["prompt"], "pm": plan["pm"],
            "status": "running", "step": 0, "steps": [], "questions": [], "defaults_taken": [],
            "narration": [], "final": None, "created": self.clock(),
            "organigram": {a["id"]: {"name": a["name"], "title": a["title"], "steps": a["steps"], "state": "waiting",
                                     "now": None} for a in plan["organigram"]["agents"]},
            "chosen": self._choose_questions(plan),
            "people": card["people"], "plan_steps": plan["steps"], "followup_asked": False,
        }
        for s in plan["steps"]:
            job["steps"].append({"n": s["n"], "tool_id": s["tool_id"], "tool_name": s["tool_name"],
                                 "agent": s["agent"], "run_id": None, "status": "waiting", "findings": None})
        self._save(job)
        self._ev(job, "job.started", plan_id=plan_id, project_id=job["project_id"], pm=plan["pm"],
                 steps=[{k: s[k] for k in ("n", "tool_id", "tool_name", "agent")} for s in plan["steps"]],
                 organigram=plan["organigram"])
        self._say(job, plan["intro"], "intro", agent=plan["pm"]["id"])
        if job["chosen"]:
            self._say(job, f"{plan['pm']['name']}: along the way I will put {self._q_words(len(job['chosen']))} to "
                      f"you. Each waits {int(self.question_seconds)} seconds; if you do not answer, the team takes "
                      "the recommended answer and carries on.", "intro", agent=plan["pm"]["id"])
        return self._drive(job["id"], job)

    @staticmethod
    def _q_words(n):
        return {1: "one question", 2: "two questions", 3: "three questions", 4: "four questions"}.get(n, f"{n} questions")

    def _choose_questions(self, plan) -> list[str]:
        """'<n>:<step id>' of the sign-off points to ask: the most interesting, at most MAX_QUESTIONS, spread over
        the tools (at most ceil(MAX/tools) from one tool), never the first sign-off point of the job if it comes
        before any result (weight 0 does that for the threshold check)."""
        cands = []
        for s in plan["steps"]:
            cls = self.engine.tools[s["tool_id"]]
            for i, st in enumerate(cls().steps()):
                if st.kind != "human":
                    continue
                q = question_for(s["tool_id"], st.id)
                w = q["weight"] if q else 1
                if w > 0:
                    cands.append((s["n"], i, st.id, w))
        per_tool = max(1, math.ceil(MAX_QUESTIONS / max(1, len(plan["steps"]))))
        picked, used = [], {}
        for n, i, sid, w in sorted(cands, key=lambda c: (-c[3], c[0], c[1])):
            if len(picked) >= MAX_QUESTIONS:
                break
            if used.get(n, 0) >= per_tool:
                continue
            used[n] = used.get(n, 0) + 1
            picked.append((n, i, sid))
        return [f"{n}:{sid}" for n, i, sid in sorted(picked)]

    # ---- the loop -----------------------------------------------------------------------------------------------
    def _drive(self, job_id: str, job: dict | None = None) -> dict:
        """Run the plan from where it stands until a question is open, the final sign-off is asked, or it ends."""
        with self._lock(job_id):
            job = job or self.engine.store.get_job(job_id)
            self._live[job_id] = job
            while job["status"] == "running":
                if job["step"] >= len(job["steps"]):
                    if self._ask_followup(job):
                        break
                    self._finish(job)
                    break
                self._advance(job)
                self._save(job)
            self._save(job)
            return job

    def _advance(self, job):
        """One move of the current step: start its tool, or carry its run on past a sign-off point."""
        s = job["steps"][job["step"]]
        plan = {"steps": job["plan_steps"]}
        ps = plan["steps"][job["step"]]
        eng = self.engine
        if s["run_id"] is None:
            self._before(job, plan, ps)
            inp = {**projects.tool_input(job["project_id"], s["tool_id"]), "project_id": job["project_id"]}
            s["run_id"] = eng.start(s["tool_id"], inp)
            s["status"] = "running"
            self._watch(job["id"], s)
            run = eng.execute(s["run_id"])
        else:
            self._watch(job["id"], s)  # again after a restart; replaces the earlier watcher
            run = eng.store.get_run(s["run_id"])
        if run["status"] == "waiting":
            self._at_signoff(job, s, run)
            return
        self._after(job, plan, ps, s, run)

    def _watch(self, job_id, s):
        """Forward the tool's step starts to the organigram box (the agent's box shows the tool step running now)."""
        agent = s["agent"]["id"]

        def on(ev):
            if ev["type"] == "step.started":
                job = self._live.get(job_id)
                if job is not None:
                    job["organigram"][agent].update(state="working", now=ev.get("title"))
                self.engine.store.add_event(job_id, "agent.status", {
                    "agent": agent, "state": "working", "now": ev.get("title"), "n": s["n"], "run_id": s["run_id"]})
        self.engine.watch(s["run_id"], on)

    def _before(self, job, plan, ps):
        e = catalog_entry(ps["tool_id"]) or {}
        card = projects.get_project(job["project_id"])
        data = next((d for d in card["data"]["sets"] if d["tool_id"] == ps["tool_id"]), None)
        n, total = ps["n"], len(plan["steps"])
        lines = [f"Step {n} of {total}: {ps['agent']['name']} ({ps['agent']['title'].lower()}) runs the "
                 f"{ps['tool_name'].lower()}."]
        if e.get("purpose"):
            lines.append(_first_sentence(e["purpose"]))
        if data:
            lines.append(f"It reads the project's {data['label'].lower()}: {data['detail']}.")
        for r in ps.get("receives", []):
            src = plan["steps"][r["from"] - 1]
            lines.append(f"From step {r['from']} ({src['tool_name'].lower()}) it takes {r['what']}.")
        if ps.get("why"):
            lines.append(f"Why this tool: {ps['why']}.")
        self._agent(job, ps["agent"]["id"], "working", "starting")
        self._say(job, " ".join(lines), "before", n=n, agent=ps["agent"]["id"])

    def _after(self, job, plan, ps, s, run):
        eng = self.engine
        eng.unwatch(s["run_id"])
        fs = eng.store.findings(s["run_id"])
        s["findings"] = {sev: _sev_count(fs, sev) for sev in ("high", "medium", "low", "info")}
        name = ps["agent"]["name"]
        if run["status"] in ("done", "ended"):
            s["status"] = "done"
            lines = [f"{name} finished the {ps['tool_name'].lower()}: {_count_line(fs)}."]
            top = _top(fs)
            if top:
                lines.append("The ones that matter:")
                lines += [f"- {f['title']} ({f['severity']})" for f in top]
            for m in ps.get("measures", []):
                lines.append(f"This result measures objective {m['id']}: {m['text'].rstrip('.')}"
                             + (f" ({m['status']})." if m.get("status") else "."))
            so = ps["signoff"]
            who = f"{so['role']}" + (f" ({so['person']})" if so.get("person") else "")
            lines.append(f"Signs off this result on the project: {who}.")
            self._say(job, "\n".join(lines), "result", n=ps["n"], agent=ps["agent"]["id"])
            self._agent(job, ps["agent"]["id"], "done" if not self._more_for(job, ps["agent"]["id"]) else "waiting",
                        None)
            if self._ask_findings(job, s, fs):
                return
        else:
            s["status"] = "sent back" if run["status"] == "rejected" else "failed"
            last = next((e for e in reversed(eng.store.events(s["run_id"])) if e["type"] == "run.failed"), {})
            self._say(job, f"{name} stopped the {ps['tool_name'].lower()}: {last.get('error') or run['status']}. "
                      "The team carries on with the next step; this result is left out of the sign-off.",
                      "result", n=ps["n"], agent=ps["agent"]["id"])
            self._agent(job, ps["agent"]["id"], "stopped", None)
        job["step"] += 1

    def _more_for(self, job, agent_id) -> bool:
        return any(x["agent"]["id"] == agent_id and x["status"] == "waiting" for x in job["steps"][job["step"] + 1:])

    # ---- sign-off points inside a tool --------------------------------------------------------------------------
    def _pending(self, run_id):
        return next((so for so in self.engine.store.signoffs(run_id) if so["answer"] is None), None)

    def _default(self, q, options, findings):
        if q is None:
            opt = next((o for o in options if o not in ("Send back", "send back", "send-back", "reject")), options[0])
            return opt, "the first answer that lets the work carry on"
        opt = q["default"](findings) if callable(q["default"]) else q["default"]
        if opt not in options:  # a tool asked with fewer options (e.g. only an acknowledgement)
            return options[0], "the only answer offered"
        why = q["why"][opt] if isinstance(q["why"], dict) else q["why"]
        return opt, why

    def _at_signoff(self, job, s, run):
        so = self._pending(s["run_id"])
        if so is None:  # cannot happen with a consistent store; never loop on it
            raise JobError(f"run {s['run_id']} waits with no open sign-off")
        q = question_for(s["tool_id"], so["step_id"])
        fs = self.engine.store.findings(s["run_id"])
        opt, why = self._default(q, so["options"], fs)
        key = f"{s['n']}:{so['step_id']}"
        if key in job["chosen"] and len(so["options"]) > 1:
            self._ask(job, kind="signoff", n=s["n"], run_id=s["run_id"], step_id=so["step_id"],
                      question=(q or {}).get("ask") or so["question"], detail=so["question"],
                      options=so["options"], default=opt, why=why, findings=fs)
            return
        agent = s["agent"]["name"]
        job["defaults_taken"].append({"n": s["n"], "step_id": so["step_id"], "answer": opt, "why": why,
                                      "question": (q or {}).get("ask") or so["question"]})
        ask = (q or {}).get("ask") or so["question"]
        self._say(job, f"{agent} takes the recommended answer to \"{ask}\": {label(opt)}, because {why}. "
                  "It is held for your sign-off at the end.",
                  "default", n=s["n"], agent=s["agent"]["id"])
        self._resume(job, s, opt, "Recommended answer taken by the team; held for the final sign-off.")

    def _resume(self, job, s, choice, note):
        try:
            self.engine.resume(s["run_id"], choice, note=note)
        except RunError as e:
            raise JobError(str(e)) from e

    # ---- questions to the user ----------------------------------------------------------------------------------
    def _ask(self, job, *, kind, n, run_id, step_id, question, detail, options, default, why, findings):
        now = self.clock()
        qid = f"q{len(job['questions']) + 1}"
        s = job["steps"][n - 1]
        so_far = _top(findings, 2)
        context = ""
        if so_far:
            context = (f"So far {s['agent']['name']} has found " + _count_line(findings) + ", among them: "
                       + "; ".join(f["title"] for f in so_far) + ".")
        q = {"id": qid, "kind": kind, "n": n, "run_id": run_id, "step_id": step_id, "agent": s["agent"],
             "question": question, "detail": detail, "context": context, "options": options,
             "labels": [label(o) for o in options], "default": default,
             "default_why": why, "asked": now, "deadline": now + self.question_seconds,
             "seconds": self.question_seconds, "answer": None, "answered_by": None, "note": ""}
        job["questions"].append(q)
        job["status"] = "asking"
        self._agent(job, s["agent"]["id"], "asking", question)
        self._ev(job, "question.asked", **{k: q[k] for k in ("id", "kind", "n", "agent", "question", "detail",
                                                             "context", "options", "labels", "default", "default_why",
                                                             "seconds")},
                 deadline=_now_iso(q["deadline"]))
        if self.timers:
            t = threading.Timer(max(0.0, q["deadline"] - self.clock()) + 0.05, lambda: self.tick(job["id"]))
            t.daemon = True
            t.start()

    def _ask_findings(self, job, s, fs) -> bool:
        """Fill-in question: confirm a tool's high findings, when the plan cannot reach MIN_QUESTIONS otherwise."""
        asked = len(job["questions"])
        left = sum(1 for k in job["chosen"] if int(k.split(":")[0]) > s["n"])
        open_ = [f for f in fs if f["status"] == "Open"]
        sev = "high" if any(f["severity"] == "high" for f in open_) else "medium"
        high = [f for f in open_ if f["severity"] == sev]
        if asked >= MAX_QUESTIONS or asked + left >= MIN_QUESTIONS or not high:
            return False
        n = len(high)
        self._ask(job, kind="findings", n=s["n"], run_id=s["run_id"], step_id=None,
                  question=(f"{s['agent']['name']} raised {n} {sev} finding{'s' if n != 1 else ''}. Confirm "
                            + ("them as issues" if n != 1 else "it as an issue") + " the team acts on?"),
                  detail="\n".join(f"- {f['title']}" for f in high), options=[FINDINGS_YES, FINDINGS_NO],
                  default=FINDINGS_YES, why="code found them in the project's own data; confirming puts them on the action list",
                  findings=fs)
        job["steps"][s["n"] - 1]["findings_question"] = [f["id"] for f in high]
        return True

    def _followup(self, job) -> dict | None:
        """The next tool the plan's results feed (plan.HANDOFFS), not yet in the plan and with project data."""
        have = [s["tool_id"] for s in job["plan_steps"]]
        ready = set(projects.get_project(job["project_id"])["data"]["tools_ready"]) & set(self.engine.tools)
        for src in reversed(job["plan_steps"]):
            for a, b, what in pm_plan.HANDOFFS:
                if a == src["tool_id"] and b not in have and b in ready:
                    return {"tool_id": b, "from": src["n"], "what": what}
        return None

    def _ask_followup(self, job) -> bool:
        """Fill-in question at the end: run the tool the results feed next. Asked once, only below MIN_QUESTIONS."""
        if job["followup_asked"] or len(job["questions"]) >= MIN_QUESTIONS or len(job["plan_steps"]) >= pm_plan.MAX_TOOLS:
            return False
        f = self._followup(job)
        if f is None:
            return False
        job["followup_asked"] = True
        e = catalog_entry(f["tool_id"])
        ag = team.agent(e["department"])
        src = job["plan_steps"][f["from"] - 1]
        last = job["steps"][-1]
        fs = self.engine.store.findings(last["run_id"]) if last["run_id"] else []
        self._ask(job, kind="followup", n=last["n"], run_id=None, step_id=None,
                  question=(f"{ag['name']} could take this further: the {src['tool_name'].lower()} gives the "
                            f"{e['name'].lower()} {f['what']}. Shall {ag['name']} run it now?"),
                  detail=_first_sentence(e.get("purpose", "")), options=[FOLLOW_YES, FOLLOW_NO], default=FOLLOW_NO,
                  why="you asked for what is done; the follow-up can be asked for on its own", findings=fs)
        job["questions"][-1]["followup"] = f
        return True

    def _add_step(self, job, f):
        e = catalog_entry(f["tool_id"])
        ag = team.agent(e["department"])
        n = len(job["plan_steps"]) + 1
        ps = {"n": n, "tool_id": f["tool_id"], "tool_name": e["name"],
              "agent": {"id": ag["id"], "name": ag["name"], "title": ag["title"]},
              "why": "you asked for it as a follow-up", "measures": [], "after": [f["from"]],
              "receives": [{"from": f["from"], "what": f["what"]}],
              "signoff": pm_plan._signoff(e["signoff_by"], job["people"]), "agent_ready": True}
        job["plan_steps"].append(ps)
        job["steps"].append({"n": n, "tool_id": ps["tool_id"], "tool_name": ps["tool_name"], "agent": ps["agent"],
                             "run_id": None, "status": "waiting", "findings": None})
        box = job["organigram"].setdefault(ag["id"], {"name": ag["name"], "title": ag["title"], "steps": [],
                                                      "state": "waiting", "now": None})
        box["steps"].append(n)
        self._ev(job, "job.step_added", n=n, tool_id=ps["tool_id"], tool_name=ps["tool_name"], agent=ps["agent"])

    def _open_question(self, job):
        return next((q for q in job["questions"] if q["answer"] is None), None)

    def answer(self, job_id: str, qid: str, choice: str, note: str = "", by: str = "you") -> dict:
        with self._lock(job_id):
            job = self.engine.store.get_job(job_id)
            if job is None:
                raise KeyError("unknown job")
            q = self._open_question(job)
            if job["status"] != "asking" or q is None:
                raise JobError(f"job is {job['status']}, no question is open")
            if qid != q["id"]:
                raise JobError(f"the open question is {q['id']}, not {qid}")
            if choice not in q["options"]:
                raise ValueError(f"choice must be one of {q['options']}")
            q.update(answer=choice, answered_by=by, note=note, answered=self.clock())
            s = job["steps"][q["n"] - 1]
            if by == "default":
                text = (f"No answer in {int(q['seconds'])} seconds. {q['agent']['name']} takes the recommended answer, "
                        f"{label(choice)}: {q['default_why']}. It is held for your sign-off at the end.")
            else:
                text = f"You chose: {label(choice)}." + (f" Your note: {note}" if note else "")
            self._ev(job, "question.answered", id=q["id"], answer=choice, by=by, note=note)
            self._say(job, text, "answer", n=q["n"], agent=q["agent"]["id"])
            job["status"] = "running"
            self._agent(job, s["agent"]["id"], "working", None)
            if q["kind"] == "signoff":
                why = "Answered by the user." if by == "you" else "No answer in time; recommended answer taken."
                self._resume(job, s, choice, " ".join(x for x in (why, note) if x))
            elif q["kind"] == "followup":
                if choice == FOLLOW_YES:
                    self._add_step(job, q["followup"])
            else:
                if choice == FINDINGS_YES:
                    for fid in s.get("findings_question", []):
                        self.engine.set_finding(s["run_id"], fid, "Confirmed")
                job["step"] += 1  # the findings question comes after the tool has finished
            self._save(job)
            return self._drive(job_id, job)

    def tick(self, job_id: str) -> dict | None:
        """Take the default of an open question whose time is up. Safe to call any time, from any thread."""
        with self._lock(job_id):
            job = self.engine.store.get_job(job_id)
            if job is None:
                return None
            q = self._open_question(job)
            if job["status"] != "asking" or q is None or self.clock() < q["deadline"]:
                return job
            return self.answer(job_id, q["id"], q["default"], by="default")

    # ---- the end ------------------------------------------------------------------------------------------------
    def _finish(self, job):
        done = [s for s in job["steps"] if s["status"] == "done"]
        lines = [f"{job['pm']['name']}: all {len(job['steps'])} step{'s' if len(job['steps']) != 1 else ''} are "
                 f"through for {job['project_name']}."]
        for s in job["steps"]:
            if s["status"] == "done":
                f = s["findings"] or {}
                tail = ", ".join(f"{f[k]} {k}" for k in ("high", "medium", "low") if f.get(k)) or "nothing serious"
                lines.append(f"- {s['agent']['name']}, {s['tool_name'].lower()}: {tail}.")
            else:
                lines.append(f"- {s['agent']['name']}, {s['tool_name'].lower()}: {s['status']}.")
        yours = [q for q in job["questions"] if q["answered_by"] == "you"]
        by_default = [q for q in job["questions"] if q["answered_by"] == "default"] + job["defaults_taken"]
        if yours:
            lines.append(f"You answered {len(yours)} of the questions yourself.")
        if by_default:
            lines.append(f"{len(by_default)} decision{'s were' if len(by_default) != 1 else ' was'} taken on the "
                         "recommended answer; they are listed below and need your sign-off too.")
        lines.append("Every figure came from code; the drafts are the agents'. Are you happy with the result?")
        self._say(job, "\n".join(lines), "end", agent=job["pm"]["id"])
        for a in job["organigram"]:
            if job["organigram"][a]["state"] not in ("stopped",):
                job["organigram"][a].update(state="done", now=None)
        job["final"] = {"question": "Are you happy with the result?", "options": [FINAL_YES, FINAL_NO],
                        "defaults_to_confirm": by_default, "answer": None, "note": "", "at": None,
                        "steps_done": len(done)}
        job["status"] = "signoff"
        self._ev(job, "job.signoff_requested", question=job["final"]["question"], options=job["final"]["options"],
                 defaults_to_confirm=[{k: d.get(k) for k in ("n", "question", "answer")} for d in by_default])

    def sign_off(self, job_id: str, choice: str, note: str = "") -> dict:
        with self._lock(job_id):
            job = self.engine.store.get_job(job_id)
            if job is None:
                raise KeyError("unknown job")
            if job["status"] != "signoff":
                raise JobError(f"job is {job['status']}, not waiting for the final sign-off")
            if choice not in job["final"]["options"]:
                raise ValueError(f"choice must be one of {job['final']['options']}")
            if choice == FINAL_NO and not note.strip():
                raise ValueError("say what is wrong in a note, so the team knows what to change")
            job["final"].update(answer=choice, note=note, at=self.clock())
            job["status"] = "signed_off" if choice == FINAL_YES else "sent_back"
            text = ("You signed off the result. The decisions taken on the recommended answer are signed off with it."
                    if choice == FINAL_YES else f"You sent the result back: {note}")
            self._say(job, text, "signoff", agent=job["pm"]["id"])
            self._ev(job, "job.finished", status=job["status"], answer=choice, note=note)
            self._save(job)
            return job

    def get(self, job_id: str) -> dict | None:
        job = self.tick(job_id)
        return job


def public(job: dict) -> dict:
    """The job as the API shows it (internal fields dropped, times as ISO)."""
    out = {k: v for k, v in job.items() if k not in ("chosen", "people")}
    out["questions"] = [{**q, "asked": _now_iso(q["asked"]), "deadline": _now_iso(q["deadline"])}
                        for q in job["questions"]]
    out["open_question"] = next((q for q in out["questions"] if q["answer"] is None), None)
    return json.loads(json.dumps(out, default=str))
