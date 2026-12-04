"""Shared helpers for the contracts and planner tools (change-claims seat); lives in lib/ since 3 Dec.

No model calls here. Pure helpers: money format, date format, figure check,
module loader (tool directories have hyphens, so they are loaded by path),
and a tiny demo runner used only until the engine run loop is wired.
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "tools" / "contracts"  # contracts tool dirs (hyphenated, loaded by path)
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

AID_NOT_LEGAL = ("This is an aid for a person to decide. It is not a legal determination, "
                 "not a finding of entitlement and not a finding that anything is time-barred.")
EXAMPLE_DATES = ("Example dates: every date in this output is a synthetic example date from the "
                 "fictional demo project (March 2026 demo), not a real event.")
LEGAL_SOURCES = ("Contract and method content is a researched summary of public sources, not law. "
                 "The paid NEC4, FIDIC, JCT and VOB/B (Beuth/DIN) texts and AACE 29R-03 were not bought.")


def load(tool_dir: str, module: str):
    """Load tools/contracts/<tool_dir>/<module>.py by path."""
    p = HERE / tool_dir / f"{module}.py"
    spec = importlib.util.spec_from_file_location(f"contracts_{tool_dir.replace('-', '_')}_{module}", p)
    m = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


def q2(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(d: Decimal) -> str:
    return f"{q2(d):,.2f}"


def long_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def parse_iso(s) -> date | None:
    try:
        return date.fromisoformat(str(s).strip())
    except (ValueError, TypeError):
        return None


_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_LONG = re.compile(r"\b(\d{1,2}) (%s) (\d{4})\b" % "|".join(MONTHS))
_NUM = re.compile(r"(?<![\w.\-/])-?\d[\d,]*(?:\.\d+)?(?![\w\-])")


_LIST_MARKER = re.compile(r"(?m)^([ \t]*)\(?\d+[.)](?=\s)")


def figures_in(text: str, skip_list_markers: bool = False) -> set[str]:
    """All dates (as ISO) and bare numbers in a text. Used to prove a draft quotes only coded figures.

    skip_list_markers: ignore a numbered-list marker, i.e. a number at the start of a line (optionally indented),
    written `1.`, `2)` or `(3)` and followed by whitespace. Decimals (`1.5`) and numbers inside a sentence still count.
    """
    out: set[str] = set()
    if skip_list_markers:
        text = _LIST_MARKER.sub(r"\1", text)

    def iso(m):
        out.add(m.group(0))
        return " "

    def lng(m):
        out.add(f"{int(m.group(3)):04d}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}")
        return " "

    t = _ISO.sub(iso, text)
    t = _LONG.sub(lng, t)
    for m in _NUM.finditer(t):
        out.add(m.group(0).rstrip(".,").replace(",", ""))
    return out


def unsupported_figures(draft: str, *sources) -> set[str]:
    allowed: set[str] = set()
    for s in sources:
        allowed |= figures_in(s if isinstance(s, str) else json.dumps(s, default=str, ensure_ascii=False))
    return figures_in(draft, skip_list_markers=True) - allowed  # list markers in the DRAFT are not figures; sources stay lenient


def canned_llm(tool_dir: str):
    """Demo/replay 'model': canned answers from fixtures/canned/<prompt_name>.(json|txt). No model call."""
    base = HERE / tool_dir / "fixtures" / "canned"

    def _llm(prompt_name: str, data):
        for ext in ("json", "txt"):
            p = base / f"{prompt_name}.{ext}"
            if p.exists():
                return p.read_text()
        raise KeyError(f"no canned answer for prompt {prompt_name!r}")
    return _llm


def run_steps(tool, ctx, answers: dict | None = None, log=print):
    """Minimal sequential runner (stand-in until the engine run loop lands).

    Runs steps in order. A human step that returns SignOff and has no answer stops the run (WAITING).
    Returns (status, ctx). `answers` maps step id -> option, and is the only way a gate passes.
    """
    from engine.contract import SignOff
    ctx.answers.update(answers or {})
    for st in tool.steps():
        if st.when is not None and not st.when(ctx):
            ctx.results[st.id] = None
            log(f"[{st.kind:5}] {st.id}: {st.title}  (skipped)")
            continue
        log(f"[{st.kind:5}] {st.id}: {st.title}")
        out = st.run(ctx)
        if isinstance(out, SignOff):
            ctx.results[st.id] = {"waiting": True, "question": out.question, "shows": out.shows, "options": out.options}
            log(f"        -> WAITING for sign-off: {out.question} options={out.options}")
            return "waiting", ctx, st.id
        ctx.results[st.id] = out
    return "done", ctx, None


def json_from(text: str):
    """Parse a model answer that must be JSON (a ```json fence is tolerated)."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(t)


def demo_input(tool_dir: str) -> dict:
    """Synthetic demo inputs for a tool (fictional project, example dates)."""
    f = HERE / tool_dir / "fixtures"
    rd = lambda n: (f / n).read_text()
    if tool_dir == "change-register":
        c = json.loads(rd("candidates.json"))
        return {"rates_csv": rd("rates.csv"), "productivity_csv": rd("productivity.csv"),
                "source_texts": {n[:-4]: rd(n) for n in ("ENG-012.txt", "MOM-014.txt", "C-044.txt")},
                "desk_date": c["desk_date"], "timezone": c["timezone"], "example_dates": True}
    if tool_dir == "notice-deadline-tracking":
        return {"events_csv": rd("events.csv"), "rule_packs": json.loads(rd("rule-packs.json")),
                "source_texts": {"C-061": rd("C-061.txt")}, "desk_date": "2026-03-20",
                "timezone": "Europe/Berlin", "example_dates": True}
    if tool_dir == "delay-claim-build-up":
        ci = json.loads(rd("case-input.json"))
        return {"programme_csv": rd("programme.csv"), "event": json.loads(rd("event.json")),
                "cost_rates_csv": rd("cost-rates.csv"), "site_records_csv": rd("SITE-044.csv"),
                "case_input": ci, "desk_date": ci["desk_date"], "timezone": ci["timezone"], "example_dates": True}
    raise KeyError(tool_dir)


def with_demo_defaults(ctx, tool_dir: str):
    for k, v in demo_input(tool_dir).items():
        ctx.input.setdefault(k, v)
    return ctx.input


def answered(ctx, step_id: str):
    """Resume convention: a human step re-run with ctx.answers[step_id] set returns the answer instead of SignOff."""
    return ctx.answers.get(step_id)


MOCK_PREFIX = "[mock draft:"


def ask(ctx, tool_dir: str, prompt_name: str, data):
    """ctx.llm with replay fallback. In the engine's mock mode the model layer returns a generic
    '[mock draft: ...]' echo, not an answer. In that case the canned replay answer for this prompt is
    used (demo mode, no model). A live answer is returned as is. Either way code re-checks every figure."""
    out = ctx.llm(prompt_name, data)
    if isinstance(out, str) and out.lstrip().startswith(MOCK_PREFIX):
        return canned_llm(tool_dir)(prompt_name, data)
    return out
