"""T6 (5 Dec): one awkward-but-realistic SYNTHETIC fixture per meeting-room tool.

Default fixtures/demo.json (and the 18 demo transcripts) are unchanged. Each variant
is a single JSON file next to the demo fixture and is loaded only by these tests.
Fictional names only. Every asserted date and day-count is produced in calc.py.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).parent
DT = HERE / "decision-trail"
HP = HERE / "handover-pack"
MT = HERE / "minutes-action-tracker"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


dcalc = _load(DT / "calc.py", "mr_trail_calc_t6")
hcalc = _load(HP / "calc.py", "mr_handover_calc_t6")
mcalc = _load(MT / "calc.py", "mr_tracker_calc_t6")


def _fixture(folder: Path, name: str) -> dict:
    return json.loads((folder / "fixtures" / name).read_text())


# ---- decision-trail: in-principle agreement later reversed by a written instruction ----------

def test_decision_trail_reversal_in_later_instruction():
    """A later instruction withdraws the in-principle agreement to omit the scaffold.

    The trail lists both rows in date order. contradiction stays False because a
    written instruction is present (the flag only covers in-principle plus a
    statement of intent with no instruction). days_since_in_principle is still
    the age of the earlier agreement, not of the reversal.
    """
    d = _fixture(DT, "reversed-in-later-instruction.json")
    t = dcalc.build_trail(d["documents"], d["classification"], d["as_of"])
    assert [(r["date"], r["age_days"], r["id"], r["class"]) for r in t["rows"]] == [
        ("2026-03-03", 104, "RCB-EML-0201", "proposal"),
        ("2026-03-10", 97, "RCB-MOM-0014", "in_principle"),
        ("2026-03-25", 82, "RCB-EML-0225", "statement_of_intent"),
        ("2026-04-08", 68, "RCB-SI-0002", "instruction"),
    ]
    assert t["counts"] == {"documents": 4, "in_principle": 1, "accepted_ms": 0,
                           "instructions": 1, "statements_of_intent": 1, "not_found": 0}
    assert t["not_found"] == [] and t["failed"] == [] and t["missing_sources"] == []
    assert t["days_since_in_principle"] == 97
    assert t["days_since_ms_accepted"] is None
    assert t["contradiction"] is False
    assert t["rows"][-1]["quote"].startswith("The soffit access scaffold at Pier 2 is to remain.")


def test_decision_trail_reversal_via_tool(tmp_path):
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm

    d = _fixture(DT, "reversed-in-later-instruction.json")

    class FixtureLlm(Llm):
        def complete(self, name, data, department=None):
            if name == "study":
                return json.dumps({"classification": d["classification"]})
            return super().complete(name, data, department)

    e = Engine(Store(tmp_path / "e.db"), FixtureLlm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e.start("meeting-room.decision-trail",
                  {"topic": d["topic"], "documents": d["documents"], "as_of": d["as_of"]})
    assert e.execute(rid)["status"] == "waiting"
    so = e.detail(rid)["signoffs"][0]
    assert [r["age_days"] for r in so["shows"]["trail"]] == [104, 97, 82, 68]
    assert so["shows"]["not_found"] == []
    assert so["shows"]["contradiction"] is None
    assert "4 documents on the trail, 1 in-principle agreement, 0 accepted method statement, 1 written instructions" in so["shows"]["counts_line"]
    assert "Days since the in-principle agreement: 97." in so["shows"]["counts_line"]


# ---- handover-pack: register status still open, but a close date is filled in ----------------

def test_handover_pack_open_status_with_close_date():
    """RCB-RFI-0088 is still status 'open' after an answer on 2026-05-20 (five days late).

    build_pack treats a filled closed_on as closed even when status was not updated,
    so the row is recently closed (days_late 5) and is not listed as overdue.
    A second RFI with no close date stays open and is overdue 14 days.
    """
    d = _fixture(HP, "open-status-with-close-date.json")
    p = hcalc.build_pack(d["registers"], d["as_of"], d["expected_deliverables"], d["package"])
    assert p["counts"] == {"open": 1, "overdue": 1, "no_due": 0, "pending_decision_no_due": 0,
                           "not_found": 0, "recently_closed": 1}
    closed = p["recently_closed"][0]
    assert closed["id"] == "RCB-RFI-0088"
    assert closed["status"] == "open"
    assert closed["closed_on"] == "2026-05-20"
    assert closed["days_late"] == 5 and closed["days_early"] == 0
    assert closed["register_date_supports_closure"] is True
    assert p["closure_unsupported"] == []
    o = p["open_overdue"][0]
    assert o["id"] == "RCB-RFI-0090" and o["overdue_days"] == 14 and o["age_days"] == 26
    assert p["open_no_due"] == [] and p["not_found"] == []
    ok, bad = hcalc.verify_quotes(p, d["quotes"], d["documents"])
    assert set(ok) == {"RCB-RFI-0088", "RCB-RFI-0090"} and bad == []
    assert hcalc.cover_line(p["counts"], d["package"], d["as_of"]) == (
        "Package TW-P2, as of 2026-06-15. Counts (code): 1 open items, of which 1 overdue; "
        "0 pending decision with no due date; 0 expected document not found; 1 recently closed.")


def test_handover_pack_open_status_with_close_date_via_tool(tmp_path):
    from engine.runner import Engine
    from engine.store import Store
    from models.llm import Llm

    d = _fixture(HP, "open-status-with-close-date.json")
    e = Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = e.start("meeting-room.handover-pack", d)
    assert e.execute(rid)["status"] == "waiting"
    so = e.detail(rid)["signoffs"][0]
    assert [r["id"] for r in so["shows"]["open_overdue"]] == ["RCB-RFI-0090"]
    assert so["shows"]["open_overdue"][0]["overdue_days"] == 14
    assert [r["id"] for r in so["shows"]["recently_closed"]] == ["RCB-RFI-0088"]
    assert so["shows"]["recently_closed"][0]["days_late"] == 5
    assert so["shows"]["not_found"] == []
    assert "1 open items, of which 1 overdue" in so["shows"]["cover_line"]
    titles = [f["title"] for f in e.detail(rid)["findings"]]
    assert any("RCB-RFI-0090 overdue 14 days" in t for t in titles)
    assert not any("RCB-RFI-0088" in t and "overdue" in t for t in titles)
    assert not any("stays closed only if the register date supports it" in t for t in titles)


# ---- minutes-action-tracker: minutes due date vs a later extension --------------------------

def test_minutes_tracker_uses_minutes_due_not_later_extension():
    """Action 15.1 is due 2026-05-11 in the minutes; a later email extends it to 2026-05-25.

    The work is issued on 2026-05-20. Code measures days_vs_due against the minutes
    due date only, so the completion is 9 days late (not 5 days early against the
    extension). Action 15.2 has no evidence and is overdue 28 days. A chair rejection
    of 15.1 would make it overdue 35 days from the minutes due, not 21 from 2026-05-25.
    """
    d = _fixture(MT, "minutes-due-vs-extension.json")
    checked = mcalc.check_cited_text(d["actions"], d["matches"], d["minutes"], d["documents"])
    assert [a["id"] for a in checked["actions"]] == ["15.1", "15.2"]
    assert set(checked["matches"]) == {"15.1"} and checked["dropped"] == []
    assert checked["matches"]["15.1"]["date"] == "2026-05-20"
    assert "2026-05-25" in d["documents"][0]["text"]   # the extension is on file
    rows = {r["id"]: r for r in mcalc.compute_rows(checked["actions"], checked["matches"], d["as_of"])}
    assert rows["15.1"]["due"] == "2026-05-11"
    assert rows["15.1"]["days_vs_due"] == 9 and rows["15.1"]["days_vs_due_text"] == "9 days late"
    assert rows["15.1"]["status"] == "Candidate \u2014 awaiting chair"
    assert rows["15.1"]["overdue_days"] is None
    assert rows["15.2"]["status"] == "Open \u2014 evidence not found"
    assert rows["15.2"]["overdue_days"] == 28
    c = mcalc.counts(list(rows.values()))
    assert (c["extracted"], c["candidates"], c["candidates_early"], c["candidates_late"]) == (2, 1, 0, 1)
    assert (c["open"], c["open_overdue"], c["closed"]) == (1, 1, 0)
    assert c["overdue_days"] == [28]
    line = mcalc.count_line(c, d["minutes"]["id"], d["minutes"]["date"], d["as_of"])
    assert line == ("Meeting RCB-MOM-0015 (2026-05-04). Tracked as of 2026-06-15. Counts (code): "
                    "2 actions extracted; 1 with candidate evidence (0 early, 1 late); "
                    "0 closed (the chair has not confirmed yet); 1 open and overdue (28 days).")
    rejected = {r["id"]: r for r in mcalc.compute_rows(checked["actions"], checked["matches"], d["as_of"], {"15.1": "reject"})}
    assert rejected["15.1"]["status"] == "Open \u2014 match rejected by chair"
    assert rejected["15.1"]["overdue_days"] == 35
    confirmed = {r["id"]: r for r in mcalc.compute_rows(checked["actions"], checked["matches"], d["as_of"], {"15.1": "confirm"})}
    assert confirmed["15.1"]["status"] == "Closed late"
    assert mcalc.counts(list(confirmed.values()))["closed_late"] == 1
