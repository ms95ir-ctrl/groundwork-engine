"""R4: the project manager turns a prompt into a plan: which agents, which tools, in what order, and what each tool
hands to the next.

  make_plan(engine, project_id, prompt, pm_id=None, agents=None) -> plan (stored; get_plan(engine, id) reads it back)

Code builds the plan; no model is needed (demo mode). How the request is read, in this order:
  1. Bundles: requests that need several tools working together (a delay claim needs the slip from the programme
     and the notices on file; a payment application needs the change register and the measured quantities;
     a dashboard needs the tools that measure the project's objectives, plus the one the PM always looks at).
  2. Tool phrases: words an engineer uses for one tool's job ("long lead", "open actions", "handover pack").
  3. Department words: a general word ("the programme", "the contracts") with no tool of that department named
     picks that department's first tool for the job.
Order follows the hand-offs (HANDOFFS): a tool runs after every planned tool that feeds it; ties go in the order
work flows on a project (ORDER). At most MAX_TOOLS tools; the rest are named in left_out with the reason.
Live mode: one model call may choose the tools instead (ids checked against the catalog); code still orders them,
adds the hand-offs and writes every word shown. Any failure falls back to the code plan.
"""
from __future__ import annotations

import json
import re
import time
import uuid

from engine import projects, team
from engine.coordinator import _is_mock_text, catalog_entry
from models.llm import CURRENT_TOOL

MAX_TOOLS = 6
PLAN_TOOL_ID = "pm"  # cost-log tool_id for the planning call

# the order work flows on a project: records from site, then the programme, buying, contract, money, the paper trail
ORDER = (
    "site-gate.daily-site-report", "site-gate.labour-and-plant-records", "site-gate.weekly-progress-report",
    "planner.programme-quality-check", "planner.monthly-update-review", "planner.three-week-look-ahead",
    "buyer.procurement-schedule", "buyer.quote-levelling", "buyer.po-invoice-matching",
    "contracts.change-register", "contracts.notice-deadline-tracking", "contracts.delay-claim-build-up",
    "qs-office.quantity-reconciliation", "qs-office.monthly-valuation-check", "qs-office.budget-against-forecast",
    "meeting-room.minutes-action-tracker", "meeting-room.decision-trail", "meeting-room.handover-pack",
)

# (from tool, to tool, what passes): an engineer's account of why the second tool wants the first one's result
HANDOFFS = (
    ("site-gate.daily-site-report", "site-gate.labour-and-plant-records", "the day's headcount from the site notes"),
    ("site-gate.labour-and-plant-records", "site-gate.weekly-progress-report", "the week's labour and plant hours"),
    ("site-gate.labour-and-plant-records", "contracts.delay-claim-build-up",
     "plant and labour on site on the event days, the evidence for standing time"),
    ("site-gate.weekly-progress-report", "planner.monthly-update-review",
     "what the site recorded, to test the progress reported in the update"),
    ("site-gate.weekly-progress-report", "qs-office.quantity-reconciliation", "the quantities installed on site"),
    ("planner.programme-quality-check", "planner.monthly-update-review",
     "the programme's logic, checked first, so the update is read against a programme that holds together"),
    ("planner.programme-quality-check", "planner.three-week-look-ahead",
     "open ends and missing links, so the look-ahead does not rely on broken logic"),
    ("planner.monthly-update-review", "planner.three-week-look-ahead", "this month's forecast dates"),
    ("planner.monthly-update-review", "contracts.delay-claim-build-up",
     "how far the delayed activities have moved, and whether completion moves with them"),
    ("planner.three-week-look-ahead", "buyer.procurement-schedule", "the dates material is needed on site"),
    ("buyer.procurement-schedule", "buyer.quote-levelling", "which package has to be awarded first, and by when"),
    ("buyer.po-invoice-matching", "qs-office.budget-against-forecast", "the cost invoiced to date"),
    ("contracts.change-register", "qs-office.monthly-valuation-check",
     "the instructed changes, so each variation claimed has an instruction behind it"),
    ("contracts.change-register", "qs-office.budget-against-forecast", "the change exposure not yet in the forecast"),
    ("contracts.change-register", "meeting-room.decision-trail", "the disputed change whose decision is traced"),
    ("contracts.notice-deadline-tracking", "contracts.delay-claim-build-up",
     "which hindrance events have a notice on file; time without a notice is hard to claim"),
    ("qs-office.quantity-reconciliation", "qs-office.monthly-valuation-check",
     "the measured quantities each claimed line is checked against"),
    ("qs-office.monthly-valuation-check", "qs-office.budget-against-forecast", "the value certified to date"),
    ("meeting-room.minutes-action-tracker", "meeting-room.decision-trail", "the decisions and actions in the minutes"),
    ("meeting-room.minutes-action-tracker", "meeting-room.handover-pack", "the actions still open, to be handed over"),
    ("meeting-room.decision-trail", "meeting-room.handover-pack", "the decisions on record"),
)

