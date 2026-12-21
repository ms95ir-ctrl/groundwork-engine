"""Reproduces the synthetic demo numbers of spec PR #55 / v2 exactly."""
import importlib.util, json, pathlib
import pytest

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_tracker_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s); _s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

ACTIONS = [
    {"id": "12.1", "owner": "Contractor", "due": "2026-05-11", "quote": "Contractor to issue the revised MEWP method statement for Pier 2 by 2026-05-11."},
    {"id": "12.2", "owner": "Engineer", "due": "2026-05-18", "quote": "Engineer to confirm the pile-cap bolt layout at Pier 2 by 2026-05-18."},
    {"id": "12.3", "owner": "Employer", "due": "2026-05-25", "quote": "Employer to issue the east berm access dates for June by 2026-05-25."},
    {"id": "12.4", "owner": "Contractor", "due": "2026-06-01", "quote": "Contractor to close out NCR-0014 (edge protection on the east berm) by 2026-06-01."},
]
MATCHES = {
    "12.1": {"doc_id": "RCB-EML-0240", "date": "2026-05-10", "quote": "Please find attached the revised MEWP method statement for Pier 2, issued today in response to Action 12.1 of Progress Meeting 12.", "completes": True},
    "12.2": {"doc_id": "RCB-LET-0031", "date": "2026-05-20", "quote": "We confirm the pile-cap bolt layout at Pier 2 is as shown on drawing RCB-STR-221 Rev C, in response to Action 12.2.", "completes": True},
    "12.4": {"doc_id": "RCB-NCR-0014", "date": "2026-06-15", "quote": "status open, target close 2026-05-20", "completes": False},
}
ASOF = DEMO["as_of"]


def rows(decisions=None):
    return {r["id"]: r for r in calc.compute_rows(ACTIONS, MATCHES, ASOF, decisions)}


def test_before_chair():
    r = rows()
    assert r["12.1"]["days_vs_due"] == -1 and r["12.1"]["days_vs_due_text"] == "1 day early"
    assert r["12.2"]["days_vs_due"] == 2 and r["12.2"]["days_vs_due_text"] == "2 days late"
    assert r["12.3"]["overdue_days"] == 21
    assert r["12.4"]["overdue_days"] == 14   # not 26: NCR target date is not the due date
    assert r["12.1"]["status"] == r["12.2"]["status"] == "Candidate \u2014 awaiting chair"
    assert r["12.3"]["status"] == r["12.4"]["status"] == "Open \u2014 evidence not found"
    c = calc.counts(list(r.values()))
    assert (c["extracted"], c["candidates"], c["candidates_early"], c["candidates_late"]) == (4, 2, 1, 1)
    assert (c["open"], c["open_overdue"], c["closed"]) == (2, 2, 0)
    assert c["overdue_days"] == [21, 14]


def test_sort_overdue_first():
    ids = [x["id"] for x in calc.compute_rows(ACTIONS, MATCHES, ASOF)]
    assert ids[:2] == ["12.3", "12.4"]


@pytest.mark.parametrize("d121,d122,closed,late,overdue", [
    ("confirm", "confirm", 2, 1, [21, 14]),
    ("confirm", "reject", 1, 0, [28, 21, 14]),
    ("reject", "confirm", 1, 1, [35, 21, 14]),
    ("reject", "reject", 0, 0, [35, 28, 21, 14]),
])
def test_chair_combinations(d121, d122, closed, late, overdue):
    r = rows({"12.1": d121, "12.2": d122})
    c = calc.counts(list(r.values()))
    assert c["closed"] == closed and c["closed_late"] == late
    assert c["open_overdue"] == len(overdue) and c["overdue_days"] == overdue


def test_reject_values():
    assert rows({"12.1": "reject"})["12.1"]["overdue_days"] == 35
    assert rows({"12.2": "reject"})["12.2"]["overdue_days"] == 28
    assert rows({"12.1": "confirm"})["12.1"]["status"] == "Closed"
    assert rows({"12.2": "confirm"})["12.2"]["status"] == "Closed late"


def test_unparseable_due_no_overdue_invented():
    a = [{"id": "6.4", "owner": "Contractor", "due": "asap", "quote": "watched daily"}]
    r = calc.compute_rows(a, {}, ASOF)[0]
    assert r["status"] == "Open \u2014 due date not found" and r["overdue_days"] is None
    assert calc.parse_due("next Friday") is None and calc.parse_due("w/c 11 May") is None
    assert calc.parse_due("2026-02-30") is None


def test_cited_text_bound_to_document():
    m = DEMO["minutes"]
    docs = DEMO["documents"]
    good = [{"action_id": "12.1", "doc_id": "RCB-EML-0240", "quote": MATCHES["12.1"]["quote"]}]
    res = calc.check_cited_text(ACTIONS, good, m, docs)
    assert len(res["actions"]) == 4 and "12.1" in res["matches"] and not res["dropped"]
    # quote that exists in ANOTHER document (joined-haystack trap) must fail
    bad = [{"action_id": "12.1", "doc_id": "RCB-EML-0240", "quote": MATCHES["12.2"]["quote"]}]
    res = calc.check_cited_text(ACTIONS, bad, m, docs)
    assert "12.1" not in res["matches"] and res["dropped"][0]["reason"].endswith("RCB-EML-0240")
    # short quotes are checked too
    short = [{"action_id": "12.1", "doc_id": "RCB-EML-0240", "quote": "Pier 3"}]
    assert not calc.check_cited_text(ACTIONS, short, m, docs)["matches"]
    # invented action quote dropped
    fake = [{"id": "12.9", "owner": "X", "due": "2026-06-01", "quote": "Contractor to paint the bridge."}]
    assert calc.check_cited_text(fake, [], m, docs)["dropped"][0]["kind"] == "action"


def test_item_6_4_is_not_an_action():
    # demo fixtures list exactly 4 actions; 6.4 appears only as discussion text
    assert "Item 6.4" in DEMO["minutes"]["text"] and len(ACTIONS) == 4


def test_count_line_before_chair():
    c = calc.counts(list(rows().values()))
    line = calc.count_line(c, "RCB-MOM-0012", "2026-05-04", ASOF)
    assert line == ("Meeting RCB-MOM-0012 (2026-05-04). Tracked as of 2026-06-15. Counts (code): "
                    "4 actions extracted; 2 with candidate evidence (1 early, 1 late); "
                    "0 closed (the chair has not confirmed yet); 2 open and overdue (21, 14 days).")
