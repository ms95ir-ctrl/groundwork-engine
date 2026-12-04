"""Chat about one run, answered from that run's own data (events, step results, findings).

Runner.chat delegates here. Rule 2 of the brief holds: a reply never carries a figure or a date that
is not in the run's data. Every reply is checked with lib/common.unsupported_figures against that data
(plus the counts this module computes in code, `facts`). A failing reply is redrafted once (live mode:
with a stricter instruction); a second failure gives FALLBACK, which contains no figure at all.

Intents (the same in mock and live mode; only the wording of free answers differs):
- "explain finding <id or title words>"  -> explains that finding from its own fields and its step.
- "re-run from step <id, title or number>" -> Engine.rerun_from: earlier steps kept, later ones recomputed
  through the normal run loop (events in order, sign-off pauses respected); the reply gives the new state.
- anything else -> mock: a deterministic lookup (a named step, a named figure) or a run summary;
  live: one model call through models/llm.py (cost log and cap apply), then the same check.

Errors are RunError: "unknown run", "unknown finding ...", "unknown step ..." (API 404) and state
conflicts such as "run is running ..." (API 409).
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from lib.common import unsupported_figures

FALLBACK = ("I can't confirm that figure from this run's data, so I won't quote it. "
            "Ask about a named step, a finding, or the run status.")
ACTOR = "Coordinator"
INSTRUCTION = ("Answer the question about this run using ONLY the run data given. Quote figures and dates "
               "exactly as they appear in the data. Never calculate, estimate or invent a number or date. "
               "If the data does not answer it, say so.")
STRICT = (INSTRUCTION + " Your previous answer quoted a figure or date that is not in the run data. "
          "Answer again without any number or date that is not copied verbatim from the data.")

_EXPLAIN = re.compile(r"\bexplain\b(?:\s+the)?\s+finding\s+(?P<ref>.+)$", re.I)
_RERUN = re.compile(r"\bre-?\s?run\b\s+(?:it\s+)?from\s+(?:the\s+)?(?:step\s+)?(?P<ref>.+)$", re.I)
_STOP = {"the", "what", "was", "were", "is", "are", "and", "for", "from", "this", "that", "run", "with", "how",
         "why", "which", "who", "show", "tell", "about", "does", "did", "its", "give", "value", "please", "step"}
_SUMMARY = {"status", "summary", "summarise", "summarize", "progress", "state", "findings", "overview", "where"}


def _run_or_error(engine, run_id: str) -> dict:
    from engine.runner import RunError
    run = engine.store.get_run(run_id)
    if not run:
        raise RunError("unknown run")
    return run


# ---- run data ------------------------------------------------------------------------------

def run_data(engine, run_id: str) -> dict:
    """The run's own data. Chat messages are left out, so a figure typed by a person never becomes a source."""
    run = _run_or_error(engine, run_id)
    evs = [e for e in engine.store.events(run_id) if e.get("type") != "chat.message"]
    return {"run": {"id": run["id"], "tool_id": run["tool_id"], "status": run["status"], "next_step": run["next_step"]},
            "steps": engine.store.steps(run_id), "findings": engine.store.findings(run_id), "events": evs}


def facts(engine, data: dict) -> dict:
    """Counts and names computed in code from the run data (allowed in a reply; checked like the data)."""
    run = data["run"]
    tool_cls = engine.tools.get(run["tool_id"])
    plan = [{"id": s.id, "title": s.title, "kind": s.kind} for s in tool_cls().steps()] if tool_cls else []
    done = [s for s in data["steps"] if s["status"] == "done"]
    live = [f for f in data["findings"] if f.get("status") != "Superseded"]
    sev = {k: sum(1 for f in live if f["severity"] == k) for k in ("high", "medium", "low", "info")}
    waiting = next((s["step_id"] for s in data["steps"] if s["status"] == "waiting"), None)
    return {"status": run["status"], "steps_total": len(plan), "steps_done": len(done),
            "last_done": done[-1]["step_id"] if done else None, "waiting_at": waiting,
            "signoff_by": getattr(tool_cls, "signoff_by", "") if tool_cls else "",
            "findings_total": len(live), "findings_by_severity": sev, "plan": plan}


# ---- figure check --------------------------------------------------------------------------

def check(reply: str, data: dict, fx: dict) -> list[str]:
    return sorted(unsupported_figures(reply, data, fx))


def verified_reply(draft: Callable[[bool], str], data: dict, fx: dict) -> dict:
    """draft(strict) -> text. One retry on an unsupported figure, then FALLBACK."""
    text = draft(False)
    bad = check(text, data, fx)
    if not bad:
        return {"reply": text, "verified": True, "unsupported_figures": [], "retried": False, "fallback": False}
    first_bad = bad
    text = draft(True)
    bad = check(text, data, fx)
    if not bad:
        return {"reply": text, "verified": True, "unsupported_figures": [], "retried": True, "fallback": False}
    return {"reply": FALLBACK, "verified": False, "unsupported_figures": sorted(set(first_bad) | set(bad)),
            "retried": True, "fallback": True}


