"""Independent cross-check of meeting-room.minutes-action-tracker (Info-search seat).

Procurement seat. Their calc.py and fixtures are an unchanged copy; nothing here edits them.
Expected figures and dates are derived here from the spec's own text
(specs/meeting-room/minutes-action-tracker.md "Synthetic demo"): actions, due dates, evidence
dates and the as-of date are parsed from the spec's quoted blocks, and every day count is
recomputed with date ordinals. Not copied from their tests.

Source of the imported files (unchanged):
  branch seat/info-search/engine
  tip   c84f21469aab7b315cb52035e66f74c82a69a47f (2026-12-03 02:24:35 +0100 Europe/Berlin)
  calc.py last changed in f36294aa5942e16b04c9ccff33fa47f86b9fc2d3 (2026-12-03 02:16:27 +0100 Europe/Berlin)
Fictional project (Helmsford Riverside Cycle Bridge). Synthetic example dates (May-June 2026).
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "meeting-room" / "minutes-action-tracker.md"
_s = importlib.util.spec_from_file_location("procurement_xc_mat_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)


def iso(s: str) -> date:
    return date.fromisoformat(s)


def ord_days(later: str, earlier: str) -> int:
    return iso(later).toordinal() - iso(earlier).toordinal()


def spec() -> dict:
    t = SPEC.read_text()
    demo = t[t.index("## Synthetic demo"):t.index("### Existing Groundwork data")]
    as_of = re.search(r"As-of date for the rerun: \*\*(\d{4}-\d{2}-\d{2})\*\*", demo).group(1)
    actions = [{"id": m.group(1), "owner": m.group(2), "due": m.group(4), "quote": m.group(2) + m.group(3) + m.group(4) + "."}
               for m in re.finditer(r"> Action (\d+\.\d+) — (\w+)( to .*? by )(\d{4}-\d{2}-\d{2})\.", demo)]
    docs = {m.group(1): m.group(2) for m in re.finditer(r"\*\*(RCB-(?:EML|LET)-\d+)\*\*, (\d{4}-\d{2}-\d{2}),", demo)}
    out_t = demo[demo.index("### Output"):]
    rows = {}
    for m in re.finditer(r"^\| (12\.\d) \| \".*?\" \| (\w+) \| (\d{4}-\d{2}-\d{2}) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \|$", out_t, re.M):
        rows[m.group(1)] = {"owner": m.group(2), "due": m.group(3), "evidence": m.group(4), "days": m.group(6),
                            "status": m.group(7), "overdue": m.group(8), "line": t[:t.index(m.group(0))].count("\n") + 1}
    counts_line = re.search(r"^Meeting RCB-MOM-0012 .*$", out_t, re.M).group(0)
    return {"as_of": as_of, "actions": actions, "docs": docs, "rows": rows, "counts_line": counts_line, "demo": demo, "out": out_t, "text": t}


S = spec()
BUNDLE = json.loads((HERE / "fixtures/demo.json").read_text())
PROP = json.loads((HERE / "fixtures/demo_proposals.json").read_text())


def theirs(decisions=None):
    chk = calc.check_cited_text(PROP["read_minutes"]["actions"], PROP["match_replies"]["matches"], BUNDLE["minutes"], BUNDLE["documents"])
    rows = calc.compute_rows(chk["actions"], chk["matches"], BUNDLE["as_of"], decisions)
    return chk, rows, {r["id"]: r for r in rows}


def independent(decisions=None):
    """Statuses and day counts from the spec's rules only."""
    decisions = decisions or {}
    res = {}
    evidence = {"12.1": S["docs"]["RCB-EML-0240"], "12.2": S["docs"]["RCB-LET-0031"]}   # 12.3 none; 12.4 open NCR row is not close-out evidence
    for a in S["actions"]:
        i, due = a["id"], a["due"]
        if i in evidence:
            d = ord_days(evidence[i], due)
            dec = decisions.get(i)
            if dec == "confirm":
                res[i] = {"status": "closed", "days": d, "overdue": None}
            elif dec == "reject":
                res[i] = {"status": "open", "days": d, "overdue": ord_days(S["as_of"], due)}
            else:
                res[i] = {"status": "candidate", "days": d, "overdue": None}
        else:
            res[i] = {"status": "open", "days": None, "overdue": ord_days(S["as_of"], due)}
    return res


