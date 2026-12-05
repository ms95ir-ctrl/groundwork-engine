#!/usr/bin/env python3
"""STATUS report (brief 2026-12-04 section 4): per-tool live/figure/cost table, USD total, phase costs, evidence paths.

    .venv/bin/python scripts/status_report.py [--date 2026-12-05] [--out FILE] [--root DIR] [--cost-log FILE]

No model calls, no network, reads files only; works in mock mode. Prints Markdown on stdout (and to --out). Always exits 0:
missing evidence shows as missing, never as an error. The report states only what the files show; it never says "done".

Sources (the 18 tool ids come from catalog/*/*.yaml):
  docs/evidence/live-runs.jsonl    the cost ledger: exactly 6 fields per line (tool_id, mode, model, tokens, usd, ts), a
                                   platform rule. Used for live calls and cost only; figure verdicts are NOT read from it.
  docs/evidence/live/<tool-id>.md  run 1 of a tool (B1): draft plus the verdict lines (formats below).
  docs/evidence/live/<tool-id>.<tag>.md   later runs (B2 `--rerun-tag run2` gives run2), same format; ordered by the date in
                                   the meta comment `<!-- live-run: {...} -->` on the first line.
  docs/evidence/live/figure-verdicts.md   Procurement's hand-kept B2 table (branch seat/procurement/engine 4aa026e, later
                                   seat/platform/b2): `| Tool | Real hits | List-marker hits | Verdict | Action |` gives the run-1
                                   real hits per tool; a table with columns `Run N real hits` (N >= 2) gives run N. List-marker
                                   hits (`1.`, `2)`) are not figure hits and are ignored.
  --cost-log FILE (optional)       a second cost-log-shaped file; merged with Platform's rule from the 22:48 changelog line:
                                   key (ts, tool_id, tokens, usd), per key the larger of the two files' counts, so a line in both
                                   counts once while distinct calls inside one file all count. This file may carry `phase`.

Verdict formats read from a run's md (as written by scripts/live_all.py):
  `- Figure check: clean|unverified`            the engine verdict on the output it kept (engine/figure_guard.py)
  `- unsupported_figures: none|[6]|2026, 22`    figures the engine found in the kept output
  `- unsupported figures (lib.common...): none|6` figures found in the first model drafts (draft level)
  `- figure_check_detail (step): verified=true unsupported_figures=[] retried=false`   one per agent step
A run has a figure HIT (shown ❌) when any of: the engine verdict is unverified, a step's verified=false, a step needed a retry
(retried=true means its first draft had an unsupported figure), a draft-level line lists figures, the run fell back to mock
(meta live_ok false), or figure-verdicts.md lists real hits for it. A run with verdict lines and none of that is clean (✅).
A run with no verdict line and no figure-verdicts entry has no data. Never ✅ without evidence.

Column "figure check clean" shows run 1 and the latest run: `❌ run1 (2026, 22) → ✅ run2`; one run: `✅ run1`; nothing: `no data`.
Summary lines count tools with any run-1 hit and tools clean on their latest run. "live run" is ✅ only when a mode=live
ledger line exists for the tool AND docs/evidence/live/<tool-id>.md exists; otherwise ❌ and what is missing. A figure cell
for a tool without live evidence is shown as no data. Cost = sum of the tool's live usd (re-runs included).

Phase: if any ledger line carries `phase` (the 6-field ledger does not; the local cost log does, GW_PHASE) a cost-per-phase table
is printed; otherwise one line says phase is not recorded.

ASSUMPTION list:
  - The latest run of a tool is the md with the latest meta date (ties: file name order); run 1 is `<tool-id>.md`.
  - Evidence paths not named in the brief: A3 config/departments/ (CEO), C1 engine/figure_guard.py, C2
    tests/test_figure_guard_tools.py, D2 README.md, D3 docs/shots/ or ui/docs/shots/ (one is enough). E2 is the repo-root
    SKILL.md only (CEO ruling 4 Dec 23:40). A directory counts only if it holds a file.
  - Jsonl figure fields (`unsupported_figures`, `figure_check`, `figure_checks`) were read in the first version; dropped on
    23:33 request because Platform keeps the ledger at 6 fields and puts verdicts in the md.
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
            k = _key(e)
            if k not in first or ("phase" not in first[k] and "phase" in e):  # same call in both files: keep the phase tag
                first[k] = e
    out = []
    for k in sorted(first, key=lambda k: (str(k[0]), str(k[1]), str(k[2]), k[3])):
        out += [first[k]] * max(ev.get(k, 0), lg.get(k, 0))
    return out


# ---- figure-check verdicts (from the md files) ---------------------------------------------------------------

def _figs(v) -> list[str] | None:
    """A list of figures from a value, [] for none/clean, None if not understood."""
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str):
        s = v.strip().strip("`").lower()
        if s in ("", "none", "[]", "clean", "verified", "-", "0", "no"):
            return []
        return [x.strip(" '\"") for x in re.split(r"[,;]", v.strip("[] ")) if x.strip(" '\"")]
    return None


MD_FIG = re.compile(r"^\W*unsupported[ _]figures\s*[:=]\s*(.*)$", re.I | re.M)
MD_CHECK = re.compile(r"^\W*figure[ _]check\s*[:=]\s*(.*)$", re.I | re.M)
MD_DETAIL = re.compile(r"figure_check_detail\s*\(([^)]*)\):\s*(.*)$", re.I | re.M)
MD_DRAFT = re.compile(r"^\W*unsupported figures \(lib\.common[^)]*\)[^:]*:\s*(.*)$", re.I | re.M)
MD_META = re.compile(r"<!--\s*live-run:\s*(\{.*\})\s*-->")


def run_meta(text: str) -> dict:
    m = MD_META.search(text.split("\n", 1)[0])
    try:
        return json.loads(m.group(1)) if m else {}
    except ValueError:
        return {}


def md_verdict(text: str) -> dict | None:
    """What one run's md records: {"hits": [figures/notes], "seen": True}, or None if it has no verdict line at all."""
    hits, seen = [], False
    for m in MD_FIG.finditer(text):
        f = _figs(m.group(1).strip().rstrip("."))
        if f is not None:
            seen, hits = True, hits + f
    for m in MD_CHECK.finditer(text):
        v = m.group(1).strip().rstrip(".").strip("*` ").lower()
        if v in ("clean", "verified"):
            seen = True
        elif v in ("unverified", "failed"):
            seen = True
            hits.append("unverified")
    for m in MD_DETAIL.finditer(text):
        seen, d = True, m.group(2).lower()
        if "verified=false" in d:
            hits.append("unverified")
        if "retried=true" in d and not any(h.startswith("retried") for h in hits):
            hits.append("retried")
    for m in MD_DRAFT.finditer(text):
        f = _figs(m.group(1).strip().rstrip("."))
        if f:
            seen, hits = True, hits + f
        elif f is not None:
            seen = True
    meta = run_meta(text)
    if meta.get("mode") == "live" and meta.get("live_ok") is False:
        seen = True
        hits.append("fell back to mock")
    return {"hits": list(dict.fromkeys(hits))} if seen else None


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_verdicts_table(text: str) -> dict[str, dict[int, list[str]]]:
    """figure-verdicts.md: {tool_id: {run_number: real-hit figures}}. Column `Real hits` is run 1; `Run N real hits`
    (N >= 2) is run N. 'none' (also 'none (note)') means no hits; list-marker hits are never read."""
    out: dict[str, dict[int, list[str]]] = {}
    cols: dict[int, int] | None = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = _cells(line)
        low = [c.lower() for c in cells]
        if low and low[0] == "tool":
            cols = {}
            for k, c in enumerate(low):
                if c == "real hits":
                    cols[1] = k
                m = re.fullmatch(r"run (\d+) real hits", c)
                if m and int(m.group(1)) >= 2:
                    cols[int(m.group(1))] = k
            continue
        if cols is None or set(line.strip().strip("|")) <= set("-| :"):
            continue
        tid = cells[0].strip("`")
        if not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+", tid):
            continue
        for n, k in cols.items():
            if k < len(cells):
                v = cells[k].split("(")[0].strip().strip("`")
                f = _figs(v)
                if f is not None:
                    out.setdefault(tid, {})[n] = f
    return out


