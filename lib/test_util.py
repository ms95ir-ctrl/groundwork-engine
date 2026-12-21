"""JS-semantics helpers in lib/util.py against values recorded from node (lib/fixtures/js_semantics.json)."""
import json
import math
from pathlib import Path

import pytest

from lib import util as u

REC = json.loads((Path(__file__).parent / "fixtures" / "js_semantics.json").read_text())


def _v(x):
    return {"NaN": math.nan, "Infinity": math.inf}.get(x, x) if isinstance(x, str) else x


def _eq(a, b):
    return (math.isnan(a) and math.isnan(b)) if isinstance(a, float) and isinstance(b, float) and math.isnan(a) else a == b


@pytest.mark.parametrize("x,want", REC["r"])
def test_math_round(x, want):
    assert _eq(float(u.js_round(_v(x))), float(_v(want)))


@pytest.mark.parametrize("x,want", REC["s"])
def test_number_to_string(x, want):
    assert u.js_str(x) == want


@pytest.mark.parametrize("s,want", REC["pf"])
def test_parse_float(s, want):
    assert _eq(float(u.parse_float(s)), float(_v(want)))


@pytest.mark.parametrize("s,want", REC["tr"])
def test_trim(s, want):
    assert json.dumps(u.js_trim(s), ensure_ascii=False).encode().decode() == json.dumps(json.loads(want), ensure_ascii=False)


@pytest.mark.parametrize("a,b,want", REC["pc"])
def test_pct(a, b, want):
    assert u.pct(a, b) == want


@pytest.mark.parametrize("x,want", REC["r1"])
def test_r1(x, want):
    assert u.r1(x) == want


def test_python_round_would_differ():
    # the reason js_round exists: Python rounds halves to even
    assert round(2.5) == 2 and u.js_round(2.5) == 3 and round(0.5) == 0 and u.js_round(0.5) == 1