def test_spec_inputs_parse_and_fixtures_match():
    assert S["as_of"] == "2026-06-15" and len(S["actions"]) == 4
    assert [a["due"] for a in S["actions"]] == ["2026-05-11", "2026-05-18", "2026-05-25", "2026-06-01"]
    assert S["docs"] == {"RCB-EML-0240": "2026-05-10", "RCB-LET-0031": "2026-05-20"}
    assert BUNDLE["as_of"] == S["as_of"] and BUNDLE["minutes"]["date"] == "2026-05-04"
    ours = {a["id"]: (a["owner"], a["due"], a["quote"]) for a in S["actions"]}
    theirs_ = {a["id"]: (a["owner"], a["due"], a["quote"]) for a in PROP["read_minutes"]["actions"]}
    assert ours == theirs_
    assert {d["id"]: d["date"] for d in BUNDLE["documents"] if d["id"] != "RCB-NCR-0014"} == S["docs"]


def test_spec_stated_outputs_follow_from_its_own_rules():
    ind = independent()
    r = S["rows"]
    # Date check line (spec L98), recomputed independently
    assert ord_days("2026-05-11", "2026-05-10") == 1 and ord_days("2026-05-20", "2026-05-18") == 2
    assert ord_days("2026-06-15", "2026-05-25") == 21 and ord_days("2026-06-15", "2026-06-01") == 14
    assert ord_days("2026-06-15", "2026-05-18") == 28                       # spec L96 (chair rejects 12.2)
    assert r["12.1"]["days"] == "1 day early" and ind["12.1"]["days"] == -1
    assert r["12.2"]["days"] == "2 days late" and ind["12.2"]["days"] == 2
    assert r["12.3"]["overdue"] == "21" and ind["12.3"]["overdue"] == 21
    assert r["12.4"]["overdue"] == "14" and ind["12.4"]["overdue"] == 14
    assert r["12.1"]["overdue"] == r["12.2"]["overdue"] == "—"
    assert [r[k]["due"] for k in sorted(r)] == [a["due"] for a in S["actions"]]
    # Counts sentence: 4 extracted; 2 candidates (1 early, 1 late); 2 open not found, both overdue; 0 closed
    cand = [k for k, v in ind.items() if v["status"] == "candidate"]
    opn = [k for k, v in ind.items() if v["status"] == "open"]
    assert (len(ind), len(cand), sum(ind[k]["days"] < 0 for k in cand), sum(ind[k]["days"] > 0 for k in cand), len(opn),
            sum(v["status"] == "closed" for v in ind.values())) == (4, 2, 1, 1, 2, 0)
    for needle in ("4 actions extracted", "2 with candidate evidence (1 early, 1 late)", "2 open with evidence not found, both overdue", "0 closed"):
        assert needle in S["counts_line"]
    # Scenario sentence (spec L94): confirm 12.1 and 12.2 -> 2 closed (1 late), 2 open and overdue
    sc = independent({"12.1": "confirm", "12.2": "confirm"})
    assert sum(v["status"] == "closed" for v in sc.values()) == 2 and sum(v["days"] > 0 for v in sc.values() if v["status"] == "closed") == 1
    assert sum(1 for v in sc.values() if v["status"] == "open" and v["overdue"]) == 2


def test_their_calc_produces_the_independent_figures():
    ind = independent()
    chk, rows, by = theirs()
    assert chk["dropped"] == []                          # every quote verified against its own document
    assert len(rows) == 4
    for i, v in ind.items():
        if v["status"] == "candidate":
            assert by[i]["status"] == "Candidate — awaiting chair" and by[i]["days_vs_due"] == v["days"] and by[i]["overdue_days"] is None
        else:
            assert by[i]["status"] == "Open — evidence not found" and by[i]["overdue_days"] == v["overdue"] and by[i]["days_vs_due"] is None
    assert by["12.1"]["days_vs_due_text"] == "1 day early" and by["12.2"]["days_vs_due_text"] == "2 days late"
    c = calc.counts(rows)
    assert (c["extracted"], c["candidates"], c["candidates_early"], c["candidates_late"], c["open"], c["open_overdue"],
            c["open_evidence_not_found"], c["closed"]) == (4, 2, 1, 1, 2, 2, 2, 0)
    assert c["overdue_days"] == [21, 14]
    # NCR open row is NOT close-out evidence (spec L92)
    assert by["12.4"]["status"] == "Open — evidence not found" and by["12.4"]["overdue_days"] == 14


