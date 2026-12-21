"""Compare the weekly demo render to the spec's Exact output.

Normalisation (only this):
- Strip a trailing newline on the whole block and rstrip each line.
- The Exact-output heading says 'Photo references this week (7 items' while
  the same block lists eight photo lines and Input C has eight rows. Rewrite
  that heading in the expected text to '(8 items' before comparing. The
  renderer prints 8 from the data (catalog ASSUMPTION).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _load import load  # noqa: E402

calc = load("weekly-progress-report", "calc.py", "sg_weekly_exact_calc")
SPEC = Path(__file__).resolve().parents[3] / "specs" / "site-gate" / "weekly-progress-report.md"


def exact_output(text: str) -> str:
    start = text.index("### Exact output")
    i = text.index("```text", start)
    body = text[i + 7 :]
    body = body[body.index("\n") + 1 :]
    return body[: body.index("```")].strip("\n")


def normalise(s: str) -> list[str]:
    return [ln.rstrip() for ln in s.strip("\n").splitlines()]


def test_demo_report_matches_exact_output():
    expected = normalise(exact_output(SPEC.read_text()))
    expected = [
        ln.replace("Photo references this week (7 items", "Photo references this week (8 items")
        for ln in expected
    ]
    got = normalise(calc.run_demo()["report"])
    assert got == expected
