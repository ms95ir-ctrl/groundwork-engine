"""Compare the labour-and-plant demo render to the spec's Exact output.

Normalisation (only this):
- Strip a trailing newline on the whole block and rstrip each line.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _load import load  # noqa: E402

calc = load("labour-and-plant-records", "calc.py", "sg_labour_exact_calc")
SPEC = Path(__file__).resolve().parents[3] / "specs" / "site-gate" / "labour-and-plant-records.md"


def exact_output(text: str) -> str:
    start = text.index("### Exact output")
    i = text.index("```text", start)
    body = text[i + 7 :]
    body = body[body.index("\n") + 1 :]
    return body[: body.index("```")].strip("\n")


def normalise(s: str) -> list[str]:
    return [ln.rstrip() for ln in s.strip("\n").splitlines()]


def test_demo_register_matches_exact_output():
    expected = normalise(exact_output(SPEC.read_text()))
    got = normalise(calc.run_demo()["report"])
    assert got == expected


def test_c2_flag_in_demo():
    """Spec section 8 (~lines 216-220): C2 when register totals agree with the weekly progress totals."""
    out = calc.run_demo()
    assert "agrees_with_weekly" in [f["code"] for f in out["flags"]]
    assert "C2  Register labour 1,184 h and plant 110 + 10 h agree with" in out["report"]
    assert "the weekly progress totals from the same dailies." in out["report"]
