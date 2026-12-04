#!/usr/bin/env python3
"""STATUS report (brief 2026-12-04 section 4): per-tool live/figure/cost table, USD total, evidence-path check.

    .venv/bin/python scripts/status_report.py [--date 2026-12-05] [--out docs/changelog/2026-12-05-STATUS-raw.md]
                                              [--root DIR] [--cost-log FILE]

No model calls, no network, reads files only; works in mock mode. Prints Markdown on stdout (and to --out). Always exits 0:
missing evidence shows as missing, never as an error. The report states only what the files show; it never says "done".

Data sources (the 18 tool ids come from catalog/*/*.yaml):
  docs/evidence/live-runs.jsonl   one JSON line per live call: tool_id, mode, model, tokens, usd, ts (Platform's reduced
                                  cost-log line; optional `phase`). Read alone unless --cost-log is given.
  docs/evidence/live/<tool-id>.md the saved draft of that tool's live run (B1).
  --cost-log FILE (optional)      a second file in cost-log shape; merged with Platform's rule from the 22:48 changelog
                                  line: key (ts, tool_id, tokens, usd); for each key the larger of the two files' counts,
                                  so a line present in both counts once while distinct calls inside one file all count.

Columns:
  live run     ✅ only if a mode=live line exists for the tool AND docs/evidence/live/<tool-id>.md exists; otherwise ❌ and
               what is missing ("live line", "md").
  figure clean ✅ only if evidence records the latest live run's unsupported figures as empty; ❌ with the figures if any
               (or the draft is marked unverified); "no data" if nothing records it. Never ✅ without evidence.
  cost USD     sum of that tool's live usd (after the merge rule above).

ASSUMPTION (B1/B2 have not written any figure-check record yet; formats below are what this script reads, and what the
engine's C1 verdict looks like: engine/figure_guard.py on seat/change-claims/engine 2d3f438 returns
{verified, unsupported_figures, retried} per agent step, and puts it on the step record and its events):
  - live-runs.jsonl line (any mode, tool_id set), optional field `unsupported_figures` (list, or "none"), or `figure_check`
    (that dict, or "clean"/"unverified"), or `figure_checks` (list of such dicts, one per agent step: all must be clean).
    The record of the latest line (by ts) of that tool that is a live line or carries such a field is used.
  - live/<tool-id>.md: a line `unsupported_figures: [..]` / `Unsupported figures: none`, or `Figure check: clean|unverified`.
  - If both sources record a verdict, ✅ needs both clean; any unsupported figure or unverified gives ❌.
  - A verdict of verified=false is ❌ even if its figure list is empty; a retried draft that ended verified is clean.
  - Evidence-path check: paths are those named in the brief where it names one (crew/live/fresh-clone/changelog/E2).
    Not named in the brief and assumed here: A3 config/departments/ (CEO), C1 engine/figure_guard.py, C2
    tests/test_figure_guard_tools.py, D2 README.md, D3 docs/shots/ or ui/docs/shots/, E2 SKILL.md at the repo root, docs/,
    .cursor/skills/*/ or skills/*/ (the brief gives no path). A directory counts only if it holds a file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OK, NO = "✅", "❌"


def tool_ids(root: Path) -> list[str]:
    ids = []
    for f in sorted((root / "catalog").glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        if d.get("id"):
            ids.append(d["id"])
    return sorted(ids)


def read_jsonl(path: Path | None) -> list[dict]:
    if path is None or not Path(path).exists():
        return []
    out = []
    for line in Path(path).read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def _usd(e: dict) -> float:
    try:
        return float(e.get("usd", e.get("cost_usd", 0.0)) or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _key(e: dict) -> tuple:
    return (e.get("ts"), e.get("tool_id"), e.get("tokens"), round(_usd(e), 10))


def live_calls(evidence: list[dict], cost_log: list[dict]) -> list[dict]:
    """Live lines after Platform's merge rule: per key, the larger of the two files' counts."""
    ev = Counter(_key(e) for e in evidence if e.get("mode") == "live")
    lg = Counter(_key(e) for e in cost_log if e.get("mode") == "live")
    first = {}
    for e in [*evidence, *cost_log]:
        if e.get("mode") == "live":
            first.setdefault(_key(e), e)
    out = []
    for k in sorted(first, key=lambda k: (str(k[0]), str(k[1]), str(k[2]), k[3])):
        out += [first[k]] * max(ev.get(k, 0), lg.get(k, 0))
    return out


# ---- figure-check verdicts -------------------------------------------------------------------------------------

def _figs(v) -> list[str] | None:
    """A list of unsupported figures from a value, [] for none/clean, None if not understood."""
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str):
        s = v.strip().strip("`").lower()
        if s in ("", "none", "[]", "clean", "verified", "-", "0", "no"):
            return []
        return [x.strip(" '\"") for x in re.split(r"[,;]", v.strip("[] ")) if x.strip(" '\"")]
    return None


def _one(o) -> list[str] | None:
    """Unsupported figures recorded by one verdict object (dict from figure_guard, or a string)."""
    if isinstance(o, dict):
        f = _figs(o.get("unsupported_figures", []))
        if f is None:
            return None
        if o.get("verified") is False and not f:
            return ["(unverified)"]
        return f
    if isinstance(o, str):
        s = o.strip().lower()
        if s in ("clean", "verified"):
            return []
        if s in ("unverified", "failed"):
            return ["(unverified)"]
    return None


def verdict_of_line(e: dict) -> list[str] | None:
    got, seen = [], False
    if "unsupported_figures" in e:
        f = _figs(e["unsupported_figures"])
        if f is not None:
            seen, got = True, got + f
    if "figure_check" in e:
        f = _one(e["figure_check"])
        if f is not None:
            seen, got = True, got + f
    if isinstance(e.get("figure_checks"), list):
        for o in e["figure_checks"]:
            f = _one(o)
            if f is not None:
                seen, got = True, got + f
    return sorted(set(got)) if seen else None


MD_FIG = re.compile(r"^\W*unsupported[ _]figures\s*[:=]\s*(.*)$", re.I | re.M)
MD_CHECK = re.compile(r"^\W*figure[ _]check\s*[:=]\s*(.*)$", re.I | re.M)


def verdict_of_md(text: str) -> list[str] | None:
    got, seen = [], False
    for m in MD_FIG.finditer(text):
        f = _figs(m.group(1).strip().rstrip("."))
        if f is not None:
            seen, got = True, got + f
    for m in MD_CHECK.finditer(text):
        f = _one(m.group(1).strip().rstrip(".").strip("*` "))
        if f is not None:
            seen, got = True, got + f
    return sorted(set(got)) if seen else None


def figure_cell(tid: str, evidence: list[dict], md_text: str | None) -> tuple[str, str]:
    """(cell, state) where state is clean | bad | none."""
    cands = [e for e in evidence if e.get("tool_id") == tid and (e.get("mode") == "live" or verdict_of_line(e) is not None)]
    verdicts = []
    if cands:
        latest = max(cands, key=lambda e: str(e.get("ts", "")))
        v = verdict_of_line(latest)
        if v is not None:
            verdicts.append(v)
    if md_text is not None:
        v = verdict_of_md(md_text)
        if v is not None:
            verdicts.append(v)
    if not verdicts:
        return "no data", "none"
    bad = sorted({f for v in verdicts for f in v})
    if bad:
        return f"{NO} unsupported: {', '.join(bad)}", "bad"
    return OK, "clean"


# ---- report ----------------------------------------------------------------------------------------------------

def tool_rows(root: Path, evidence: list[dict], cost_log: list[dict]) -> list[dict]:
    calls = live_calls(evidence, cost_log)
    rows = []
    for tid in tool_ids(root):
        mine = [c for c in calls if c.get("tool_id") == tid]
        md = root / "docs" / "evidence" / "live" / f"{tid}.md"
        md_text = md.read_text(errors="replace") if md.is_file() else None
        missing = [m for m, absent in (("live line", not mine), ("md", md_text is None)) if absent]
        live = OK if not missing else f"{NO} missing: {', '.join(missing)}"
        fig, state = figure_cell(tid, [*evidence, *cost_log], md_text)
        if live != OK and state == "clean":
            fig, state = "no data", "none"  # a verdict without a live run is not evidence of a clean live run
        rows.append({"id": tid, "live": live, "figure": fig, "cost": round(sum(_usd(c) for c in mine), 6),
                     "calls": len(mine), "is_live": live == OK, "figure_state": state})
    return rows


def _dir_has_files(p: Path) -> bool:
    return p.is_dir() and any(x.is_file() for x in p.rglob("*"))


def _exists(root: Path, rel: str) -> bool:
    if any(ch in rel for ch in "*?"):
        return any(_exists_path(x) for x in root.glob(rel))
    return _exists_path(root / rel)


def _exists_path(p: Path) -> bool:
    return p.is_file() or _dir_has_files(p)


ANY = {"D3", "E2"}  # tasks where one existing path of the list is enough (alternative locations)
EVIDENCE = [  # (task, [paths]) ; see the docstring for which are assumed
    ("A1 Coordinator routes", ["docs/evidence/crew/"]),
    ("A2 Chat answers from run data", ["docs/evidence/crew/"]),
    ("A3 Department agents", ["config/departments/", "docs/evidence/crew/"]),
    ("B1 Live run of every tool", ["docs/evidence/live-runs.jsonl", "docs/evidence/live/"]),
    ("B2 unsupported_figures recorded", ["docs/evidence/live/"]),
    ("C1 Figure check in the runner", ["engine/figure_guard.py"]),
    ("C2 Invented-number test", ["tests/test_figure_guard_tools.py"]),
    ("D1 Fresh clone", ["docs/evidence/fresh-clone.md"]),
    ("D2 README uv/node line", ["README.md"]),
    ("D3 Retaken screenshots", ["docs/shots/", "ui/docs/shots/"]),
    ("E1 Changelogs 4-6 Dec", ["docs/changelog/2026-12-04.md", "docs/changelog/2026-12-05.md", "docs/changelog/2026-12-06.md"]),
    ("E2 Peon SKILL.md", ["SKILL.md", "docs/SKILL.md", ".cursor/skills/*/SKILL.md", "skills/*/SKILL.md"]),
]


def evidence_rows(root: Path) -> list[dict]:
    rows = []
    for task, paths in EVIDENCE:
        found = sum(1 for p in paths if _exists(root, p))
        rows.append({"task": task, "paths": paths, "found": found, "total": len(paths),
                     "state": "exists" if (found >= 1 if task.split()[0] in ANY else found == len(paths)) else "missing"})
    return rows


def build_report(root: Path, date: str | None = None, cost_log: Path | None = None) -> str:
    evidence = read_jsonl(root / "docs" / "evidence" / "live-runs.jsonl")
    extra = read_jsonl(cost_log)
    rows = tool_rows(root, evidence, extra)
    calls = live_calls(evidence, extra)
    total = round(sum(_usd(c) for c in calls), 6)
    date = date or dt.date.today().isoformat()
    L = [f"# STATUS report data, {date}", "",
         "Generated by `scripts/status_report.py` from files only (no model calls, no network). "
         "Evidence shown as found or missing; no judgement of done.", "",
         "## Per tool (18 catalog tools)", "",
         "| Tool id | Live run | Figure check clean | Cost USD |", "|---|---|---|---|"]
    for r in rows:
        L.append(f"| `{r['id']}` | {r['live']} | {r['figure']} | {r['cost']:.6f} |")
    live_n = sum(1 for r in rows if r["is_live"])
    clean_n = sum(1 for r in rows if r["figure_state"] == "clean")
    L += ["", f"{len(rows)} tools: {live_n} with live run evidence, {clean_n} with a clean figure check recorded.", "",
          "## USD total", "",
          f"Live usd in docs/evidence/live-runs.jsonl{' plus ' + str(cost_log) if cost_log else ''}: "
          f"**{total:.6f}** over {len(calls)} live call(s)"
          + ("" if not cost_log else " (a line in both files counted once, Platform's rule)") + ".", "",
          "## Evidence paths (brief tasks A1-E2)", "",
          "| Task | Path(s) | State | Paths found |", "|---|---|---|---|"]
    for e in evidence_rows(root):
        L.append(f"| {e['task']} | {', '.join('`' + p + '`' for p in e['paths'])} | {e['state']} | {e['found']}/{e['total']} |")
    L += ["", "A directory counts only if it holds a file. D3 and E2 list alternative locations (one is enough); every other row needs all its paths. This table says whether paths exist, not whether the work is done.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="STATUS report data: per-tool live/figure/cost table, USD total, evidence paths.")
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--out", type=Path, default=None, help="also write the Markdown to this file")
    p.add_argument("--date", default=None, help="heading date (default: today)")
    p.add_argument("--cost-log", type=Path, default=None, help="optional second cost-log file, merged with Platform's dedupe rule")
    a = p.parse_args(argv)
    text = build_report(a.root.resolve(), a.date, a.cost_log)
    sys.stdout.write(text)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