MU, QC, LA = "planner.monthly-update-review", "planner.programme-quality-check", "planner.three-week-look-ahead"
VAL, QTY, BUD = "qs-office.monthly-valuation-check", "qs-office.quantity-reconciliation", "qs-office.budget-against-forecast"
DAY, LAB, WEEK = "site-gate.daily-site-report", "site-gate.labour-and-plant-records", "site-gate.weekly-progress-report"
PROC, QUOTE, PO = "buyer.procurement-schedule", "buyer.quote-levelling", "buyer.po-invoice-matching"
CHG, NOTICE, CLAIM = "contracts.change-register", "contracts.notice-deadline-tracking", "contracts.delay-claim-build-up"
MIN, DEC, HAND = "meeting-room.minutes-action-tracker", "meeting-room.decision-trail", "meeting-room.handover-pack"

DASHBOARD = "dashboard"
# (pattern, tools, why) ; tools == DASHBOARD means: the tools that measure the project's objectives + the PM's concern
BUNDLES = (
    (r"\bdashboard\b|\boverview\b|\bstatus\b|\bhealth ?check\b|\bwhere (the project|we|it) stands?\b"
     r"|\bhow (is|are) (the project|we|things|it) (doing|going)\b|\bobjectives?\b|\bon track\b",
     DASHBOARD, "measures one of the project's objectives"),
    (r"\bclaims?\b|\bextension of time\b|\beot\b|\bprolongation\b|\bcompensation\b",
     (MU, NOTICE, CLAIM), "a delay claim needs the slip from the programme and a notice on file"),
    (r"\bpayment applications?\b|\binterim payment\b|\bcertif(y|ied|ication|icate)\b",
     (CHG, QTY, VAL), "a payment application is checked against the instructed changes and the measured quantities"),
    (r"\b(this|last|the) week on site\b|\bweek on site\b",
     (LAB, WEEK), "a week on site is its labour and plant register and its progress report"),
)

