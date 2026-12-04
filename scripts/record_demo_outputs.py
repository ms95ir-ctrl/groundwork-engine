#!/usr/bin/env python3
"""Record a deterministic mock-mode demo transcript for every catalogued tool.

    uv run python scripts/record_demo_outputs.py          # write or overwrite tools/<dept>/<tool>/demo-output.txt
    uv run python scripts/record_demo_outputs.py --check  # write nothing; exit non-zero if a file is stale or missing
    uv run python scripts/record_demo_outputs.py --protect-existing  # opt-in: do not overwrite the original 5 seat transcripts if they differ

Each tool is run twice in fresh temp dirs with the same default-approve sign-off choices as
tests/test_http_end_to_end.py (shared helper: tests/demo_run.py). The two transcripts must be
byte-identical. Output path is tools/<dept>/<tool>/demo-output.txt (UTF-8, LF, trailing newline).

By default a differing file is overwritten. Pass --protect-existing to skip the original five seat
transcripts (opt-in only). Sign-off answers come from catalog demo_answers, else default-approve
(see tests/demo_run.choose).
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from tests.demo_run import (  # noqa: E402
    PROTECTED, catalog_ids, demo_output_path, run_tool,
)


def live_text(tool_id: str) -> str:
    """Run the tool twice in separate temp dirs; require byte-identical normalised output."""
    texts = []
    for i in range(2):
        with tempfile.TemporaryDirectory(prefix=f"gw-demo-{tool_id.replace('.', '-')}-{i}-") as tmp:
            run = run_tool(tool_id, Path(tmp))
            if run.cost != 0.0:
                raise SystemExit(f"{tool_id}: cost was USD {run.cost}, expected 0 in mock mode")
            if run.status not in ("done", "ended"):
                raise SystemExit(f"{tool_id}: ended with status {run.status}")
            texts.append(run.text)
    if texts[0] != texts[1]:
        raise SystemExit(
            f"{tool_id}: two mock runs were not byte-identical "
            f"({len(texts[0])} vs {len(texts[1])} bytes after normalisation)"
        )
    return texts[0]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true",
                   help="write nothing; diff live output against the files and exit non-zero if stale or missing")
    p.add_argument("--protect-existing", action="store_true",
                   help="opt-in: do not overwrite the original five seat demo-output.txt files when they differ")
    args = p.parse_args(argv)

    stale, missing, written, ok, protected_diff = [], [], [], [], []
    for tool_id in catalog_ids():
        path = demo_output_path(tool_id)
        text = live_text(tool_id)
        if not path.exists():
            missing.append(tool_id)
            if not args.check:
                path.write_text(text, encoding="utf-8")
                written.append(tool_id)
            print(f"MISSING  {tool_id}  {path.relative_to(ROOT)}")
            continue
        existing = path.read_bytes()
        live = text.encode("utf-8")
        if existing == live:
            ok.append(tool_id)
            print(f"OK       {tool_id}")
            continue
        stale.append(tool_id)
        protect = args.protect_existing and tool_id in PROTECTED
        if protect:
            protected_diff.append(tool_id)
            print(f"STALE    {tool_id}  (existing seat demo-output.txt differs; not overwritten; --protect-existing)")
        else:
            print(f"STALE    {tool_id}  {path.relative_to(ROOT)}")
            if not args.check:
                path.write_text(text, encoding="utf-8")
                written.append(tool_id)
                print(f"         wrote new transcript ({len(live)} bytes)")

    print()
    print(f"ok={len(ok)} missing={len(missing)} stale={len(stale)} "
          f"protected_diff={len(protected_diff)} written={len(written)}")
    if args.check and (missing or stale):
        print("check failed:")
        for t in missing:
            print(f"  missing  {t}  {demo_output_path(t).relative_to(ROOT)}")
        for t in stale:
            tag = " (protected by --protect-existing)" if args.protect_existing and t in PROTECTED else ""
            print(f"  stale    {t}{tag}")
        return 1
    if not args.check and protected_diff:
        print("findings (existing seat files not overwritten):")
        for t in protected_diff:
            print(f"  {t}  {demo_output_path(t).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