def test_chair_scenarios_match_the_spec_and_independent_recompute():
    sc = {"12.1": "confirm", "12.2": "confirm"}
    ind = independent(sc)
    _, rows, by = theirs(sc)
    assert by["12.1"]["status"] == "Closed" and by["12.2"]["status"] == "Closed late"
    c = calc.counts(rows)
    assert (c["closed"], c["closed_late"], c["open_overdue"]) == (2, 1, 2) and c["closed"] == sum(v["status"] == "closed" for v in ind.values())
    rej = {"12.1": "confirm", "12.2": "reject"}
    ind = independent(rej)
    _, rows, by = theirs(rej)
    assert by["12.2"]["status"] == "Open — match rejected by chair" and by["12.2"]["overdue_days"] == ind["12.2"]["overdue"] == 28
    assert by["12.2"]["evidence_doc"] == "RCB-LET-0031"          # the late letter stays listed as evidence (spec L96)


def test_item_6_4_and_unparseable_due_dates_invent_no_figure():
    a = [{"id": "6.4", "owner": "Contractor", "due": "asap", "quote": "river levels would be watched daily"}]
    row = calc.compute_rows(a, {}, "2026-06-15")[0]
    assert row["due"] is None and row["overdue_days"] is None and "due date not found" in row["status"]   # spec L65
    assert calc.parse_due("next Friday") is None and calc.parse_due("2026-02-30") is None


def test_quote_bound_to_the_cited_document():
    bad = [dict(PROP["match_replies"]["matches"][0], doc_id="RCB-LET-0031")]       # quote from EML-0240 cited against LET-0031
    out = calc.check_cited_text(PROP["read_minutes"]["actions"], bad, BUNDLE["minutes"], BUNDLE["documents"])
    assert out["matches"] == {} and out["dropped"][0]["reason"] == "cited text not in RCB-LET-0031"


# ---- inventory of differences (passing; not xfail). Each entry is re-verified in the last test ----
ORDER_AND_AMBIGUITY = [
    ("spec vs its own rules (ORDER, not a number)", "specs/meeting-room/minutes-action-tracker.md:40 vs 89-92",
     "step 4 says 'sort (overdue first)' but the printed table lists 12.1, 12.2, 12.3, 12.4 (overdue rows last)",
     "calc.py compute_rows sorts overdue first: 12.3 (21), 12.4 (14), 12.1, 12.2 (follows the rule text, not the table)"),
    ("ambiguity", "…md:85 vs calc.py count_line",
     "'2 open with evidence not found, both overdue' (counts open-not-found separately from candidates)",
     "'2 open and overdue (21, 14 days)'; the open-not-found count is not printed (calc.counts has it as open_evidence_not_found=2)"),
]
WORDING = [
    ("wording", "…md:85 vs calc.py count_line", "'0 closed (the chair has not confirmed yet)' comes after the open clause",
     "calc prints it before the open clause: '…(1 early, 1 late); 0 closed (the chair has not confirmed yet); 2 open and overdue (21, 14 days).'"),
    ("wording", "…md:89-90 vs calc.py", "status 'Candidate — awaiting chair'; text '1 day early' / '2 days late'", "identical strings (no diff)"),
    ("wording", "…md:91 'Candidate evidence: not found' / 'not found as closed' (12.4)", "two different not-found phrases in the table",
     "calc has one status 'Open — evidence not found' and carries the NCR row as evidence_doc with completes=false"),
]


def test_inventory_is_real_and_has_no_number_diff():
    chk, rows, by = theirs()
    assert [r["id"] for r in rows] == ["12.3", "12.4", "12.1", "12.2"] != [a["id"] for a in S["actions"]]
    line = calc.count_line(calc.counts(rows), "RCB-MOM-0012", "2026-05-04", "2026-06-15")
    assert "2 open and overdue (21, 14 days)" in line and "both overdue" not in line
    assert line.index("0 closed (the chair has not confirmed yet)") < line.index("2 open and overdue")
    assert by["12.4"]["evidence_doc"] == "RCB-NCR-0014"
    assert "sort (overdue first)" in S["text"]
    assert S["rows"] and list(S["rows"]) == ["12.1", "12.2", "12.3", "12.4"]