TOOL_PHRASES = {
    QC: (r"\bholds? together\b", r"\blogic\b", r"\bopen ends?\b", r"\bdcma\b", r"\b(programme|schedule) quality\b",
         r"\b(review|check|audit) (this|the|our|their)? ?(programme|schedule|baseline)\b"),
    MU: (r"\bmonthly update\b", r"\b(programme|schedule) update\b", r"\bslip(s|ped|page)?\b", r"\bdelay(s|ed)?\b",
         r"\blate\b", r"\bbehind\b", r"\bcritical path\b", r"\bcompletion date\b", r"\bon time\b"),
    LA: (r"\blook ?ahead\b", r"\bnext (three|3|two|2|few) weeks\b", r"\bshort term\b", r"\bcrews?\b",
         r"\bwork plan\b"),
    VAL: (r"\bvaluation\b", r"\bpayment\b", r"\babschlag"),
    QTY: (r"\bquantit(y|ies)\b", r"\bmeasured\b", r"\bmeasurement\b", r"\bremeasure", r"\bboq\b"),
    BUD: (r"\bbudget\b", r"\bcosts?\b", r"\boverrun\b", r"\bcontingency\b", r"\bmargin\b", r"\bmoney\b"),
    DAY: (r"\bdaily\b", r"\btoday\b", r"\bsite diary\b", r"\bforem[ae]n\b", r"\btagesbericht\b", r"\bweather\b"),
    LAB: (r"\blabou?r\b", r"\bplant\b", r"\bheadcount\b", r"\bmanpower\b", r"\bworkforce\b"),
    WEEK: (r"\bweekly (report|progress)\b", r"\bthis week\b", r"\bphotos?\b", r"\bwochenbericht\b"),
    PROC: (r"\bprocurement\b", r"\blong ?leads?\b", r"\blead times?\b", r"\b(order|ordered|ordering) (now|in time|dates?)\b",
           r"\bmust we order\b", r"\bwhat (do|must|should) we order\b"),
    QUOTE: (r"\bquotes?\b", r"\bquotations?\b", r"\bbids?\b", r"\btenders?\b", r"\blevel(l)?ing\b", r"\baward\b"),
    PO: (r"\binvoices?\b", r"\bpurchase orders?\b", r"\bdelivery notes?\b", r"\bthree way\b", r"\bover ?bill"),
    CHG: (r"\bchanges?\b", r"\bvariations?\b", r"\binstructions?\b", r"\bnachtr"),
    NOTICE: (r"\bnotices?\b", r"\bnotif(y|ied|ication)\b", r"\bdeadlines?\b", r"\bhindrances?\b", r"\bbehinderung",
             r"\btime bars?\b"),
    CLAIM: (r"\bdelay claims?\b", r"\bstanding (time|plant)\b"),
    MIN: (r"(?<!\d )\bminutes\b", r"\bactions?\b", r"\bmeetings?\b", r"\bfollow up\b", r"\bchase\b"),
    DEC: (r"\bdecisions?\b", r"\bdecided\b", r"\bwho (agreed|approved|said)\b", r"\bon record\b", r"\btrail\b",
          r"\bdisputed?\b"),
    HAND: (r"\bhand ?over\b", r"\bhanding over\b", r"\btakes? over\b", r"\bclose ?out\b", r"\bas built\b"),
}

# a general word for a department's work, used only when no tool of that department was named
DEPT_WORDS = (
    ("planner", r"(?<!procurement )\b(programme|schedule)\b", (QC,), "you asked about the programme"),
    ("contracts", r"\bcontracts?\b|\bcontractual\b|\bentitlement\b", (CHG, NOTICE),
     "you asked about the contract position: changes and notices"),
    ("qs-office", r"\bcommercial\b|\bfinancial\b", (BUD,), "you asked about the commercial position"),
    ("buyer", r"\bpurchasing\b|\bbuying\b|\bsuppliers?\b", (PROC,), "you asked about buying"),
    ("site-gate", r"\bon site\b", (WEEK,), "you asked what happened on site"),
)


def _norm(text: str) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"[^a-z0-9äöüß ]+", " ", t)
    return " ".join(t.split())


def _hit(patterns, text) -> str | None:
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(0)
    return None


def read_request(prompt: str, objective_tools: list[str], concern: str) -> list[tuple[str, str]]:
    """[(tool_id, why)] in priority order: bundles, then named tools, then department words. Code only."""
    t = _norm(prompt)
    picked: dict[str, str] = {}

    def add(tid, why):
        picked.setdefault(tid, why)

    for pat, tools, why in BUNDLES:
        m = re.search(pat, t)
        if not m:
            continue
        if tools == DASHBOARD:
            for tid in objective_tools:
                add(tid, why)
            add(concern, "")  # the PM's own reason is filled in by the caller
        else:
            for tid in tools:
                add(tid, f'you asked about "{m.group(0)}": {why}')
    for tid in ORDER:
        w = _hit(TOOL_PHRASES.get(tid, ()), t)
        if w:
            add(tid, f'you asked about "{w}"')
    named = {tid.split(".")[0] for tid in picked}
    for dept, pat, tools, why in DEPT_WORDS:
        if dept not in named and re.search(pat, t):
            for tid in tools:
                add(tid, why)
    return list(picked.items())


