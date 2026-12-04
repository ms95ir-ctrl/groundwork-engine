"""Crew: A1 Coordinator routing and A3 Coordinator -> department -> tool handover.

A1  route(engine, text) picks one catalogued tool for a plain request, says why in one sentence and
    stores the pick as a route (routes table). Confirming is POST /api/runs {route_id}; picking by hand
    (POST /api/runs {tool_id}) still works. Live: one model call over the catalog summary. Mock (or the
    cap / no key): a deterministic canned pick by word overlap; below the threshold tool_id is None.
A3  handover(engine, run_id, run, tool_cls, steps) emits, at run start only:
      agent.handover {from: "coordinator",       to: "department:<id>",   text}
      agent.handover {from: "department:<id>",   to: "step:<first step>", text}
    Live: each text is one model message (department system prompt from engine/departments.py, or a
    one-line fallback built from the catalog). Mock: canned text, no model call.
Rule 2 (a model never produces a figure or date): every model text is checked with
lib.common.unsupported_figures against the data it was given; a text with an unsupported figure is
replaced by the canned text. Model failures never fail the run: the canned text is used instead.
"""
from __future__ import annotations

import json
import re
import uuid
from functools import lru_cache
from pathlib import Path

import yaml

from lib.common import unsupported_figures
from models.llm import CURRENT_TOOL

ROOT = Path(__file__).resolve().parent.parent
CREW_TOOL_ID = "coordinator"  # cost-log tool_id for routing calls (no tool is chosen yet); never a catalog id
MIN_SCORE = 2  # canned pick: shared content words needed for a match
STOP = frozenset("""a an and are as at be by for from has have in into is it its of on or our please
should that the their them then these this those to was we were what when which with you your can could
would need needs want wants make made check do does done get got give just like one some""".split())

COORDINATOR_SYSTEM = (
    "You are the Coordinator of a construction project team's engine. Each request goes to exactly one "
    "catalogued tool, run by one department, and a named person signs off. Code calculates, the agent "
    "drafts, a person signs off; never produce a figure or a date.")

ROUTE_TASK = (
    "Pick the ONE catalogued tool that fits the user's request, or none if no tool fits. Reply with JSON "
    'only, no code fence: {"tool_id": "<an id from tools, or null>", "reason": "<one sentence, no numbers '
    'or dates>"}.')

HANDOVER_TASK = ("Write one or two plain sentences handing this request to the {to}. Say what it should "
                 "do and who signs off. No numbers or dates. Nothing has run yet: do not sign off, confirm, approve "
                 "or report a result, and name no other tool.")

# department -> first step: the coordinator has already handed over; this message must add to it, not repeat it
DEPT_HANDOVER_TASK = ("The coordinator has already handed this request to your department; do not repeat or "
                      "paraphrase that message, and do not restate the request. Write one or two plain sentences, "
                      "addressed to the tool's first step, that say: which tool runs and which step starts, what "
                      "that step will check (from the tool's purpose and the step title), and who signs off. "
                      "No numbers or dates. No step has run yet: nothing has been read, checked, found or decided. "
                      "Do not write a sign-off, a confirmation, an approval or a result, and no draft for anyone to "
                      "sign; the person named signs off later, after the steps. Name only this tool. At most two "
                      "sentences.")
RETRY_TASK = ("Your previous draft was rejected: {reason}. Write it again, fixing that. At most two sentences, "
              "no sign-off or result, no numbers or dates, and name only the tool {tool_id}.")
