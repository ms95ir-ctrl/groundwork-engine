"""A model 'not given' / missing id must not stop calculate: join on code-derived ids (5 Dec).

Reproduces the llama-3.3-70b fallback2 failure on contracts.change-register, where gather,
normalise and study all verified but study (and normalise) wrote change_id/action/of as
'not given', and calculate then failed. Synthetic data only; no model call.
"""
import json

from engine.contract import RunContext
from lib import common as C

cr = C.load("change-register", "calc")
FIX = lambda tool: C.HERE / tool / "fixtures"

# The live fallback2 normalise + study drafts (ids and placeholders only; figures as the model wrote them).
FALLBACK_NORMALISE = {
    "desk_date": "2026-03-20", "timezone": "Europe/Berlin", "example_dates": True,
    "candidates": [
        {"change_id": "not given",
         "description": "access to the west bank is now limited to four hours a day",
         "sources": [{"id": "C-044", "date": "16 February 2026", "ref": "letter C-044"}],
         "quantity": "four hours a day", "unit": "not given", "item_code": "not given", "clause_label": "not given"},
        {"change_id": "not given",
         "description": "install an additional 40 m of DN1200 concrete pipe at the west outfall",
         "sources": [{"id": "ENG-012", "date": "12 February 2026", "ref": "Instruction ENG-012"}],
         "quantity": "40", "unit": "m", "item_code": "PIPE-1200", "clause_label": "not given"},
        {"change_id": "not given",
         "description": "six trial pits on the west bank",
         "sources": [{"id": "MOM-014", "date": "13 February 2026", "ref": "Progress meeting 14"}],
         "quantity": "six", "unit": "not given", "item_code": "PIT-TRIAL", "clause_label": "not given"},
    ],
}
FALLBACK_STUDY = {"rows": [{"change_id": "not given", "action": "not given", "of": "not given"}]}


def _llm_override(tool_dir, **prompt_text):
    base = C.canned_llm(tool_dir)

    def _llm(name, data):
        if name in prompt_text:
            return prompt_text[name]
        return base(name, data)
    return _llm


def test_repair_keeps_valid_unique_ids():
    cands = json.loads((FIX("change-register") / "canned" / "normalise.json").read_text())["candidates"]
    out = cr.repair_candidates(cands)
    assert [c["change_id"] for c in out] == ["CR-001", "CR-002", "CR-003"]
    assert [c["quantity"] for c in out] == ["40", "6", None]


def test_repair_fills_only_missing_and_colliding_ids():
    cands = [
        {"change_id": "CR-007", "description": "a", "sources": [], "quantity": "1", "unit": "m", "item_code": "PIPE-1200"},
        {"change_id": "not given", "description": "b", "sources": [], "quantity": "1", "unit": "m", "item_code": "PIPE-1200"},
        {"change_id": "CR-007", "description": "c", "sources": [], "quantity": "1", "unit": "m", "item_code": "PIPE-1200"},
        {"change_id": "", "description": "d", "sources": [], "quantity": "1", "unit": "m", "item_code": "PIPE-1200"},
    ]
    out = cr.repair_candidates(cands)
    assert [c["change_id"] for c in out] == ["CR-007", "CR-001", "CR-002", "CR-003"]


def test_repair_does_not_invent_a_quantity_from_a_number_word():
    out = cr.repair_candidates(FALLBACK_NORMALISE["candidates"])
    six = next(c for c in out if "trial pits" in c["description"])
    assert six["quantity"] == "six"          # left as written; not turned into 6
    assert cr._dec(six["quantity"]) is None  # so calculate will not price this row


def test_repair_uses_code_read_iso_dates_and_drops_placeholder_fields():
    dates = {"C-044": "2026-02-16", "ENG-012": "2026-02-12", "MOM-014": "2026-02-13"}
    rates = cr.load_rates((FIX("change-register") / "rates.csv").read_text())
    out = cr.repair_candidates(FALLBACK_NORMALISE["candidates"], source_dates=dates, rates=rates)
    assert [s["date"] for c in out for s in c["sources"]] == ["2026-02-16", "2026-02-12", "2026-02-13"]
    west = next(c for c in out if c["sources"][0]["id"] == "C-044")
    assert west["item_code"] is None and west["unit"] is None and west["clause_label"] == ""
    assert west["quantity"] == "four hours a day"  # not a placeholder, not invented as a number


def test_fallback_not_given_ids_calculate_the_pipe_row_only():
    """The live failure: every change_id is 'not given', and _per_day used to KeyError on the first row."""
    rates = (FIX("change-register") / "rates.csv").read_text()
    prod = (FIX("change-register") / "productivity.csv").read_text()
    dates = {"C-044": "2026-02-16", "ENG-012": "2026-02-12", "MOM-014": "2026-02-13"}
    res = cr.calculate_register(FALLBACK_NORMALISE["candidates"], rates, prod, source_dates=dates)
    ids = [r["change_id"] for r in res["rows"]]
    assert ids == ["CR-001", "CR-002", "CR-003"]
    assert "not given" not in ids
    pipe = next(r for r in res["rows"] if r["amount_eur"])
    assert pipe["change_id"] == "CR-002"  # second candidate, ENG-012, quantity 40
    assert pipe["amount_eur"] == "34,000.00" and pipe["duration_wd"] == "5.00"
    assert res["total_eur"] == "34,000.00"   # 'six' and 'four hours a day' are not invented as quantities
    assert {r["change_id"] for r in res["rows"] if not r["amount_eur"]} == {"CR-001", "CR-003"}


def test_study_not_given_is_joined_to_code_derived_ids():
    cands = cr.repair_candidates(FALLBACK_NORMALISE["candidates"])
    out = cr.repair_study(FALLBACK_STUDY, cands)
    assert [r["change_id"] for r in out["rows"]] == [c["change_id"] for c in cands] == ["CR-001", "CR-002", "CR-003"]
    assert all(r["action"] == "new" and r["of"] is None for r in out["rows"])


def test_change_register_tool_still_calculates_when_study_and_normalise_say_not_given():
    """Full tool path: the fallback2 drafts must not fail the run, and must use code-derived ids."""
    mod = C.load("change-register", "tool")
    ctx = RunContext(_llm=_llm_override("change-register",
                                        normalise=json.dumps(FALLBACK_NORMALISE),
                                        study=json.dumps(FALLBACK_STUDY)))
    C.with_demo_defaults(ctx, "change-register")
    status, ctx, _ = C.run_steps(mod.ChangeRegister(), ctx, answers={"decision": "pursue"})
    assert status == "done"
    rows = ctx.results["calculate"]["rows"]
    assert [r["change_id"] for r in rows] == ["CR-001", "CR-002", "CR-003"]
    pipe = next(r for r in rows if r["amount_eur"])
    assert pipe["amount_eur"] == "34,000.00" and pipe["duration_wd"] == "5.00"
    assert ctx.results["calculate"]["total_eur"] == "34,000.00"
    study = ctx.results["study"]
    assert [r["change_id"] for r in study["rows"]] == ["CR-001", "CR-002", "CR-003"]
    assert all(r["action"] == "new" for r in study["rows"])
    # source dates on the normalised candidates were filled from the texts in code (ISO)
    dates = {c["sources"][0]["id"]: c["sources"][0]["date"] for c in ctx.results["normalise"]["candidates"]}
    assert dates == {"C-044": "2026-02-16", "ENG-012": "2026-02-12", "MOM-014": "2026-02-13"}
