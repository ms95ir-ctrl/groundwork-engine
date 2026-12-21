"""Shared demo-mode runner and recorded-output format for the 18 catalog tools.

Used by scripts/record_demo_outputs.py and tests/test_http_end_to_end.py.
Runs each tool through the Engine in mock mode (no key, temp data dir) and answers every
sign-off with tests.demo_run.choose: a catalog `demo_answers` entry when present, otherwise
the default-approve rule (approve / confirm / accept, else the first option).
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from engine.registry import discover
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

ROOT = Path(__file__).resolve().parent.parent
APPROVE = re.compile(r"\b(approve|confirm|accept)", re.I)
MAX_GATES = 20

# Optional opt-in for scripts/record_demo_outputs.py --protect-existing only. Default is to overwrite.
PROTECTED = frozenset({
    "contracts.change-register",
    "contracts.delay-claim-build-up",
    "contracts.notice-deadline-tracking",
    "planner.monthly-update-review",
    "planner.programme-quality-check",
})

_CATALOG_PATHS = {yaml.safe_load(p.read_text())["id"]: p for p in (ROOT / "catalog").glob("*/*.yaml")}
CATALOG_IDS = tuple(sorted(_CATALOG_PATHS))


def pick(options: list[str]) -> str:
    """Default-approve: the option named approve / confirm / accept, else the first option."""
    for o in options:
        if APPROVE.search(o):
            return o
    return options[0]


def demo_answers_for(tool_id: str) -> dict:
    """Return the catalog `demo_answers` map for a tool, or {} if the key is absent.

    The map is keyed by sign-off step id (not by gate order). A string value is used
    every time that step id appears. A list is consumed in gate order for repeated
    visits to the same step id (the nth visit uses the nth item).
    """
    raw = yaml.safe_load(_CATALOG_PATHS[tool_id].read_text()).get("demo_answers") or {}
    if not isinstance(raw, dict):
        raise ValueError(f"{tool_id}: demo_answers must be a map keyed by sign-off step id, not {type(raw).__name__}")
    return raw


def choose(options: list[str], step_id: str, tool_id: str, used: dict[str, int] | None = None) -> str:
    """Pick the sign-off answer: catalog demo_answers[step_id] if present, else pick().

    An answer that is not one of the offered options is a hard error (not a silent fallback).
    `used` counts how many times a list-valued demo_answers entry has been consumed for
    a repeated step id; a new dict is used if the caller passes none.
    """
    if used is None:
        used = {}
    answers = demo_answers_for(tool_id)
    if step_id not in answers:
        return pick(options)
    val = answers[step_id]
    if isinstance(val, list):
        i = used.get(step_id, 0)
        if i >= len(val):
            raise ValueError(
                f"{tool_id}: demo_answers[{step_id!r}] list has {len(val)} items but this is gate {i + 1}"
            )
        choice = val[i]
        used[step_id] = i + 1
    elif isinstance(val, str):
        choice = val
    else:
        raise ValueError(
            f"{tool_id}: demo_answers[{step_id!r}] must be a string or a list of strings, not {type(val).__name__}"
        )
    if choice not in options:
        raise ValueError(
            f"{tool_id}: demo_answers[{step_id!r}] = {choice!r} is not one of the offered options {list(options)}"
        )
    return choice


def demo_output_path(tool_id: str) -> Path:
    dept, slug = tool_id.split(".", 1)
    return ROOT / "tools" / dept / slug / "demo-output.txt"


def dumps(obj) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False, default=str, sort_keys=True)


def normalize(text: str, run_id: str | None = None) -> str:
    """Strip values that vary between otherwise identical demo runs."""
    if run_id:
        text = text.replace(run_id, "RUN_ID")
    # leftover 12-char run ids only in the 'run <id>' header line
    text = re.sub(r"(?m)^run [0-9a-f]{12}:", "run RUN_ID:", text)
    text = re.sub(r"/tmp/[^ \n]+", "/tmp/TMP", text)
    if not text.endswith("\n"):
        text += "\n"
    return text.replace("\r\n", "\n")


def format_demo(tool_id: str, *, status: str, steps: list[dict], findings: list[dict],
                signoffs: list[dict], choices: list[tuple[str, str, list[str]]],
                cost: float, titles: dict[str, str] | None = None) -> str:
    """Deterministic transcript of a completed mock run. UTF-8, LF, trailing newline.

    Shape follows the existing Engine-based demo-output.txt files (programme-quality-check /
    buyer run_demo): header, step list, each sign-off asked and the option used, a RESULTS
    dump of run.finished step results, findings, cost, DEMO OK.
    """
    if not titles:
        from engine.registry import discover as _discover
        cls = _discover()[tool_id]
        titles = {st.id: st.title for st in cls().steps()}
    answers = {step: choice for step, choice, _ in choices}
    lines: list[str] = [
        f"{tool_id} demo (mode=mock, offline, no key)",
        f"run RUN_ID: {status}",
        f"Answers supplied for human steps: {answers or 'none (the run will wait)'}",
    ]
    for s in steps:
        kind = f"{s['kind']:5}"
        title = titles.get(s["step_id"], s["step_id"])
        lines.append(f"  step {s['step_id']:10} [{kind}] {s['status']}")
        if s.get("status") == "waiting":
            lines.append(f"        -> WAITING for sign-off: {title}")

    results = {s["step_id"]: s.get("result") for s in steps if s.get("status") == "done"}
    by_id = {so["step_id"]: so for so in signoffs}
    for n, (step_id, choice, options) in enumerate(choices, 1):
        so = by_id[step_id]
        lines.append("")
        lines.append(f"SIGN-OFF {n} ASKED: {so['question']} options={so['options']}")
        shows = so.get("shows")
        if isinstance(shows, dict):
            for k, v in shows.items():
                rendered = v if isinstance(v, str) else dumps(v)
                chunk = rendered.splitlines() or [""]
                lines.append(f"  shows.{k}: {chunk[0]}")
                lines.extend(f"    {rest}" for rest in chunk[1:])
        elif shows is not None:
            lines.append(f"  shows: {shows if isinstance(shows, str) else dumps(shows)}")
        lines.append(f"Answered '{choice}' -> options were {list(options)}")

    lines.append("")
    lines.append("=== RESULTS ===")
    lines.append(dumps(results))
    lines.append("findings:")
    if not findings:
        lines.append("  (none)")
    for f in findings:
        lines.append(f"  [{f['severity']}] {f['title']}: {f['detail']}")
    lines.append(f"cost log total: USD {cost:.2f}")
    if status in ("done", "ended"):
        lines.append("DEMO OK")
    text = "\n".join(lines) + "\n"
    return normalize(text)


@dataclass
class DemoRun:
    tool_id: str
    status: str
    choices: list[tuple[str, str, list[str]]]
    steps: list[dict]
    findings: list[dict]
    signoffs: list[dict]
    cost: float
    text: str
    results: dict = field(default_factory=dict)


def force_mock_env() -> None:
    os.environ["GW_MOCK"] = "1"
    os.environ["GW_MOCK_STEP_MS"] = "0"
    for k in ("GW_LIVE", "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        os.environ.pop(k, None)


def run_tool(tool_id: str, tmp_path: Path) -> DemoRun:
    """Execute one catalog tool in mock mode and return the normalised transcript."""
    force_mock_env()
    tmp_path = Path(tmp_path)
    tmp_path.mkdir(parents=True, exist_ok=True)
    llm = Llm(mode="mock", cost_log=tmp_path / "cost-log.jsonl")
    eng = Engine(Store(tmp_path / "engine.db"), llm)
    titles = {s.id: s.title for s in eng.tools[tool_id]().steps()}
    rid = eng.start(tool_id, {})
    run = eng.execute(rid)
    choices: list[tuple[str, str, list[str]]] = []
    used: dict[str, int] = {}
    while run["status"] == "waiting":
        if len(choices) >= MAX_GATES:
            raise RuntimeError(f"{tool_id}: more than {MAX_GATES} sign-offs")
        so = next(s for s in eng.detail(rid)["signoffs"] if s["answer"] is None)
        choice = choose(so["options"], so["step_id"], tool_id, used)
        choices.append((so["step_id"], choice, list(so["options"])))
        run = eng.resume(rid, choice)
    d = eng.detail(rid)
    cost = float(llm.total_cost())
    text = format_demo(
        tool_id, status=run["status"], steps=d["steps"], findings=d["findings"],
        signoffs=d["signoffs"], choices=choices, cost=cost, titles=titles,
    )
    results = {s["step_id"]: s.get("result") for s in d["steps"] if s.get("status") == "done"}
    return DemoRun(tool_id=tool_id, status=run["status"], choices=choices, steps=d["steps"],
                   findings=d["findings"], signoffs=d["signoffs"], cost=cost, text=text, results=results)


def catalog_ids() -> list[str]:
    found = set(discover())
    if set(_CATALOG_PATHS) - found:
        raise SystemExit(f"catalog tools missing from registry: {sorted(set(_CATALOG_PATHS) - found)}")
    if len(_CATALOG_PATHS) != 18:
        raise SystemExit(f"expected 18 catalog tools, found {len(_CATALOG_PATHS)}: {sorted(_CATALOG_PATHS)}")
    return list(CATALOG_IDS)