MAX_SENTENCES = 2
# a handover claims a sign-off, approval, confirmation or a result (nothing has run yet). Saying that a named person
# WILL sign off later ("the Planner signs off", "to be signed off by ...") is allowed and not matched here.
CLAIM_PATTERNS = [
    r"\bI,? (?:hereby )?(?:confirm|certify|approve|acknowledge|declare|attest)\b",
    r"\bI,? the undersigned\b", r"\bthe undersigned\b", r"\bhereby\b",
    r"\bsign[- ]?off\s*(?::|confirmation\b|draft\b|statement\b)", r"\bdraft for (?:the )?\w*\s*sign[- ]?off\b",
    r"\bdraft for sign\b", r"\bplease (?:review and )?sign\b", r"\bsign (?:off )?(?:below|here)\b",
    r"\bby signing\b", r"\bsignature\s*:", r"\bsigned,", r"\bsigned off\b(?! by)",
    r"\b(?:has|have|is|are|was|were|been) (?:been )?(?:approved|confirmed|verified|validated|accepted|certified)\b",
    r"\bapproved\b", r"\bfree (?:of|from)\b",
    r"\bno (?:issues?|problems?|errors?|defects?|findings?|concerns?|gaps?)\b",
    r"\b(?:all|every) checks? (?:passed|pass)\b", r"\b(?:passed|failed) (?:all|every|the)\b",
    r"\b(?:has|have) been (?:accurately )?(?:gathered|checked|reviewed|completed|collected|matched)\b",
    r"\bI (?:have )?(?:conducted|reviewed|checked|completed)\b",
]
# a handover puts the sign-off on this (first) step or now; sign-off only happens at the end of the run
# (C&C review of d3582c5: planner-v2 "The Planner signs off on this step", meeting-room-v2 "The Director will sign
# off on this step"). Naming who signs off at the end of the run is allowed and not matched here.
SIGNOFF_TIMING_PATTERNS = [
    r"\bsign(?:s|ed|ing)?[- ]?off\b[^.;!?]{0,30}?\b(?:on|for|at|in|after|with|during) (?:this|the first|the current|that|each|every) step\b",
    r"\bsign(?:s|ed|ing)?[- ]?off (?:now|right now|immediately|straight away|at once|here and now)\b",
    r"\b(?:now|immediately) sign(?:s|ed)?[- ]?off\b",
    r"\bsign[- ]?off (?:is|happens|takes place|comes|is due) (?:now|here|first|immediately|on this step|at this step)\b",
]
REPEAT_OVERLAP = 0.6  # share of the coordinator's content words a department message may reuse before it counts as a repeat


# ---- catalog ------------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _catalog(root: str = str(ROOT)) -> tuple[dict, ...]:
    out = []
    for f in sorted(Path(root, "catalog").glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        purpose = d.get("purpose") or d.get("summary") or d.get("line") or ""
        out.append({"id": d["id"], "name": d.get("name") or d.get("title") or d["id"],
                    "department": d["department"], "signoff_by": str(d.get("signoff_by", "")),
                    "purpose": " ".join(str(purpose).split())})
    return tuple(out)


def catalog() -> list[dict]:
    return [dict(t) for t in _catalog()]


def catalog_entry(tool_id: str) -> dict | None:
    return next((t for t in catalog() if t["id"] == tool_id), None)


def dept_name(dept: str) -> str:
    from engine.runner import DEPT_NAMES
    return DEPT_NAMES.get(dept, dept)


def department_system_prompt(dept: str) -> tuple[str, str]:
    """(prompt, source). Programme's loader (config/departments/<dept>.md), else a catalog fallback."""
    try:
        from engine.departments import load_departments
        d = load_departments().get(dept)
        if d and d.system_prompt.strip():
            return d.system_prompt, "config"
    except (OSError, ValueError):
        pass
    tools = [t for t in catalog() if t["department"] == dept]
    lines = "; ".join(f"{t['id']} ({t['name']}, signed off by {t['signoff_by']})" for t in tools) or "none"
    return (f"You are the {dept_name(dept)} department agent for a construction project team. "
            f"Your tools: {lines}. Code calculates, you draft, a person signs off; never produce a figure "
            f"or a date."), "fallback"


# ---- helpers ------------------------------------------------------------------------------

def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in STOP}


