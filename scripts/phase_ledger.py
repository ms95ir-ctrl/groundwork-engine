#!/usr/bin/env python3
"""Phase map for the tracked ledger (brief B1/B2 coverage): docs/evidence/live/phase-ledger.jsonl.

    python scripts/phase_ledger.py [--cost-log FILE ...]     # default: var/cost-log.jsonl; writes the map

docs/evidence/live-runs.jsonl keeps exactly 6 fields (tests pin them), so it cannot say which brief phase a call
belongs to. This map gives one line per ledger line, keyed by (ts, tool_id, tokens, usd), with the `phase` the
model wrapper wrote into the local cost log (GW_PHASE: B1, B2, A1, A2, A3, ...; "untagged" for a line logged without
a phase, "unknown" if no cost log given has the line). Lines already in the map keep their phase, so a fresh clone
without cost logs can rebuild it without losing anything. Standard library only; calls nothing.
Readers: scripts/check_live_evidence.py and scripts/status_report.py count B coverage only from B-phase lines.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = Path("docs/evidence/live-runs.jsonl")
MAP = Path("docs/evidence/live/phase-ledger.jsonl")


def key(e: dict) -> tuple:
    return (str(e.get("ts", "")), str(e.get("tool_id", "")), int(e.get("tokens") or 0), round(float(e.get("usd") or 0), 12))


def _jsonl(p: Path) -> list[dict]:
    out = []
    if p.is_file():
        for raw in p.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(raw))
            except json.JSONDecodeError:
                pass
    return out


def load_phases(root: Path) -> dict[tuple, str] | None:
    """key -> phase from the tracked map, or None if the map is absent (readers then fall back to all lines)."""
    p = root / MAP
    if not p.is_file():
        return None
    return {key(e): str(e.get("phase") or "unknown") for e in _jsonl(p)}


def is_b(phase: str | None) -> bool:
    return str(phase or "").upper().startswith("B")


def build(root: Path, logs: list[Path]) -> list[dict]:
    known = load_phases(root) or {}
    from_logs = {}
    for lp in logs:
        for e in _jsonl(lp):
            if e.get("mode") == "live":
                from_logs.setdefault(key(e), str(e.get("phase") or "untagged"))
    out = []
    for e in _jsonl(root / LEDGER):
        k = key(e)
        ph = known.get(k) if known.get(k) not in (None, "unknown") else from_logs.get(k, "unknown")
        out.append({"ts": e.get("ts"), "tool_id": e.get("tool_id"), "tokens": e.get("tokens"), "usd": e.get("usd"),
                    "phase": ph})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--cost-log", action="append", default=None)
    a = ap.parse_args(argv)
    root = Path(a.root)
    logs = [Path(x) for x in (a.cost_log or [str(root / "var" / "cost-log.jsonl")])]
    rows = build(root, logs)
    (root / MAP).parent.mkdir(parents=True, exist_ok=True)
    (root / MAP).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    counts = {}
    for r in rows:
        counts[r["phase"]] = counts.get(r["phase"], 0) + 1
    print(f"{root / MAP}: {len(rows)} lines; by phase: {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
