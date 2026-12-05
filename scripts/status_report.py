#!/usr/bin/env python3
"""STATUS report (brief 2026-12-04 section 4): per-tool live/figure/cost table, USD total, phase costs, evidence paths.

    .venv/bin/python scripts/status_report.py [--date 2026-12-05] [--out FILE] [--root DIR] [--cost-log FILE] [--status] [--raw]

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
  docs/evidence/live/phase-ledger.jsonl
                                   Platform's tracked phase map (scripts/phase_ledger.py, since 93a5265): one line per ledger
                                   line, keyed (ts, tool_id, tokens, usd), with `phase`. The 6-field ledger never carries phase
                                   (CEO 23:45). Cost-per-phase is read from this map when it is present.
  --cost-log FILE (optional)       a second cost-log-shaped file; merged with Platform's rule from the 22:48 changelog line:
                                   key (ts, tool_id, tokens, usd), per key the larger of the two files' counts, so a line in both
                                   counts once while distinct calls inside one file all count. This file may carry `phase`;
                                   when the phase map is also present, the map wins for a key that is in both.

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

Phase: cost-per-phase is read from the tracked map docs/evidence/live/phase-ledger.jsonl when that file exists (CEO: ledger
stays 6 fields; read phase from the map). If the map is absent, a `--cost-log` (or a ledger line) that carries `phase` is used.
Otherwise one line says phase is not recorded. `--status` writes the morning STATUS (docs/changelog/<date>-STATUS.md) with
sections in this order: Decisions needed, Done and verified, Not done; then the tool table, USD total, phase table, evidence
paths, and optional `--raw` command output (brief section 4).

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
import subprocess
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase_ledger import key as phase_key, load_phases  # noqa: E402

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


def _is_fallback(label: str) -> bool:
    """True for fallbackN evidence files, not for primary re-runs (runN, revN)."""
    return str(label).startswith("fallback")


def latest_verdict(runs: list[dict]) -> dict | None:
    """The latest run for a tool, by meta-comment date then label, across every evidence file."""
    if not runs:
        return None
    return max(runs, key=lambda r: (str(r.get("date") or ""), str(r.get("label") or "")))


def latest_primary_verdict(runs: list[dict]) -> dict | None:
    """Latest non-fallback run (run1, runN, revN, or any tag that is not fallbackN)."""
    return latest_verdict([r for r in runs if not _is_fallback(r.get("label") or "")])


def latest_fallback_verdict(runs: list[dict]) -> dict | None:
    """Latest fallbackN run, or None if the tool has no fallback evidence file."""
    return latest_verdict([r for r in runs if _is_fallback(r.get("label") or "")])


def runs_for(live_dir: Path, tid: str, verdicts: dict[str, dict[int, list[str]]]) -> list[dict]:
    """Runs of one tool: [{label, hits|None, path, date}].

    Reads <tid>.md (run 1) and every <tid>.<tag>.md (runN, revN, fallbackN, ...). The list keeps run 1
    first then the others in meta-date order (for the existing run1 → last figure cell). Dates come from
    the `<!-- live-run: {...} -->` comment; latest_verdict() picks the newest by that date.
    """
    files = []
    base = live_dir / f"{tid}.md"
    if base.is_file():
        meta = run_meta(base.read_text(errors="replace"))
        files.append((0, str(meta.get("date", "")), base.name, base, "run1"))
    others = []
    for p in sorted(live_dir.glob(f"{tid}.*.md")):
        text = p.read_text(errors="replace")
        meta = run_meta(text)
        others.append((str(meta.get("date", "")), p.name, p, meta.get("tag") or p.stem.rsplit(".", 1)[-1]))
    files += [(1, d, name, p, tag) for d, name, p, tag in
              [(o[0], o[1], o[2], o[3]) for o in sorted(others, key=lambda o: (o[0], o[1]))]]
    runs = []
    for n, (_, date, _, p, label) in enumerate(files, start=1):
        v = md_verdict(p.read_text(errors="replace"))
        hits = None if v is None else list(v["hits"])
        extra = verdicts.get(tid, {}).get(n)
        if extra is not None:
            hits = (hits or []) + extra
        runs.append({"label": label, "hits": hits, "path": p, "date": date})
    if not runs and verdicts.get(tid, {}).get(1) is not None:
        runs.append({"label": "run1", "hits": list(verdicts[tid][1]), "path": None, "date": ""})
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
        lv, lp, lf = latest_verdict(runs), latest_primary_verdict(runs), latest_fallback_verdict(runs)
        st = lambda r: "none" if r is None or r["hits"] is None else ("hit" if r["hits"] else "clean")
        latest, primary, fallback = st(lv), (_mark(lp) if lp else "no data"), (_mark(lf) if lf else "no fallback")
        latest_mark = _mark(lv) if lv else "no data"
        if live != OK and "clean" in (first, last, st(lv)) and "hit" not in (first, last, st(lv)):
            fig, first, last = "no data", "none", "none"  # a clean verdict without a live run is not evidence
            latest, primary, fallback, latest_mark = "none", "no data", "no fallback", "no data"
        rows.append({"id": tid, "live": live, "figure": fig, "cost": round(sum(_usd(c) for c in mine), 6),
                     "calls": len(mine), "is_live": live == OK, "run1": first, "latest": latest, "runs": len(runs),
                     "primary": primary, "fallback": fallback, "latest_mark": latest_mark})
    return rows


def _with_map_phase(calls: list[dict], root: Path | None) -> list[dict]:
    """Copy live calls, setting `phase` from the tracked map when it has the key (map wins over a cost-log tag)."""
    phases = load_phases(root) if root is not None else None
    if phases is None:
        return calls
    out = []
    for c in calls:
        cc = dict(c)
        ph = phases.get(phase_key(c))
        if ph is not None:
            cc["phase"] = ph
        out.append(cc)
    return out


def phase_costs(evidence: list[dict], cost_log: list[dict], root: Path | None = None) -> dict[str, tuple[int, float]] | None:
    """{phase: (live calls, usd)} when the phase map or any line carries a `phase`; None if neither does.

    Same merge rule as the totals. The map (docs/evidence/live/phase-ledger.jsonl) is the source of phase when present;
    `--cost-log` / in-line `phase` are used only for a call the map does not name, or when the map is absent.
    """
    calls = _with_map_phase(live_calls(evidence, cost_log), root)
    if not any("phase" in e for e in calls):
        return None
    out: dict[str, list] = {}
    for c in calls:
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
    ph = phase_costs(evidence, extra, root)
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


def changelog_06_state(root: Path) -> dict:
    """Real state of the 6 Dec changelog file: exists or not, and how many HH:MM log lines it has."""
    p = root / "docs" / "changelog" / "2026-12-06.md"
    if not p.is_file():
        return {"exists": False, "log_lines": 0, "path": "docs/changelog/2026-12-06.md"}
    n = sum(1 for line in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if re.match(r"^\d{2}:\d{2} ", line))
    return {"exists": True, "log_lines": n, "path": "docs/changelog/2026-12-06.md"}


def _load_sources_fn(root: Path):
    """Load `_sources` from root/engine/figure_guard.py, or None if it cannot be imported."""
    import importlib.util
    p = root / "engine" / "figure_guard.py"
    if not p.is_file():
        return None
    name = f"_gw_fg_probe_{abs(hash(str(p.resolve())))}"
    root_s = str(root.resolve())
    inserted = root_s not in sys.path
    if inserted:
        sys.path.insert(0, root_s)
    try:
        spec = importlib.util.spec_from_file_location(name, p)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        fn = getattr(mod, "_sources", None)
        return fn if callable(fn) else None
    except Exception:
        return None
    finally:
        sys.modules.pop(name, None)
        if inserted:
            try:
                sys.path.remove(root_s)
            except ValueError:
                pass


class _ProbeCtx:
    """Synthetic context for the 110/10/120 probe: 120 lives only in an earlier result and ctx.input."""

    def __init__(self):
        self.results = {"calc": {"plant_total_h": 120}}
        self.input = {"plant_total_h": 120}
        self.checks = {}


def _figure_is_sourced(fig: str, sources) -> bool | None:
    """True when `fig` is treated as an allowed source."""
    try:
        from lib.common import unsupported_figures
        return fig not in [str(x) for x in unsupported_figures(fig, *sources)]
    except Exception:
        try:
            blob = json.dumps(sources, default=str)
        except TypeError:
            return None
        return fig in blob


def _probe_sources_behaviour(root: Path) -> bool | None:
    """True (open) if a figure that appears only in an earlier result / ctx.input is accepted as sourced.

    Mirrors CC's 110/10/120 regression (engine/test_figure_guard.py): given is {110, 10}; 120 is only
    in ctx.results['calc'] and ctx.input. Closed when 120 is not accepted as a source.
    """
    fn = _load_sources_fn(root)
    if fn is None:
        return None
    given = [{"operating_h": 110, "idle_h": 10}]
    try:
        sources = fn(_ProbeCtx(), given)
    except Exception:
        return None
    return _figure_is_sourced("120", sources)


def _regression_test_present(root: Path) -> bool:
    """Fallback: CC's 110/10/120 regression test, or tests/test_step_figure_wiring.py, is in the tree."""
    if (root / "tests" / "test_step_figure_wiring.py").is_file():
        return True
    for rel in ("engine/test_figure_guard.py", "tests/test_figure_guard.py"):
        p = root / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if "test_model_sum_equal_to_an_earlier_code_figure_is_flagged" in text:
            return True
        if "120" in text and "110" in text and "unsupported_figures" in text:
            return True
    return False