def runs_for(live_dir: Path, tid: str, verdicts: dict[str, dict[int, list[str]]]) -> list[dict]:
    """Runs of one tool in order: [{label, hits|None (no data), path}]. Run 1 is <tid>.md; others <tid>.<tag>.md by meta date."""
    files = []
    base = live_dir / f"{tid}.md"
    if base.is_file():
        files.append((0, "", base, "run1"))
    others = []
    for p in sorted(live_dir.glob(f"{tid}.*.md")):
        text = p.read_text(errors="replace")
        meta = run_meta(text)
        others.append((str(meta.get("date", "")), p.name, p, meta.get("tag") or p.stem.rsplit(".", 1)[-1]))
    files += [(1, d, p, tag) for d, _, p, tag in sorted(others, key=lambda o: (o[0], o[1]))]
    runs = []
    for n, (_, _, p, label) in enumerate(files, start=1):
        v = md_verdict(p.read_text(errors="replace"))
        hits = None if v is None else list(v["hits"])
        extra = verdicts.get(tid, {}).get(n)
        if extra is not None:
            hits = (hits or []) + extra
        runs.append({"label": label, "hits": hits, "path": p})
    if not runs and verdicts.get(tid, {}).get(1) is not None:
        runs.append({"label": "run1", "hits": list(verdicts[tid][1]), "path": None})
    return runs


def _mark(run: dict) -> str:
    h = run["hits"]
    if h is None:
        return f"no data {run['label']}"
    if not h:
        return f"{OK} {run['label']}"
    notes = ("unverified", "retried", "fell back to mock")
    h = list(dict.fromkeys(h))
    h = [x for x in h if x not in notes] + [x for x in h if x in notes]  # figures first, then what the engine did
    return f"{NO} {run['label']} ({', '.join(h)})"