def order(tools: list[str]) -> list[str]:
    """Topological order over HANDOFFS among the chosen tools; ties in ORDER."""
    left = set(tools)
    rank = {t: i for i, t in enumerate(ORDER)}
    out = []
    while left:
        ready = [t for t in left if not any(a in left and b == t for a, b, _ in HANDOFFS)]
        nxt = min(ready or left, key=lambda t: rank.get(t, 99))  # HANDOFFS is acyclic; `or left` is a guard
        out.append(nxt)
        left.remove(nxt)
    return out


def _signoff(role_text: str, people: list[dict]) -> dict:
    role = role_text.split(" (")[0].strip()
    person = next((p["name"] for p in people if p["role"].lower() == role.lower()), None)
    return {"role": role, "person": person, "as_catalogued": role_text}


def _model_tools(engine, prompt: str, card: dict, pm: dict, ids: set[str]) -> list[str] | None:
    """Live mode only: the model picks tool ids. None on any problem (the code plan is used)."""
    if engine.llm.mode != "live":
        return None
    tools = [{k: e[k] for k in ("id", "name", "department", "purpose")} for e in map(catalog_entry, sorted(ids)) if e]
    data = {"request": prompt, "project": {k: card[k] for k in ("name", "sector", "description")},
            "objectives": [o["text"] for o in card["objectives"]], "tools": tools}
    system = (f"You are {pm['name']}, {pm['title']}. {pm['background']} Choose the tools your agents run for "
              f"this request: as few as answer it, at most {MAX_TOOLS}. Reply with JSON only: "
              '{"tools": ["<tool id>", ...]}. Never state a figure or a date.')
    tok = CURRENT_TOOL.set(PLAN_TOOL_ID)
    try:
        raw = engine.llm.complete("pm.plan", data, "coordinator", system=system)
    except Exception:  # noqa: BLE001  planning falls back to code
        return None
    finally:
        CURRENT_TOOL.reset(tok)
    if not raw or _is_mock_text(raw):
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        got = json.loads(m.group(0))["tools"] if m else None
    except (ValueError, KeyError, TypeError):
        return None
    if not isinstance(got, list) or not got or not all(isinstance(x, str) and x in ids for x in got):
        return None
    return list(dict.fromkeys(got))[:MAX_TOOLS]


def _join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _intro(pm: dict, card: dict, steps: list[dict], handoffs: list[dict], fit: bool) -> str:
    if not steps:
        return (f"{pm['name']}: I could not tie this request to one of the team's tools on {card['name']}. "
                "Try one of the example prompts, or name the document you want checked.")
    lines = [f"{pm['name']}: here is how the team takes this on for {card['name']}."]
    if not fit:
        lines.append(f"This is a {card['sector']} project and I usually run {pm['sector']} jobs; the tools are the same.")
    by_agent: dict[str, list[str]] = {}
    for s in steps:
        by_agent.setdefault(f"{s['agent']['name']} ({s['agent']['title'].lower()})", []).append(s["tool_name"].lower())
    lines += [f"{a} runs the {_join(ts)}." for a, ts in by_agent.items()]
    if handoffs:
        h = handoffs[0]
        a, b = steps[h["from"] - 1], steps[h["to"] - 1]
        lines.append(f"Results pass between the tools: the {a['tool_name'].lower()} gives the "
                     f"{b['tool_name'].lower()} {h['what']}.")
    lines.append("Code calculates every figure; the project's own people sign off each result.")
    return " ".join(lines)