# ---- resolution ----------------------------------------------------------------------------

def find_finding(data: dict, ref: str) -> dict:
    from engine.runner import RunError
    r = ref.strip().strip(".?!'\"`").lower()
    fs = data["findings"]
    hit = [f for f in fs if f["id"].lower() == r]
    if not hit and r:
        hit = [f for f in fs if r in f["title"].lower()]
    if len(hit) == 1:
        return hit[0]
    if not hit:
        raise RunError(f"unknown finding {ref.strip()!r}; this run has {', '.join(f['id'] for f in fs) or 'no findings'}")
    raise RunError(f"finding {ref.strip()!r} is ambiguous: {', '.join(f['id'] for f in hit)}")


def resolve_step(plan: list[dict], ref: str) -> tuple[int, dict]:
    """A step by id, so-<id>, title (exact, then prefix), or 1-based number. RunError if unknown or ambiguous."""
    from engine.runner import RunError
    r = ref.strip().strip(".?!'\"`").lower()
    if r.startswith("so-"):
        r = r[3:]
    for i, s in enumerate(plan):
        if s["id"].lower() == r:
            return i, s
    exact = [(i, s) for i, s in enumerate(plan) if s["title"].lower() == r]
    pref = exact or [(i, s) for i, s in enumerate(plan) if r and s["title"].lower().startswith(r)]
    if len(pref) == 1:
        return pref[0]
    if len(pref) > 1:
        raise RunError(f"step {ref.strip()!r} is ambiguous: {', '.join(s['id'] for _, s in pref)}")
    if r.isdigit() and 1 <= int(r) <= len(plan):
        return int(r) - 1, plan[int(r) - 1]
    raise RunError(f"unknown step {ref.strip()!r}; steps are: {', '.join(s['id'] for s in plan)}")


# ---- deterministic answers (mock mode, and the code-composed parts in both modes) ------------

def _short(v: Any, limit: int = 160) -> str:
    s = v if isinstance(v, str) else json.dumps(v, default=str, ensure_ascii=False, sort_keys=True)
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0]   # whole tokens only, so a figure is never cut in half
    return cut + " ..."


def _scalars(prefix: str, v: Any, out: list):
    if isinstance(v, dict):
        for k in v:
            _scalars(f"{prefix}.{k}" if prefix else str(k), v[k], out)
    elif isinstance(v, list):
        for n, x in enumerate(v[:20]):
            _scalars(f"{prefix}[{n}]", x, out)
    else:
        out.append((prefix, v))


def explain_text(f: dict, fx: dict, data: dict) -> str:
    title = next((s["title"] for s in fx["plan"] if s["id"] == f["step_id"]), f["step_id"])
    detail = f["detail"] or "no further detail was recorded"
    return (f"Finding {f['id']} ({f['severity']}, {f['status']}) was raised by step {f['step_id']} ({title}): "
            f"{f['title']}. Evidence recorded with it: {detail}")


def summary_text(fx: dict, data: dict) -> str:
    run = data["run"]
    sev = ", ".join(f"{n} {k}" for k, n in fx["findings_by_severity"].items() if n) or "none"
    parts = [f"Run {run['id']} ({run['tool_id']}) is {fx['status']}.",
             f"Steps done: {fx['steps_done']} of {fx['steps_total']}" + (f", last {fx['last_done']}." if fx["last_done"] else ".")]
    if fx["waiting_at"]:
        parts.append(f"Waiting for sign-off at {fx['waiting_at']} by {fx['signoff_by']}.")
    parts.append(f"Findings: {fx['findings_total']} ({sev}).")
    current = [f for f in data["findings"] if f.get("status") != "Superseded"]
    if current:
        parts.append("Ask 'explain finding " + current[0]["id"] + "' or 're-run from step <id>'.")
    else:
        parts.append("Ask 're-run from step <id>' to recompute from a step.")
    return " ".join(parts)


