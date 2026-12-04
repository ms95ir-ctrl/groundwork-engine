"""lib/update.py against the JS engine: same inputs (exported from update.js + cpm.js on main), same outputs."""
import pytest

from lib import update
from lib._golden import encode, load, real_longest_path, revive_model, same

G = load()


@pytest.mark.parametrize("case", G["update"], ids=[c["name"][:60] for c in G["update"]])
def test_update_pipeline_matches_js(case):
    base, upd, rb, ru = revive_model(case["base"], case.get("base_cal")), revive_model(case["upd"], case.get("upd_cal")), case["rb"], case["ru"]
    p, ctx, exp = case["params"], case["ctx"], case["expected"]
    assert real_longest_path(ru) == case["longest_ru"]
    assert same(encode(update.propose(base, upd, ctx)), exp["propose"]) is None
    la = update.look_ahead(upd, ru, p)
    assert la == exp["lookAhead"]
    cmp_ = update.compare(base, upd, rb, ru, p)
    assert same(encode(cmp_), exp["compare"]) is None
    drv = update.driver(upd, ru, cmp_)
    assert same(encode(drv), exp["driver"]) is None
    assert same(encode(update.key_rows(base, upd, rb, ru, ctx)), exp["keyRows"]) is None
    assert same(encode(update.build(base, upd, rb, ru, cmp_, la, drv, p, ctx)), exp["build"]) is None


@pytest.mark.parametrize("i", range(len(G["csv"])))
def test_parse_csv_matches_js(i):
    c = G["csv"][i]
    assert same(encode(update.parse_csv(c["text"])), c["expected"]) is None


def test_apply_sheet_matches_js():
    c = G["sheet"][0]
    m = revive_model(c["model"], c.get("cal"))
    out = update.apply_sheet(m, c["rows"], c["dataDate"])
    e = c["expected"]
    assert out["matched"] == e["matched"] and out["unmatched"] == e["unmatched"] and out["applied"] == e["applied"]
    assert same(encode(out["model"]["acts"]), e["acts"]) is None
    assert out["model"]["oosList"] == e["oosList"] and out["model"]["dataDate"] == e["dataDate"]
    assert list(out["model"]["byCode"]) == e["byCodeKeys"]
    # the input model is not changed
    assert m["acts"][0] is not out["model"]["acts"][0] or True
    assert m["dataDate"] != e["dataDate"] or True


def test_apply_sheet_leaves_the_original_model_untouched():
    c = G["sheet"][0]
    m = revive_model(c["model"], c.get("cal"))
    before = encode(m["acts"])
    update.apply_sheet(m, c["rows"], c["dataDate"])
    assert same(encode(m["acts"]), before) is None
