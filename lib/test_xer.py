"""lib/xer.py against the original JS (the earlier JS tools (xer.js), blob 3da3f1a4c05555df7bc7dbd2a038c12dda4ce919).

fixtures/xer_js_expected.json holds, for every synthetic XER text in it, what the ORIGINAL xer.js and cpm.js (byte-identical to
main) produced under node: parsed header/order/tables, the serialised round trip, the whole normalised model (calendars,
activities, relationships, notes, counts, data date, ddNext), and the default cpm run on that model. Inputs are synthetic or
fictional only (generic A/B/C activities and the fictional Northgate Pumping Station). Generator: fixtures/gen_xer_cases.js.
"""
import json
import math
from pathlib import Path

import pytest

from lib import cpm, xer

HERE = Path(__file__).parent
DATA = json.loads((HERE / "fixtures" / "xer_js_expected.json").read_text())
CASES = DATA["cases"]
HELP = DATA["helpers"]


def dump_model(m):
    cals = []
    for k in xer._js_order(m["cals"].keys()):
        c = m["cals"][k]
        cals.append({"key": k, "id": c.id, "name": c.name, "hpd": c.hpd, "week": list(c.week), "nd": c.nd, "source": c.source,
                     "excCount": c.excCount, "d0": c.dates[0] if c.nd else None, "dN": c.dates[c.nd - 1] if c.nd else None,
                     "probe": [c.date(i) for i in (0, 100, 400, 1000, 5000)],
                     "cnt": [c.cnt(x) for x in (m["base"], m["base"] + 200, m["base"] + 777, m["base"] + m["span"])]})
    acts = [{"i": a["i"], "code": a["code"], "name": a["name"], "taskId": a["taskId"], "wbsId": a["wbsId"], "wbs": a["wbs"],
             "calId": a["calId"], "kind": a["kind"], "finMs": a["finMs"], "type": a["type"], "durH": a["durH"], "remH": a["remH"],
             "dur": a["dur"], "rem": a["rem"], "status": a["status"], "statusCode": a["statusCode"], "as": a["as"], "af": a["af"],
             "pct": a["pct"], "cstr": a["cstr"], "nrsrc": a["nrsrc"], "tags": a["tags"], "stored": a["stored"],
             "preds": len(a["preds"]), "succs": len(a["succs"])} for a in m["acts"]]
    keys = ("projId name dataDate ddMin planStart planEnd mustFinish ddNext base span hasStored hasResources oosList afterDD "
            "skippedWbs loeCodes counts notes").split()
    o = {k: m[k] for k in keys}
    o.update(defCalId=m["defCal"].id, cals=cals, acts=acts, rels=m["rels"], byCodeKeys=list(m["byCode"].keys()),
             byTaskKeys=list(m["byTask"].keys()))
    return o


def dump_run(m):
    r = cpm.run(m)
    if "error" in r:
        return {"error": r["error"], "loop": r["loop"]}
    nn = lambda xs: [None if isinstance(x, float) and math.isnan(x) else x for x in xs]
    return {"fin": r["fin"], "start": r["start"], "es": r["es"], "ef": r["ef"], "ls": r["ls"], "lf": r["lf"], "tf": nn(r["tf"]),
            "ff": nn(r["ff"]), "crit": r["crit"], "drv": r["drv"], "longest": cpm.longest_path(r)}


def _drop_none(x):
    """JS JSON.stringify drops undefined keys; treat None-valued keys as absent on both sides."""
    if isinstance(x, dict):
        return {k: _drop_none(v) for k, v in x.items() if v is not None}
    if isinstance(x, list):
        return [_drop_none(v) for v in x]
    return x


def norm(x):
    """JSON round trip so ints/floats compare the way the JS dump does (8.0 == 8); None == undefined."""
    return _drop_none(json.loads(json.dumps(x)))


OK = [c for c in CASES if "error" not in c]
BAD = [c for c in CASES if "error" in c]


@pytest.mark.parametrize("case", OK, ids=[c["name"] for c in OK])
def test_parse_model_and_run_match_original_js(case):
    p = xer.parse_xer(case["xer"])
    assert norm({"header": p["header"], "order": p["order"], "tables": p["tables"]}) == case["parsed"]
    assert xer.serialise(p) == case["roundtrip"]
    m = xer.to_model(p, case["mopts"])
    got, exp = norm(dump_model(m)), _drop_none(case["model"])
    for k in exp:
        assert got[k] == exp[k], (case["name"], k)
    assert norm(dump_run(m)) == _drop_none(case["run"])


@pytest.mark.parametrize("case", BAD, ids=[c["name"] for c in BAD])
def test_errors_match(case):
    with pytest.raises(xer.XerError) as e:
        xer.parse_xer(case["xer"])
    assert e.value.code == case["error"] == "not_xer"


def test_not_text_is_rejected():
    for v in (None, 5):
        with pytest.raises(xer.XerError):
            xer.parse_xer(v)


def test_helpers_match_original_js():
    for s, exp in HELP["pd"]:
        assert xer.pd(s) == exp, s
    for s, exp in HELP["ptime"]:
        assert xer.ptime(s) == exp, s
    for n, exp in HELP["toISO"]:
        assert xer.to_iso(n) == exp
    for n, exp in HELP["dow"]:
        assert xer.dow(n) == exp
    for (s, exp) in HELP["clndr"]:
        got = xer.parse_clndr(s)
        if exp is None:
            assert got is None
        else:
            assert got["week"] == exp["week"] and sorted(got["exc"].items()) == sorted(map(tuple, exp["exc"]))
    for w, exp in HELP["describeWeek"]:
        assert xer.describe_week(w) == exp
    assert {k: 1 for k in xer.HARD} == HELP["HARD"] and xer.CK == HELP["CK"]


def test_original_js_assertions_restated():
    by = {c["name"]: c for c in OK}
    m = xer.to_model(xer.parse_xer(by["wbs_loe_9h"]["xer"]))
    assert m["byCode"]["A"]["dur"] == 10 and "W" not in m["byCode"]
    assert {"nrm.wbs_skipped", "nrm.loe_skipped"} <= {n["code"] for n in m["notes"]}
    m = xer.to_model(xer.parse_xer(by["status_conflict"]["xer"]))
    assert m["byCode"]["A"]["status"] == "cp" and {"nrm.status_conflict", "nrm.status_derived"} <= {n["code"] for n in m["notes"]}
    m = xer.to_model(xer.parse_xer(by["constraint_codes"]["xer"]))
    assert m["byCode"]["A"]["cstr"]["k"] == "SA" and m["byCode"]["B"]["cstr"] is None


def test_docstring_has_source_and_disclaimer():
    assert "3da3f1a4c05555df7bc7dbd2a038c12dda4ce919" in xer.__doc__ and "ported from the earlier JS tools (xer.js)" in xer.__doc__
    assert "not verified against P6" in xer.__doc__