def figure_guard_sources_open(root: Path) -> tuple[bool | None, str]:
    """Whether `_sources` still treats earlier results and/or ctx.input as sources (Claude item 1).

    Prefers a behavioural probe of `_sources` (not docstring wording: the closed form still mentions
    `ctx.input` and `earlier` to say they no longer count). Falls back to the presence of CC's
    110/10/120 regression test (or tests/test_step_figure_wiring.py) only if the import fails.
    Returns (open, path) where path is 'behaviour', 'test-presence', or 'unavailable'.
    open is True (still open), False (closed), or None (could not tell).
    """
    probed = _probe_sources_behaviour(root)
    if probed is not None:
        return probed, "behaviour"
    if _regression_test_present(root):
        return False, "test-presence"
    return None, "unavailable"


def _detect_path_phrase(path: str) -> str:
    if path == "behaviour":
        return ("detected by behavioural probe of `_sources` "
                "(110/10 given; 120 only in an earlier result and `ctx.input`)")
    if path == "test-presence":
        return ("detected by presence of the 110/10/120 regression test "
                "(import of `_sources` failed)")
    return f"detected by {path}"


def collect_raw(root: Path) -> str:
    """Brief section 4 raw command output (local only, no model calls, no network)."""
    def run(cmd: str, timeout: int) -> str:
        try:
            p = subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True, text=True, timeout=timeout)
            out = (p.stdout or "") + (("\nstderr:\n" + p.stderr) if p.stderr else "")
            if not out.endswith("\n"):
                out += "\n"
            if p.returncode != 0:
                out += f"exit code: {p.returncode}\n"
            return out
        except subprocess.TimeoutExpired as e:
            out = (e.stdout or "") if isinstance(e.stdout, str) else (e.stdout or b"").decode()
            return (out + f"\n[timed out after {timeout}s]\n")

    blocks = []
    cmds = [
        ("git log refs/heads/engine --oneline -- | head -40", 30),
        ("uv run pytest -q 2>&1 | tail -5", 300),
        ("sh scripts/demo_smoke.sh 2>&1 | tail -8", 180),
    ]
    for cmd, to in cmds:
        body = run(cmd, to)
        tick = "```"
        while tick in body:
            tick += "`"
        blocks.append(f"## `{cmd}`\n\n{tick}\n{body if body.endswith(chr(10)) else body + chr(10)}{tick}\n")
    return "\n".join(blocks)