def lookup_text(question: str, fx: dict, data: dict) -> str:
    q = question.lower()
    results = {s["step_id"]: s for s in data["steps"]}
    for s in fx["plan"]:                         # a named step: its status and output
        if re.search(rf"\b{re.escape(s['id'].lower())}\b", q) or s["title"].lower() in q:
            row = results.get(s["id"])
            if not row:
                return f"Step {s['id']} ({s['title']}) has not run yet in this run."
            return f"Step {s['id']} ({s['title']}) is {row['status']}. Output: {_short(row['result'], 400)}"
    words = {w for w in re.findall(r"[a-z][a-z_]{2,}", q) if w not in _STOP}
    if words & _SUMMARY or not words:
        return summary_text(fx, data)
    hits = []
    for s in data["steps"]:                       # a named figure: matching keys in step results, in step order
        found: list = []
        _scalars("", s["result"], found)
        for path, val in found:
            key = re.sub(r"\[\d+\]", "", path.split(".")[-1]).lower()
            if len(key) < 3:
                continue
            parts = set(key.split("_"))
            if key in words or key.replace("_", " ") in q or (len(parts) > 1 and parts <= words):
                hits.append(f"{s['step_id']}.{path} = {_short(val)}" if path else f"{s['step_id']} = {_short(val)}")
    if hits:
        more = f" (and {len(hits) - 6} more)" if len(hits) > 6 else ""
        return "From this run's data: " + "; ".join(hits[:6]) + more + "."
    return summary_text(fx, data)


# ---- live drafting -------------------------------------------------------------------------

def _live(engine, data: dict, fx: dict, question: str, focus: Any = None) -> Callable[[bool], str]:
    from models.llm import CURRENT_TOOL
    dept = getattr(engine.tools.get(data["run"]["tool_id"]), "department", "")
    ctx = {"question": question, "facts": fx, "run": data["run"], "steps": data["steps"],
           "findings": data["findings"], "events": data["events"][-200:]}
    if focus is not None:
        ctx["focus"] = focus

    def draft(strict: bool) -> str:
        tok = CURRENT_TOOL.set(data["run"]["tool_id"])
        try:
            return engine.llm.complete("run_chat_strict" if strict else "run_chat",
                                       {"instruction": STRICT if strict else INSTRUCTION, **ctx}, dept)
        finally:
            CURRENT_TOOL.reset(tok)
    return draft


def _mode(engine) -> str:
    return getattr(engine.llm, "mode", "mock")


# ---- entry point ---------------------------------------------------------------------------

def chat(engine, run_id: str, text: str, action: str | None = None, step_id: str | None = None,
         finding_id: str | None = None) -> dict:
    """Answer one message. Emits chat.message (You), any run events, then chat.message (Coordinator).

    A structured `action` ('rerun' with step_id, 'explain' with finding_id) wins over the text; without
    it the text is parsed ('re-run from step X', 'explain finding Y'); anything else is a question."""
    from engine.runner import RunError
    _run_or_error(engine, run_id)
    question = (text or "").strip()
    if action not in (None, "", "rerun", "explain"):
        raise RunError(f"bad action {action!r}: use 'rerun' or 'explain'")
    exp_ref = rer_ref = None
    if action == "explain":
        exp_ref = finding_id or (m.group("ref") if (m := _EXPLAIN.search(question)) else None)
        if not exp_ref:
            raise RunError("bad request: action 'explain' needs finding_id")
    elif action == "rerun":
        rer_ref = step_id or (m.group("ref") if (m := _RERUN.search(question)) else None)
        if not rer_ref:
            raise RunError("bad request: action 'rerun' needs step_id")
    else:
        m_exp, m_rer = _EXPLAIN.search(question), _RERUN.search(question)
        exp_ref = m_exp.group("ref") if m_exp else None
        rer_ref = m_rer.group("ref") if (m_rer and not m_exp) else None
    m_exp, m_rer = exp_ref is not None, rer_ref is not None
    # resolve before any event, so a bad reference leaves the run's event log untouched
    data = run_data(engine, run_id)
    fx = facts(engine, data)
    extra: dict = {}
    if m_exp:
        f = find_finding(data, exp_ref)
        extra["finding"] = f
    elif m_rer:
        _, step = resolve_step(fx["plan"], rer_ref)
        extra["step_id"] = step["id"]
    engine.store.add_event(run_id, "chat.message", {"actor": "You", "text": text})

    if m_exp:
        intent = "explain_finding"
        f = extra["finding"]
        if _mode(engine) == "live":
            out = verified_reply(_live(engine, data, fx, question, focus={"finding": f}), data, fx)
        else:
            out = verified_reply(lambda strict: explain_text(f, fx, data), data, fx)
    elif m_rer:
        intent = "rerun_from"
        run = engine.rerun_from(run_id, extra["step_id"])
        data = run_data(engine, run_id)
        fx = facts(engine, data)
        info = run.get("rerun", {})
        kept = ", ".join(info.get("kept", [])) or "none"
        text_out = (f"Re-ran from step {extra['step_id']}: kept {kept}; recomputed "
                    f"{', '.join(info.get('recomputed', [])) or 'none'}. " + summary_text(fx, data))
        out = verified_reply(lambda strict: text_out, data, fx)
        extra["run"] = {k: run[k] for k in ("id", "tool_id", "status", "next_step")}
        extra["rerun"] = info
    else:
        intent = "question"
        if _mode(engine) == "live":
            out = verified_reply(_live(engine, data, fx, question), data, fx)
        else:
            out = verified_reply(lambda strict: lookup_text(question, fx, data), data, fx)

    refs = [] if out["fallback"] else refs_for(out["reply"], fx, data, extra)
    engine.store.add_event(run_id, "chat.message", {"actor": ACTOR, "text": out["reply"], "refs": refs,
                                                    "intent": intent, "verified": out["verified"],
                                                    "unsupported_figures": out["unsupported_figures"],
                                                    "retried": out["retried"], "fallback": out["fallback"]})
    return {"ok": True, "intent": intent, "actor": ACTOR, **out, "refs": refs, **extra}


