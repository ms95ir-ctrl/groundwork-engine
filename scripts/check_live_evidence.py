#!/usr/bin/env python3
"""Checker for B1 (live run of all catalog tools). Standard library only; reads evidence, calls nothing.

    python scripts/check_live_evidence.py [--root DIR] [--expected-total USD] [--tol 1e-9] [--max-usd 2] [--tools 18]

Reads <root>/catalog/*/*.yaml (the `id:` line), <root>/docs/evidence/live-runs.jsonl and <root>/docs/evidence/live/.
Prints one PASS/FAIL line per check with its evidence; exits 1 on any FAIL, 0 otherwise.

Ledger fields: the 6 tracked fields are LEDGER_KEYS in scripts/live_all.py
("tool_id", "mode", "model", "tokens", "usd", "ts"), the format pinned by tests/test_live_all.py.
Draft file name: docs/evidence/live/<tool id>.md with the full id, i.e. <dept>.<tool>.md.
Figure verdict marker in a draft: a line "- unsupported_figures: none" or "- unsupported_figures: [...]"
(the engine verdict written by live_all.py, next to "- Figure check: ...").
"""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
import json
import re
import sys
from pathlib import Path

LEDGER_KEYS = ("tool_id", "mode", "model", "tokens", "usd", "ts")
VERDICT = re.compile(r"^- unsupported_figures: (none|\[.*\])\s*$", re.M)
CATALOG_ID = re.compile(r"^id:\s*['\"]?([\w.\-]+)['\"]?\s*$", re.M)


def catalog_ids(root: Path) -> list[str]:
    ids = []
    for p in sorted((root / "catalog").glob("*/*.yaml")):
        m = CATALOG_ID.search(p.read_text(encoding="utf-8"))
        if m:
            ids.append(m.group(1))
    return sorted(ids)


def read_ledger(path: Path) -> tuple[list[tuple[int, dict]], list[str]]:
    lines, bad = [], []
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            lines.append((n, json.loads(raw)))
        except json.JSONDecodeError as e:
            bad.append(f"line {n}: not JSON ({e.msg})")
    return lines, bad