def _tool_and_cost_sections(root: Path, date: str | None, cost_log: Path | None) -> list[str]:
    """The data tables also used by build_report, as a list of markdown lines (no heading)."""
    # Reuse build_report and drop its title block so the STATUS has a single heading.
    text = build_report(root, date, cost_log)
    lines = text.splitlines()
    # skip title + intro until the first ##
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return lines[i:]
    return lines


def status_tool_and_cost_sections(root: Path, rows: list[dict], date: str | None, cost_log: Path | None) -> list[str]:
    """STATUS tool table: latest primary and fallback in separate columns; then USD / phase / evidence from build_report."""
    L = ["## Per tool (18 catalog tools)", "",
         "| Tool id | Live run | Latest primary | Fallback | Cost USD |",
         "|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| `{r['id']}` | {r['live']} | {r.get('primary', 'no data')} | {r.get('fallback', 'no fallback')} | {r['cost']:.6f} |")
    live_n = sum(1 for r in rows if r["is_live"])
    hit1 = sum(1 for r in rows if r["run1"] == "hit")
    clean_latest = sum(1 for r in rows if r["latest"] == "clean")
    nodata = sum(1 for r in rows if r["latest"] == "none" and r["run1"] == "none")
    L += ["", f"{len(rows)} tools: {live_n} with live run evidence; {hit1} with a run-1 figure hit; "
          f"{clean_latest} clean on their latest run (fallback counts when it is the latest); "
          f"{nodata} with no figure data.", ""]
    # USD total, phase table, evidence paths from build_report (skip its tool table, whose figure cell stays run1 → last)
    rest = _tool_and_cost_sections(root, date, cost_log)
    for i, line in enumerate(rest):
        if line.startswith("## USD total"):
            return L + rest[i:]
    return L + rest