def refs_for(reply: str, fx: dict, data: dict, extra: dict) -> list[dict]:
    """{type: step|finding, id, label} for each step and finding the reply cites, in order of first mention.
    A finding is cited by its id (f3); a step by 'step <id>', '<id>.' / '<id> =' (lookup lines), its title,
    or (ids of 3+ characters) its bare id. The explained finding / re-run step are always included."""
    titles = {s["id"]: s["title"] for s in fx["plan"]}
    out: list[tuple[int, dict]] = []
    seen: set[tuple[str, str]] = set()

    def add(pos, typ, id_, label):
        if (typ, id_) not in seen and pos >= 0:
            seen.add((typ, id_))
            out.append((pos, {"type": typ, "id": id_, "label": label}))
    if extra.get("finding"):
        add(0, "finding", extra["finding"]["id"], extra["finding"]["title"])
    if extra.get("step_id"):
        add(0, "step", extra["step_id"], titles.get(extra["step_id"], extra["step_id"]))
    for f in data["findings"]:
        m = re.search(rf"(?<![\w-]){re.escape(f['id'])}(?![\w-])", reply)
        if m:
            add(m.start(), "finding", f["id"], f["title"])
    for sid, title in titles.items():
        e = re.escape(sid)
        pats = [rf"\bstep {e}\b", rf"(?<![\w.]){e}(?=\.\w|\s=)", re.escape(title)]
        if len(sid) >= 3:
            pats.append(rf"(?<![\w-]){e}(?![\w-])")
        hits = [m.start() for p in pats if (m := re.search(p, reply))]
        if hits:
            add(min(hits), "step", sid, title)
    return [r for _, r in sorted(out, key=lambda x: x[0])]


# ---- re-run preparation (Engine.rerun_from calls this under the run lock) -------------------

def prepare_rerun(engine, run_id: str, step_ref: str) -> dict:
    """Keep steps before the target, drop the target and later step rows and their sign-offs, mark findings
    raised by the dropped steps Superseded (kept for the audit trail), set the run to resume at the target."""
    from engine.runner import RunError
    run = _run_or_error(engine, run_id)
    if run["status"] in ("queued", "running"):
        raise RunError(f"run is {run['status']}; re-run from a step once it has stopped")
    tool_cls = engine.tools[run["tool_id"]]
    plan = [{"id": s.id, "title": s.title, "kind": s.kind} for s in tool_cls().steps()]
    i, step = resolve_step(plan, step_ref)
    if i > run["next_step"]:
        raise RunError(f"step {step['id']} has not run yet in this run (the run stopped at step {plan[min(run['next_step'], len(plan) - 1)]['id']})")
    rows = engine.store.steps(run_id)
    kept = [r["step_id"] for r in rows if r["idx"] < i]
    dropped = [r["step_id"] for r in rows if r["idx"] >= i]
    withdrawn = [s["step_id"] for s in engine.store.signoffs(run_id) if s["step_id"] in dropped and s["answer"] is None]
    superseded = [f["id"] for f in engine.store.findings(run_id) if f["step_id"] in dropped and f["status"] != "Superseded"]
    engine.store.clear_steps_from(run_id, i, dropped)
    for fid in superseded:
        engine.store.set_finding_status(run_id, fid, "Superseded")
        engine.store.add_event(run_id, "finding.updated", {"finding_id": fid, "status": "Superseded"})
    info = {"from_step": step["id"], "from_index": i, "kept": kept,
            "recomputed": [s["id"] for s in plan[i:]], "superseded_findings": superseded,
            "withdrawn_signoffs": withdrawn, "previous_status": run["status"]}
    engine.store.add_event(run_id, "run.rerun", info)
    engine.store.add_event(run_id, "agent.message", {"actor": ACTOR,
                           "text": f"Re-running from step {step['id']}; earlier steps are kept."})
    engine.store.set_run(run_id, status="running", next_step=i)
    return info
