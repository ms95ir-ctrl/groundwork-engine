#!/usr/bin/env python3
"""Audit for the given-only figure rule (CEO 5 Dec 05:15, owner: Claude's review of ccca3a5).

    python scripts/step_figure_audit.py            # mock-runs all 18 tools, reads docs/evidence/live/*.md; no model call

For every agent step it compares three source sets: the step's own `given` (what it passed to ctx.llm),
the earlier steps' verified results, and the run input. It reports
  1. steps whose figure check would change if only `given` counted (mock drafts: expected none, the mock echoes its data);
  2. figures that exist in earlier results or the run input but not in the step's given ("hidden sources");
  3. for the recorded LIVE drafts: figures supported only by an earlier result or the input, not by the step's given
     (matched to a step by prompt name; the given is the mock run's data for that prompt, so a figure that depends on
     what an earlier model wrote can differ in a live run).
Read-only: writes nothing.
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import figure_guard as fg, runner as rn  # noqa: E402
from engine.contract import RunContext  # noqa: E402
from lib.common import unsupported_figures, figures_in  # noqa: E402
from tests import demo_run  # noqa: E402

REC: dict[str, list[dict]] = {}
_names: dict[int, list[str]] = {}
_orig_llm = RunContext.llm
_orig_check = fg._check_agent_output
_orig_sources = fg._sources


def _llm(self, prompt_name, data):
    _names.setdefault(id(self), []).append(prompt_name)
    return _orig_llm(self, prompt_name, data)


def _dump(x):
    return json.dumps(x, default=str, ensure_ascii=False)


def _check(ctx, step, output):
    if step.kind == "agent":
        given = list(ctx.llm_inputs)
        said = list(ctx.llm_outputs)
        names = _names.pop(id(ctx), [])
        earlier = [v for k, v in ctx.results.items() if v is not None and (ctx.checks.get(k) or {}).get("verified", True)]
        full = fg._bad(ctx, output, given, said)
        fg._sources = lambda c, g: [*g]
        try:
            strict = fg._bad(ctx, output, given, said)
        finally:
            fg._sources = _orig_sources
        g_figs = figures_in(_dump(given))
        hidden = sorted((figures_in(_dump(earlier)) | figures_in(_dump(ctx.input))) - g_figs)
        REC.setdefault(ctx.tool_id, []).append({
            "step": step.id, "prompts": sorted(set(names)), "given": given, "earlier": earlier, "input": ctx.input,
            "full": full, "strict": strict, "hidden": hidden})
    return _orig_check(ctx, step, output)


def sections(path: Path):
    text = path.read_text(encoding="utf-8")
    for m in re.finditer(r"^## \d+\. prompt `([^`]+)`\n(.*?)(?=^## \d+\. prompt |\Z)", text, re.S | re.M):
        body = re.search(r"(`{3,})text\n(.*?)\n\1", m.group(2), re.S)
        if body:
            yield m.group(1), body.group(2)


def main() -> int:
    rn._check_agent_output = _check
    RunContext.llm = _llm
    for tid in demo_run.CATALOG_IDS:
        with tempfile.TemporaryDirectory() as t:
            demo_run.run_tool(tid, Path(t))
    print("== 1. mock drafts: figure verdict with the full source set vs given-only ==")
    flips = 0
    for tid, rows in REC.items():
        for r in rows:
            if r["full"] != r["strict"]:
                flips += 1
                print(f"  FLIP {tid} step {r['step']}: full={r['full']} strict={r['strict']}")
    print(f"  steps checked: {sum(len(v) for v in REC.values())}, flips: {flips}")
    print("== 2. agent steps with figures only in earlier results or the run input (not in their own given) ==")
    for tid, rows in REC.items():
        for r in rows:
            print(f"  {tid} step {r['step']} prompts={r['prompts']} hidden={len(r['hidden'])}"
                  + (f" e.g. {r['hidden'][:6]}" if r["hidden"] else ""))
    print("== 3. recorded LIVE drafts: figures supported only by earlier results / input ==")
    n = 0
    cmp = 0
    for p in sorted((ROOT / "docs/evidence/live").glob("*.md")):
        tid = p.name.split(".md")[0].split(".run")[0]
        for prompt, draft in sections(p):
            for r in REC.get(tid, []):
                if not any(prompt == pn or pn.endswith("." + prompt) or prompt.endswith("." + pn) for pn in r["prompts"]):
                    continue
                cmp += 1
                strict = unsupported_figures(draft, *r["given"])
                full = unsupported_figures(draft, *r["given"], *r["earlier"], r["input"])
                only_hidden = sorted(strict - full)
                still = sorted(full)
                if only_hidden or still:
                    n += 1
                    print(f"  {p.name} prompt {prompt} (step {r['step']}): only-in-earlier/input={only_hidden} "
                          f"unsupported-anywhere={still}")
    print(f"  live prompt sections compared: {cmp}")
    print(f"  live prompt sections with a difference or an unsupported figure: {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
