"""Test helpers: load golden fixtures exported from the JS schedule engine and compare results exactly."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path

from lib.cpm import Calendar, longest_path, run as cpm_run

GOLDEN = Path(__file__).parent / "fixtures" / "golden.json"


def _hook(o):
    if set(o) == {"$n"}:
        return {"Infinity": math.inf, "-Infinity": -math.inf, "NaN": math.nan}[o["$n"]]
    return o


def encode(x):
    """Python result -> the same JSON shape the JS export uses (non-finite numbers tagged), decoded again."""
    def enc(v):
        if isinstance(v, float) and not math.isfinite(v):
            return {"$n": "NaN" if math.isnan(v) else "Infinity" if v > 0 else "-Infinity"}
        if type(v).__name__ == "Calendar":
            return None
        if isinstance(v, dict):
            return {k: enc(w) for k, w in v.items() if type(w).__name__ != "Calendar"}
        if isinstance(v, (list, tuple)):
            return [enc(w) for w in v]
        return v
    return json.loads(json.dumps(enc(x)), object_hook=_hook)


def load():
    return json.loads(GOLDEN.read_text(), object_hook=_hook)


def calendar_from_info(info: dict) -> Calendar:
    """Rebuild Programme's lib.cpm.Calendar from the week, exceptions, base and span exported with the fixture."""
    exc = {int(d): h for d, h in (info.get("exc") or [])}
    return Calendar(list(info["week"]), int(info["base"]), int(info["span"]), exc=exc,
                    id=info.get("id", 1), name=info.get("name") or "5d",
                    hpd=info.get("hpd"), source=info.get("source") or "file")


def revive_model(m, cal_info=None):
    # Work on a copy: the fixtures are module-level and shared, and tests mutate the revived model (e.g. add a loop),
    # which otherwise leaks into every later test on the same case (order-dependent failures under random order).
    m = copy.deepcopy(m)
    info = cal_info or m.get("cal") or m.get("cal_info")
    if info is not None and not isinstance(m.get("defCal"), Calendar):
        m["defCal"] = calendar_from_info(info)
    by: dict = {}
    for a in m["acts"]:
        by.setdefault(a["code"], a)
        # do not attach a["cal"]: JS serialisation dropped it, and cpm.run falls back to model["defCal"]
    m["byCode"] = by
    return m


def same(a, b, path="$"):
    """Exact deep equality: same keys, same values, NaN equals NaN. Returns None or the first difference."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            return f"{path}: keys differ: only-left {sorted(set(a) - set(b))} only-right {sorted(set(b) - set(a))}"
        for k in a:
            r = same(a[k], b[k], f"{path}.{k}")
            if r:
                return r
        return None
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return f"{path}: length {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            r = same(x, y, f"{path}[{i}]")
            if r:
                return r
        return None
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return None
    if isinstance(a, bool) != isinstance(b, bool):
        return f"{path}: {a!r} != {b!r}"
    if a == b:
        return None
    return f"{path}: {a!r} != {b!r}"


# Programme's lib.cpm, used by the golden tests.
real_longest_path = longest_path
real_cpm_run = cpm_run