def _usd(e: dict) -> float:
    try:
        return float(e.get("usd") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _key(e: dict) -> tuple:
    return (str(e.get("ts", "")), str(e.get("tool_id", "")), int(e.get("tokens") or 0), round(_usd(e), 12))


def _dec(e: dict) -> Decimal:
    try:
        return Decimal(str(e.get("usd") if e.get("usd") is not None else 0))
    except (InvalidOperation, ValueError):
        return Decimal(0)


def _phase_rows(root: Path) -> list[dict] | None:
    p = root / "docs/evidence/live/phase-ledger.jsonl"
    if not p.is_file():
        return None
    rows = []
    for raw in p.read_text(encoding="utf-8").splitlines():
        try:
            rows.append(json.loads(raw))
        except json.JSONDecodeError:
            continue
    return rows


def _load_phases(root: Path) -> dict | None:
    p = root / "docs/evidence/live/phase-ledger.jsonl"
    if not p.is_file():
        return None
    out = {}
    for raw in p.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(raw)
        except json.JSONDecodeError:
            continue
        out[_key(e)] = str(e.get("phase") or "unknown")
    return out


def check(root: Path, expect_usd: float | None, tol: float, max_usd: float, n_tools: int) -> list[tuple[bool, str, str]]:
    out: list[tuple[bool, str, str]] = []
    ids = catalog_ids(root)
    ledger, bad = read_ledger(root / "docs/evidence/live-runs.jsonl")
    live = [(n, e) for n, e in ledger if e.get("mode") == "live"]
    # B coverage counts only B-phase lines when the tracked phase map exists (docs/evidence/live/phase-ledger.jsonl,
    # scripts/phase_ledger.py): A1/A2/A3 transcript calls logged under a tool id are not a B1 run of that tool.
    phases = _load_phases(root)
    b_live = live if phases is None else [(n, e) for n, e in live if _key(e) in phases and phases[_key(e)].upper().startswith("B")]
    live_ids = {e.get("tool_id") for _, e in b_live}
    draft_dir = root / "docs/evidence/live"

    # 1 coverage
    no_line = [t for t in ids if t not in live_ids]
    no_draft = [t for t in ids if not (draft_dir / f"{t}.md").is_file()]
    ok = len(ids) == n_tools and not no_line and not no_draft
    out.append((ok, "1 coverage", f"catalog tools={len(ids)} (expected {n_tools}); "
                f"counted lines: {'all live lines (no phase map)' if phases is None else f'B-phase live lines only ({len(b_live)} of {len(live)})'}; "
                f"file name = <dept>.<tool>.md; "
                f"without a live ledger line: {no_line or 'none'}; without docs/evidence/live/<id>.md: {no_draft or 'none'}"))

    # 2 total USD and the 6 fields. With --expected-total: the ledger sum must equal it within tol. Without it no
    # fixed figure is assumed: the exact ledger sum (Decimal over the usd values as written) is reported, and if the
    # phase map docs/evidence/live/phase-ledger.jsonl exists it must agree with the ledger exactly (same lines, same
    # USD sum); per-phase sums are printed.
    total = sum(_usd(e) for _, e in ledger)
    live_total = sum(_usd(e) for _, e in live)
    exact = sum((_dec(e) for _, e in ledger), Decimal(0))
    missing = [f"line {n} ({e.get('tool_id', '?')}): missing {[k for k in LEDGER_KEYS if k not in e]}"
               for n, e in ledger if any(k not in e for k in LEDGER_KEYS)]
    fields = (f"required fields {list(LEDGER_KEYS)}; lines missing a field: {missing or 'none'}; "
              f"unreadable: {bad or 'none'}")
    if expect_usd is not None:
        which = ("all lines" if abs(total - expect_usd) <= tol else
                 "live lines only" if abs(live_total - expect_usd) <= tol else
                 "neither exactly; sum(all) rounded to 6 dp matches" if round(total, 6) == round(expect_usd, 6) else "neither")
        ok = abs(total - expect_usd) <= tol and not missing and not bad
        out.append((ok, "2 total usd + fields",
                    f"lines={len(ledger)} sum(all)={total!r} sum(live)={live_total!r} expected={expect_usd!r} tol={tol!r} "
                    f"-> expected figure matches: {which}; {fields}"))
    else:
        agree, note = True, "no phase map (docs/evidence/live/phase-ledger.jsonl): ledger sum reported only"
        pm = _phase_rows(root)
        if pm is not None:
            pm_sum = sum((_dec(e) for e in pm), Decimal(0))
            unmapped = [n for n, e in ledger if phases is not None and _key(e) not in phases]
            by_phase: dict[str, Decimal] = {}
            for e in pm:
                ph = str(e.get("phase") or "unknown")
                by_phase[ph] = by_phase.get(ph, Decimal(0)) + _dec(e)
            agree = len(pm) == len(ledger) and pm_sum == exact and not unmapped
            note = (f"phase map lines={len(pm)} sum={pm_sum} -> {'agrees' if agree else 'DISAGREES'} with the ledger; "
                    f"ledger lines without a phase: {unmapped or 'none'}; by phase: "
                    + ", ".join(f"{k} {v}" for k, v in sorted(by_phase.items())))
        ok = agree and not missing and not bad
        out.append((ok, "2 total usd + fields",
                    f"lines={len(ledger)} ledger sum exact={exact} (live {sum((_dec(e) for _, e in live), Decimal(0))}); "
                    f"no expected total given; {note}; {fields}"))

    # 3 per-line cap
    over = [f"line {n} ({e.get('tool_id')}): usd {e.get('usd')}" for n, e in live if _usd(e) > max_usd]
    out.append((not over, "3 live usd <= cap", f"live lines={len(live)} max usd={max((_usd(e) for _, e in live), default=0)!r} "
                f"cap={max_usd}; over: {over or 'none'}"))

    # 4 figure verdict in every draft
    drafts = sorted(p for p in draft_dir.glob("*.md") if p.name.lower() != "readme.md"
                    and "." in p.stem) if draft_dir.is_dir() else []
    # a draft is named <dept>.<tool>[.<tag>].md; hand-kept notes without a dot (figure-verdicts.md) are not drafts
    lacking, flagged = [], []
    for p in drafts:
        m = VERDICT.search(p.read_text(encoding="utf-8"))
        if not m:
            lacking.append(p.name)
        elif m.group(1) != "none":
            flagged.append(f"{p.stem}={m.group(1)}")
    out.append((bool(drafts) and not lacking, "4 figure verdict",
                f"drafts={len(drafts)} marker='- unsupported_figures: none|[...]'; lacking: {lacking or 'none'}; "
                f"with findings: {flagged or 'none'}"))

    # 5 distinct live tool ids
    extra = sorted(t for t in live_ids if t not in ids)
    detail = "; ".join(f"{t}: lines {[n for n, e in b_live if e.get('tool_id') == t]}, "
                       f"usd {sum(_usd(e) for _, e in b_live if e.get('tool_id') == t)!r}" for t in extra)
    ok = len(live_ids) == len(ids) + len(extra) and not [t for t in ids if t not in live_ids]
    out.append((ok, "5 distinct live tool ids", f"distinct={len(live_ids)} catalog covered={len(set(ids) & live_ids)} "
                f"not in catalog: {extra or 'none'}{' (' + detail + ')' if detail else ''}"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--expected-total", "--expect-usd", dest="expect_usd", type=float, default=None,
                    help="ledger USD total to require (tol applies); omit to report the exact sum and check the phase map")
    ap.add_argument("--tol", type=float, default=1e-9)
    ap.add_argument("--max-usd", type=float, default=2.0)
    ap.add_argument("--tools", type=int, default=18)
    a = ap.parse_args(argv)
    results = check(Path(a.root), a.expect_usd, a.tol, a.max_usd, a.tools)
    for ok, name, ev in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {ev}")
    fails = sum(1 for ok, _, _ in results if not ok)
    print(f"{len(results) - fails} PASS, {fails} FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