def figure_cell(runs: list[dict]) -> tuple[str, str, str]:
    """(cell, run-1 state, latest state); a state is clean | hit | none."""
    if not runs or all(r["hits"] is None for r in runs):
        return "no data", "none", "none"
    st = lambda r: "none" if r["hits"] is None else ("hit" if r["hits"] else "clean")
    first, last = runs[0], runs[-1]
    cell = _mark(first) if len(runs) == 1 else f"{_mark(first)} → {_mark(last)}"
    return cell, st(first), st(last)


# ---- report ----------------------------------------------------------------------------------------------------

def tool_rows(root: Path, evidence: list[dict], cost_log: list[dict]) -> list[dict]:
    calls = live_calls(evidence, cost_log)
    live_dir = root / "docs" / "evidence" / "live"
    vt = live_dir / "figure-verdicts.md"
    verdicts = parse_verdicts_table(vt.read_text(errors="replace")) if vt.is_file() else {}
    rows = []
    for tid in tool_ids(root):
        mine = [c for c in calls if c.get("tool_id") == tid]
        has_md = (live_dir / f"{tid}.md").is_file()
        missing = [m for m, absent in (("live line", not mine), ("md", not has_md)) if absent]
        live = OK if not missing else f"{NO} missing: {', '.join(missing)}"
        runs = runs_for(live_dir, tid, verdicts)
        fig, first, last = figure_cell(runs)
        if live != OK and "clean" in (first, last) and "hit" not in (first, last):
            fig, first, last = "no data", "none", "none"  # a clean verdict without a live run is not evidence
        rows.append({"id": tid, "live": live, "figure": fig, "cost": round(sum(_usd(c) for c in mine), 6),
                     "calls": len(mine), "is_live": live == OK, "run1": first, "latest": last, "runs": len(runs)})
    return rows


def phase_costs(evidence: list[dict], cost_log: list[dict]) -> dict[str, tuple[int, float]] | None:
    """{phase: (live calls, usd)} when any line carries a `phase`; None if no line does. Same merge rule as the totals."""
    if not any("phase" in e for e in [*evidence, *cost_log]):
        return None
    out: dict[str, list] = {}
    for c in live_calls(evidence, cost_log):
        ph = str(c.get("phase") or "(no phase)")
        n, u = out.setdefault(ph, [0, 0.0])
        out[ph] = [n + 1, u + _usd(c)]
    return {k: (v[0], round(v[1], 6)) for k, v in sorted(out.items())}


def _dir_has_files(p: Path) -> bool:
    return p.is_dir() and any(x.is_file() for x in p.rglob("*"))


def _exists(root: Path, rel: str) -> bool:
    if any(ch in rel for ch in "*?"):
        return any(_exists_path(x) for x in root.glob(rel))
    return _exists_path(root / rel)


def _exists_path(p: Path) -> bool:
    return p.is_file() or _dir_has_files(p)


ANY = {"D3"}  # tasks where one existing path of the list is enough (alternative locations)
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
    ("E1 Changelogs 4-6 Dec", ["docs/changelog/2026-12-04.md", "docs/changelog/2026-12-05.md"]),  # 6 Dec file: created by the first seat that day, never ahead (owner 5 Dec)
    ("E2 Peon SKILL.md", ["SKILL.md"]),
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
    hit1 = sum(1 for r in rows if r["run1"] == "hit")
    clean_latest = sum(1 for r in rows if r["latest"] == "clean")
    nodata = sum(1 for r in rows if r["latest"] == "none" and r["run1"] == "none")
    L += ["", f"{len(rows)} tools: {live_n} with live run evidence; {hit1} with a run-1 figure hit; "
          f"{clean_latest} clean on their latest run; {nodata} with no figure data.", "",
          "## USD total", "",
          f"Live usd in docs/evidence/live-runs.jsonl{' plus ' + str(cost_log) if cost_log else ''}: "
          f"**{total:.6f}** over {len(calls)} live call(s)"
          + ("" if not cost_log else " (a line in both files counted once, Platform's rule)") + ".", ""]
    ph = phase_costs(evidence, extra)
    if ph is None:
        L += ["Phase is not recorded in the ledger (no line has a `phase` field), so there is no cost-per-phase table.", ""]
    else:
        L += ["| Phase | Live calls | USD |", "|---|---|---|"] + [f"| {k} | {n} | {u:.6f} |" for k, (n, u) in ph.items()] + [""]
    L += ["## Evidence paths (brief tasks A1-E2)", "",
          "| Task | Path(s) | State | Paths found |", "|---|---|---|---|"]
    for e in evidence_rows(root):
        L.append(f"| {e['task']} | {', '.join('`' + p + '`' for p in e['paths'])} | {e['state']} | {e['found']}/{e['total']} |")
    L += ["", "A directory counts only if it holds a file. D3 lists alternative locations (one is enough); every other row needs all its paths. This table says whether paths exist, not whether the work is done.", ""]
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