def cross_tool_notes(rows: list[dict]) -> list[str]:
    """Tools still open: latest run is ❌ (fallback counts when it is the latest), or live evidence is missing.

    An earlier ❌ that was superseded by a later clean run is not listed. The figure cell may still show
    run1 → latest for the data table; Not done uses latest_verdict() only.
    """
    out = []
    for r in rows:
        if r.get("latest") == "hit":
            out.append(f"`{r['id']}`: latest {r.get('latest_mark') or r['figure']}; "
                       f"latest primary {r.get('primary', 'no data')}; fallback {r.get('fallback', 'no fallback')}")
        elif not r["is_live"]:
            out.append(f"`{r['id']}`: live {r['live']}; figure check {r['figure']}")
    return out


def build_status(root: Path, date: str | None = None, cost_log: Path | None = None,
                 raw: str | None = None) -> str:
    """Morning STATUS (brief 4 Dec section 4; CEO 5 Dec 05:15): Decisions needed, Done and verified, Not done, then data."""
    date = date or dt.date.today().isoformat()
    evidence = read_jsonl(root / "docs" / "evidence" / "live-runs.jsonl")
    extra = read_jsonl(cost_log)
    rows = tool_rows(root, evidence, extra)
    live_n = sum(1 for r in rows if r["is_live"])
    hit1 = sum(1 for r in rows if r["run1"] == "hit")
    clean_latest = sum(1 for r in rows if r["latest"] == "clean")
    ev = evidence_rows(root)
    fg, fg_path = figure_guard_sources_open(root)
    c06 = changelog_06_state(root)

    L = [f"# STATUS, {date} (Europe/Berlin)", "",
         "Generated by `scripts/status_report.py --status` from files only (no model calls, no network). "
         "Every figure and date below is computed from the ledger, the phase map, the evidence files, or the raw commands.",
         ""]

    # ---- Decisions needed ----
    L += ["## Decisions needed", ""]
    decisions = []
    if fg is True:
        decisions.append(
            "**Figure guard sources** (Claude review on GitHub commits `ccca3a5` and `edeb2e2`, still open): "
            "`engine/figure_guard.py` `_sources` still counts earlier step results and `ctx.input` as sources, so model "
            "arithmetic that matches an earlier code figure can pass clean (seen on `site-gate.labour-and-plant-records`). "
            "The requested fix is to check each draft only against that step's `given`. Assigned to Change-claims "
            "(plus the 110/10/120 test, due 06:30 Berlin) for Platform to merge. This tree still has the open form "
            f"({_detect_path_phrase(fg_path)})."
        )
    if c06["exists"]:
        decisions.append(
            f"**2026-12-06 changelog file**: `{c06['path']}` exists on this tree with {c06['log_lines']} `HH:MM` log "
            "line(s). Claude asked that this future-day file be deleted now, and that the first seat working on 6 Dec "
            "create it; `scripts/check_changelog.py` must not require a future day's file."
        )
    if not decisions:
        L.append("None at generation time. Closed items are listed under Done and verified.")
    else:
        for i, d in enumerate(decisions, start=1):
            L.append(f"{i}. {d}")
    L.append("")

    # ---- Done and verified ----
    L += ["## Done and verified", ""]
    done_lines = []
    if not c06["exists"]:
        done_lines.append(
            f"`{c06['path']}` is absent on this tree (the early future-day file was removed; the first seat on 6 Dec "
            "creates it). E1 evidence paths are 4 Dec and 5 Dec only, and both are required only when those files should exist."
        )
    if fg is False:
        done_lines.append(
            "C1: `engine/figure_guard.py` `_sources` checks drafts only against the step's `given` "
            f"(Claude item 1 closed on this tree; {_detect_path_phrase(fg_path)})."
        )
    done_lines.append(
        f"{live_n} of {len(rows)} catalog tools have live-run evidence; {clean_latest} are clean on their latest run; "
        f"{hit1} had a run-1 figure hit."
    )
    # Path-exists tasks, with C1 held back while the sources item is open (file existence is not that review).
    held = set()
    if fg is True:
        held.add("C1")
    if c06["exists"]:
        held.add("E1")
    proven = [e for e in ev if e["state"] == "exists" and e["task"].split()[0] not in held]
    if proven:
        items = ", ".join(f"{e['task'].split()[0]} (`{'`, `'.join(e['paths'])}`)" for e in proven)
        done_lines.append(
            "Evidence paths found (this is path existence, not a claim that every review item is closed): " + items + "."
        )
    for i, line in enumerate(done_lines, start=1):
        L.append(f"{i}. {line}")
    L.append("")

    # ---- Not done ----
    L += ["## Not done", ""]
    not_done = []
    if fg is True:
        not_done.append(
            "C1 figure-guard sources: `_sources` still includes earlier step results and `ctx.input`. "
            "The Change-claims fix is not on this tree. After it lands, mock-run all 18 tools and live re-run any whose "
            f"verdict flips (Platform). ({_detect_path_phrase(fg_path)})."
        )
    if c06["exists"]:
        not_done.append(
            f"`{c06['path']}` is still present ({c06['log_lines']} `HH:MM` log line(s)); deleting the early 6 Dec file is not done."
        )
    missing = [e for e in ev if e["state"] == "missing"]
    for e in missing:
        not_done.append(
            f"{e['task']}: missing evidence path(s) — found {e['found']}/{e['total']} "
            f"(`{'`, `'.join(e['paths'])}`)."
        )
    for line in cross_tool_notes(rows):
        not_done.append(line)
    if not not_done:
        L.append("Nothing in the file-backed checks is open at generation time.")
    else:
        for i, line in enumerate(not_done, start=1):
            L.append(f"{i}. {line}")
    L.append("")

    L += status_tool_and_cost_sections(root, rows, date, cost_log)
    if raw:
        L += ["", "## Raw output (brief section 4)", "", raw.rstrip(), ""]
    if not L[-1].endswith("") and L[-1] != "":
        L.append("")
    text = "\n".join(L)
    if not text.endswith("\n"):
        text += "\n"
    return text


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="STATUS report data: per-tool live/figure/cost table, USD total, evidence paths.")
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--out", type=Path, default=None, help="also write the Markdown to this file")
    p.add_argument("--date", default=None, help="heading date (default: today)")
    p.add_argument("--cost-log", type=Path, default=None, help="optional second cost-log file, merged with Platform's dedupe rule")
    p.add_argument("--status", action="store_true",
                   help="write the morning STATUS (Decisions needed / Done and verified / Not done, then the data tables)")
    p.add_argument("--raw", action="store_true",
                   help="with --status, append raw git log / pytest / demo_smoke output (local commands only)")
    a = p.parse_args(argv)
    root = a.root.resolve()
    raw = collect_raw(root) if (a.status and a.raw) else None
    text = build_status(root, a.date, a.cost_log, raw=raw) if a.status else build_report(root, a.date, a.cost_log)
    sys.stdout.write(text if text.endswith("\n") else text + "\n")
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text if text.endswith("\n") else text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