def make_plan(engine, project_id: str, prompt: str, pm_id: str | None = None,
              agents: list[str] | None = None) -> dict:
    prompt = " ".join(str(prompt).split())
    if not prompt:
        raise ValueError("prompt is required")
    card = projects.get_project(project_id)  # KeyError if unknown
    pm = team.pm(pm_id) if pm_id else team.pm_for_sector(card["sector"])
    known_agents = {a["id"]: a for a in team.agents()}
    if agents is not None:
        bad = [a for a in agents if a not in known_agents]
        if bad:
            raise KeyError(f"unknown agent {bad[0]}")
    ids = {t for t in card["data"]["tools_ready"] if t in engine.tools}
    measures: dict[str, list[dict]] = {}
    for o in card["objectives"]:
        # an objective tied to an activity's date is read in the monthly update; a test result is not in any tool
        tid = o["checked_by"] or (MU if o.get("activity") and not o["result_only"] else None)
        if tid:
            measures.setdefault(tid, []).append({"id": o["id"], "text": o["text"], "status": o["status"]})
    objective_tools = [o["checked_by"] for o in card["objectives"] if o["checked_by"]]

    read = [(t, w) for t, w in read_request(prompt, objective_tools, pm["concern_tool"]) if t in ids]
    why = dict(read)
    if pm["concern_tool"] in why and not why[pm["concern_tool"]]:
        why[pm["concern_tool"]] = f"{pm['name']} adds this: {pm['concern_why']}"
    for t, ms in measures.items():
        if why.get(t) == BUNDLES[0][2]:
            why[t] = "measures " + "; ".join(f"objective {m['id']}, {m['text'].lower()}" for m in ms)
    chosen, source = [t for t, _ in read], "code"
    model = _model_tools(engine, prompt, card, pm, ids)
    if model:
        chosen, source = model, "model"
    left_out = [{"tool_id": t, "why": f"more than {MAX_TOOLS} tools; ask for it on its own"} for t in chosen[MAX_TOOLS:]]
    tools = order(chosen[:MAX_TOOLS])

    pos = {t: i + 1 for i, t in enumerate(tools)}
    handoffs = [{"from": pos[a], "to": pos[b], "what": w} for a, b, w in HANDOFFS if a in pos and b in pos]
    present = set(agents) if agents is not None else set(known_agents)
    steps = []
    for t in tools:
        e = catalog_entry(t)
        ag = known_agents[e["department"]]
        steps.append({
            "n": pos[t], "tool_id": t, "tool_name": e["name"],
            "agent": {"id": ag["id"], "name": ag["name"], "title": ag["title"]},
            "why": why.get(t) or "chosen by the project manager from the request",
            "measures": measures.get(t, []),
            "after": sorted(h["from"] for h in handoffs if h["to"] == pos[t]),
            "receives": [{"from": h["from"], "what": h["what"]} for h in handoffs if h["to"] == pos[t]],
            "signoff": _signoff(e["signoff_by"], card["people"]),
            "agent_ready": ag["id"] in present,
        })
    org = []
    for s in steps:
        a = next((x for x in org if x["id"] == s["agent"]["id"]), None)
        if not a:
            a = {**s["agent"], "steps": []}
            org.append(a)
        a["steps"].append(s["n"])
    fit = pm["sector"] == card["sector"]
    plan = {
        "id": "pl-" + uuid.uuid4().hex[:12], "project_id": project_id, "project_name": card["name"],
        "prompt": prompt, "source": source,
        "pm": {k: pm[k] for k in ("id", "name", "title", "sector")}, "pm_sector_fits": fit,
        "intro": _intro(pm, card, steps, handoffs, fit),
        "steps": steps, "handoffs": handoffs,
        "organigram": {"pm": pm["id"], "agents": org},
        "missing_agents": [a["id"] for a in org if a["id"] not in present],
        "left_out": left_out, "created": time.time(),
    }
    engine.store.save_plan(plan)
    return plan


def get_plan(engine, plan_id: str) -> dict | None:
    return engine.store.get_plan(plan_id)