def _stem(w: str) -> str:
    for suf in ("ings", "ing", "ies", "es", "s", "ed"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def _stems(text: str) -> set[str]:
    return {_stem(w) for w in _words(text)}


def _is_mock_text(text: str) -> bool:
    return text.startswith("[mock draft")


def _first_sentence(text: str) -> str:
    text = " ".join(str(text).split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text).strip()


def _figure_safe(text: str, *sources) -> bool:
    return not unsupported_figures(text, *sources)


# ---- A1 routing ---------------------------------------------------------------------------

def canned_pick(text: str) -> tuple[str | None, list[str]]:
    want = _stems(text)
    best, best_score, best_shared = None, 0, []
    for t in catalog():
        have = _stems(f"{t['id'].split('.', 1)[1].replace('-', ' ')} {t['name']} {t['purpose']}")
        shared = want & have
        if len(shared) > best_score:
            words = [w for w in dict.fromkeys(re.findall(r"[a-z]+", text.lower())) if _stem(w) in shared and w not in STOP]
            best, best_score, best_shared = t["id"], len(shared), words
    if best_score < MIN_SCORE:
        return None, best_shared
    return best, best_shared


def canned_reason(tool_id: str | None, shared: list[str]) -> str:
    if tool_id is None:
        return "No catalogued tool fits this request, so nothing will run; pick a tool by hand if you meant one."
    t = catalog_entry(tool_id)
    why = f"the request mentions {', '.join(shared[:4])}, which is what it covers" if shared else "it is the closest catalogued tool"
    return f"{t['name']} in {dept_name(t['department'])} fits best: {why}; {t['signoff_by']} signs off."


def _parse_route(raw: str) -> tuple[str | None, str] | None:
    s = raw.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    m = re.search(r"\{.*\}", s, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    if not isinstance(d, dict):
        return None
    tid = d.get("tool_id")
    tid = tid if isinstance(tid, str) and tid.strip() and tid.strip().lower() != "null" else None
    return (tid.strip() if tid else None), str(d.get("reason") or "")


def route(engine, text: str) -> dict:
    """Pick a tool for a plain request; store and return {route_id, tool_id, department, reason}."""
    text = " ".join(str(text).split())
    if not text:
        raise ValueError("text is required")
    ids = {t["id"] for t in catalog() if t["id"] in engine.tools}
    pick, shared = canned_pick(text)
    pick = pick if pick in ids else None
    tool_id, reason, source = pick, canned_reason(pick, shared), "canned"
    if engine.llm.mode == "live":
        tools = [{k: t[k] for k in ("id", "name", "department", "purpose", "signoff_by")}
                 for t in catalog() if t["id"] in ids]
        data = {"request": text, "tools": tools}
        tok = CURRENT_TOOL.set(CREW_TOOL_ID)
        try:
            raw = engine.llm.complete("coordinator.route", data, "coordinator",
                                      system=f"{COORDINATOR_SYSTEM}\n\n{ROUTE_TASK}")
        except Exception:  # noqa: BLE001  the cost log keeps the error class; routing falls back
            raw = ""
        finally:
            CURRENT_TOOL.reset(tok)
        parsed = None if (not raw or _is_mock_text(raw)) else _parse_route(raw)
        if parsed is not None:
            m_tool, m_reason = parsed
            m_tool = m_tool if m_tool in ids else None
            tool_id, source = m_tool, "model"
            m_reason = _first_sentence(m_reason)
            entry = catalog_entry(m_tool) if m_tool else None
            if m_reason and _figure_safe(m_reason, text, entry or ""):
                reason = m_reason
            else:  # rule 2: a model reason with an invented figure (or no reason) is replaced
                have = _stems(json.dumps(entry or {}))
                reason = canned_reason(m_tool, [w for w in dict.fromkeys(re.findall(r"[a-z]+", text.lower()))
                                                if _stem(w) in have and w not in STOP and len(w) > 2])
                source = "model+canned-reason"
    route_id = "rt-" + uuid.uuid4().hex[:12]
    dept = catalog_entry(tool_id)["department"] if tool_id else None
    engine.store.save_route(route_id, text, tool_id, dept, reason, source)
    return {"route_id": route_id, "tool_id": tool_id, "department": dept, "reason": reason}


# ---- A3 handover --------------------------------------------------------------------------

def _canned_coordinator_text(run, tool_cls, route_row) -> str:
    if route_row and route_row.get("reason"):
        return f"Over to {dept_name(tool_cls.department)}: {route_row['reason']}"
    return f"Request received. Handing to {dept_name(tool_cls.department)} for {run['tool_id']}."


def _purpose_clause(purpose: str) -> str:
    """First clause of the catalog purpose, lower-cased start, no figures (rule 2: canned text quotes no numbers)."""
    s = re.split(r"(?<=[.;])\s", (purpose or "").strip())[0].rstrip(".;")
    if not s or re.search(r"\d", s):
        return ""
    return s[0].lower() + s[1:]


def _canned_department_text(run, tool_cls, steps, purpose: str = "") -> str:
    first = steps[0].title if steps else "the first step"
    what = _purpose_clause(purpose)
    checks = f" The tool's job: {what}." if what else ""
    return (f"{dept_name(tool_cls.department)} takes {run['tool_id']}: starting with {first}.{checks} "
            f"{tool_cls.signoff_by} signs off.")


def _content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", (text or "").lower()) if len(w) > 3}


def repeats(text: str, earlier: str, shared: str = "") -> bool:
    """True if text repeats the earlier message: contains it, or reuses most of its content words.
    Words in `shared` (the tool's name, catalog description and purpose, its department and signer) are left out
    of the overlap test: both messages may name them without that counting as a repeat."""
    a, b = " ".join(text.lower().split()), " ".join(earlier.lower().split())
    if b and b.rstrip(".") in a:
        return True
    eb = _content_words(earlier) - _content_words(shared)
    return bool(eb) and len(eb & _content_words(text)) / len(eb) >= REPEAT_OVERLAP


def _live_draft(engine, prompt_name, data, dept, system, tool_id) -> tuple[str | None, str | None]:
    """(draft, problem): the model's text, or None with why there is none."""
    tok = CURRENT_TOOL.set(tool_id)  # the handover is part of this tool's run
    try:
        raw = engine.llm.complete(prompt_name, data, dept, system=system)
    except Exception as e:  # noqa: BLE001
        return None, f"model error: {type(e).__name__}"
    finally:
        CURRENT_TOOL.reset(tok)
    if not raw or _is_mock_text(raw):
        return None, "no live text (mock fallback)"
    return " ".join(str(raw).split()), None


def sentences(text: str) -> list[str]:
    """Sentences of a handover text: split after . ! ? (or a line break / list marker), empty pieces dropped."""
    parts = re.split(r"(?<=[.!?])\s+|\n+|\s+-{3,}\s+|\s+(?=\*\*[^*]+\*\*:?)", (text or "").strip())
    return [s for s in (x.strip() for x in parts) if re.search(r"[A-Za-z]", s)]


def claims_result(text: str) -> str | None:
    for pat in CLAIM_PATTERNS:
        m = re.search(pat, text or "", flags=re.I)
        if m:
            return m.group(0)
    return None


def signoff_timing(text: str) -> str | None:
    """The phrase that puts the sign-off on this step or now (None if none); sign-off is at the end of the run."""
    for pat in SIGNOFF_TIMING_PATTERNS:
        m = re.search(pat, text or "", flags=re.I)
        if m:
            return m.group(0)
    return None


def other_tool_named(text: str, tool_id: str) -> str | None:
    """A catalogued tool other than the routed one, named by id, slug or name (case-insensitive)."""
    low = (text or "").lower()
    own = (catalog_entry(tool_id) or {}).get("name", "").lower()
    for c in catalog():
        if c["id"] == tool_id:
            continue
        slug = c["id"].split(".", 1)[1]
        name = str(c.get("name", "")).strip().lower()
        if c["id"].lower() in low:
            return c["id"]
        if "-" in slug and re.search(rf"(?<![\w-]){re.escape(slug)}(?![\w-])", low):
            return slug
        if name and " " in name and name not in own and re.search(rf"\b{re.escape(name)}\b", low):
            return c.get("name")
    return None


def handover_problem(text: str, tool_id: str) -> str | None:
    """Why a handover text is not allowed (None if it is): a claimed sign-off or result, too long, another tool."""
    claim = claims_result(text)
    if claim:
        return f"claims a sign-off or result ({claim!r}); nothing has run yet"
    timing = signoff_timing(text)
    if timing:
        return f"puts the sign-off on this step or now ({timing!r}); sign-off happens at the end of the run"
    n = len(sentences(text))
    if n > MAX_SENTENCES:
        return f"{n} sentences; at most {MAX_SENTENCES}"
    other = other_tool_named(text, tool_id)
    if other:
        return f"names another tool ({other}); only {tool_id} runs"
    return None


def _live_text(engine, prompt_name, data, dept, system, canned, tool_id, check) -> tuple[str, dict | None]:
    """(text, note). check(draft) -> reason or None. A rejected draft gets ONE retry with the reason, then canned.
    note (None when the first draft passed) = {fallback, rejected, reason, retry_rejected, retry_reason, retried}."""
    draft, problem = _live_draft(engine, prompt_name, data, dept, system, tool_id)
    if draft is None:
        return canned, {"fallback": True, "reason": problem}
    why = check(draft)
    if why is None:
        return draft, None
    note = {"fallback": True, "rejected": draft, "reason": why, "retried": True}
    retry_system = f"{system}\n\n{RETRY_TASK.format(reason=why, tool_id=tool_id)}"
    draft2, problem2 = _live_draft(engine, prompt_name, {**data, "rejected_draft_reason": why}, dept, retry_system,
                                   tool_id)
    if draft2 is None:
        return canned, {**note, "retry_reason": problem2}
    why2 = check(draft2)
    if why2 is None:
        return draft2, {**note, "fallback": False}
    return canned, {**note, "retry_rejected": draft2, "retry_reason": why2}


def _emit_handover(engine, run_id, src, dst, text, note=None) -> None:
    """agent.handover keeps exactly {from, to, text} (the wire Studio reads); a rejected draft, its retry and the
    fallback flag go to the store's handover_notes record under the same seq."""
    ev = engine._ev(run_id, "agent.handover", **{"from": src, "to": dst, "text": text})
    if note:
        engine.store.save_handover_note(run_id, ev["seq"], src, dst, note.get("fallback", False), note.get("rejected"),
                                        note.get("reason"), retried=note.get("retried", False),
                                        retry_rejected=note.get("retry_rejected"), retry_reason=note.get("retry_reason"))


def handover(engine, run_id: str, run: dict, tool_cls, steps) -> None:
    """Emit the two agent.handover events {from, to, text} at the start of a fresh run."""
    dept = tool_cls.department
    route_row = engine.store.route_for_run(run_id)
    entry = catalog_entry(run["tool_id"]) or {"id": run["tool_id"], "name": getattr(tool_cls, "name", run["tool_id"]),
                                              "department": dept, "signoff_by": tool_cls.signoff_by, "purpose": ""}
    dept_node, first = f"department:{dept}", (f"step:{steps[0].id}" if steps else f"department:{dept}")
    engine._node(run_id, "coordinator", "running")
    c_text = _canned_coordinator_text(run, tool_cls, route_row)
    if engine.llm.mode == "live":
        data = {"request": (route_row or {}).get("text") or "", "route_reason": (route_row or {}).get("reason") or "",
                "tool": {k: entry.get(k, "") for k in ("id", "name", "purpose", "signoff_by")},
                "department": dept_name(dept)}
        def c_check(s):
            return "unsupported figure" if not _figure_safe(s, data) else handover_problem(s, run["tool_id"])
        c_text, c_note = _live_text(engine, "coordinator.handover", data, "coordinator",
                                    f"{COORDINATOR_SYSTEM}\n\n{HANDOVER_TASK.format(to=dept_name(dept) + ' department')}",
                                    c_text, run["tool_id"], c_check)
        _emit_handover(engine, run_id, "coordinator", dept_node, c_text, c_note)
    else:
        _emit_handover(engine, run_id, "coordinator", dept_node, c_text)
    engine._node(run_id, "coordinator", "done")
    d_text = _canned_department_text(run, tool_cls, steps, entry.get("purpose", ""))
    if engine.llm.mode == "live":
        prompt, _src = department_system_prompt(dept)
        # the coordinator's message is NOT sent (the model copied it in v1); the step list and purpose are
        data = {"route_reason": (route_row or {}).get("reason") or "",
                "tool": {k: entry.get(k, "") for k in ("id", "name", "purpose", "signoff_by")},
                "first_step": ({"id": steps[0].id, "kind": steps[0].kind, "title": steps[0].title} if steps else None),
                "steps": [{"id": s.id, "kind": s.kind, "title": s.title} for s in steps]}
        # both messages may name the tool, what it does, its department and who signs off
        shared = " ".join([str(entry.get(k, "")) for k in ("name", "purpose", "summary", "line", "description",
                                                            "signoff_by")] + [dept_name(dept), tool_cls.signoff_by])

        def d_check(s):
            if not _figure_safe(s, data):
                return "unsupported figure"
            if repeats(s, c_text, shared):
                return "repeats the coordinator"
            if re.search(r"\d", s):  # rule 2: no numbers or dates here at all
                return "contains a digit"
            return handover_problem(s, run["tool_id"])
        d_text, d_note = _live_text(engine, f"{dept}.handover", data, dept, f"{prompt}\n\n{DEPT_HANDOVER_TASK}",
                                    d_text, run["tool_id"], d_check)
        _emit_handover(engine, run_id, dept_node, first, d_text, d_note)
    else:
        _emit_handover(engine, run_id, dept_node, first, d_text)
