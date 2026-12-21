"""Independent cross-check of meeting-room.decision-trail (owner: Info-search seat).

Procurement seat. calc.py and fixtures/demo.json are an unchanged copy:
  branch seat/info-search/engine, tip b5e6af8 (calc.py last changed in d335560, 2026-12-03 02:23:02 +0100)
Recomputes every age in calendar days (as-of 2026-06-15 minus document date), the counts, the days-since figures and the
'not found' row from the spec's own input documents and output table, and asserts (a) the spec's printed output follows from
its stated rules and (b) the copied calc agrees. Fictional project (Helmsford Riverside Cycle Bridge); synthetic data.
Classification and the status paragraph are agent steps: only their figures, dates, ids and verbatim quotes are checked.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "meeting-room" / "decision-trail.md"
TEXT = SPEC.read_text()
_s = importlib.util.spec_from_file_location("procurement_xc_dt_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_dt_calc"] = calc
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

ASOF = date(2026, 6, 15)
INPUT = TEXT[TEXT.index("### Input (synthetic, complete)"):TEXT.index("### Output (exactly")]
OUT = TEXT[TEXT.index("### Output (exactly"):TEXT.index("### Existing Groundwork")]


def spec_docs():
    """id -> (date string used by the spec's table, quoted text). The register row has two dates; the table uses the status-updated one."""
    out = {}
    for m in re.finditer(r"\*\*(RCB-[A-Z-]+\d+)\*\*,([^\n]*)\n\n> (.+?)\n", INPUT):
        dates = re.findall(r"20\d\d-\d\d-\d\d", m.group(2))
        out[m.group(1)] = {"dates": dates, "text": m.group(3)}
    return out


DOCS = spec_docs()


def spec_rows():
    rows = []
    for m in re.finditer(r"^\| (20\d\d-\d\d-\d\d) \| (\d+) \| (.+?) \| (RCB-[A-Z-]+\d+) \| \"(.+)\" \|$", OUT, re.M):
        rows.append({"date": m.group(1), "age": int(m.group(2)), "cls": m.group(3), "id": m.group(4), "quote": m.group(5)})
    return rows


ROWS = spec_rows()


def age(d):
    return (ASOF - date.fromisoformat(d)).days


def theirs():
    return calc.build_trail(DEMO["documents"], DEMO["classification"], DEMO["as_of"])


def test_spec_input_documents_equal_the_copied_fixture():
    assert list(DOCS) == [d["id"] for d in DEMO["documents"]] and len(DOCS) == 5
    for d in DEMO["documents"]:
        s = DOCS[d["id"]]
        assert " ".join(s["text"].split()) == " ".join(d["text"].split()), d["id"]
        assert d["date"] in s["dates"], d["id"]                       # fixture date is one of the dates the spec states for that document
    assert DOCS["RCB-REG-SUB-044"]["dates"] == ["2026-03-18", "2026-03-20"] and DEMO["documents"][3]["date"] == "2026-03-20"
    assert DEMO["as_of"] == "2026-06-15" and "As-of date used for every age: **2026-06-15**" in TEXT


def test_spec_output_follows_from_its_own_rules():
    assert [r["id"] for r in ROWS] == list(DOCS) and len(ROWS) == 5
    for r in ROWS:
        assert r["date"] in DOCS[r["id"]]["dates"] and r["age"] == age(r["date"]), r["id"]          # age = as-of minus date, calendar days
        assert r["quote"] in DOCS[r["id"]]["text"], r["id"]                                           # every quote is a verbatim span of its own document
    assert [r["age"] for r in ROWS] == [104, 97, 95, 87, 82]
    assert [r["date"] for r in ROWS] == sorted(r["date"] for r in ROWS)                              # chronological
    assert "Date check (calendar days to 2026-06-15): 2026-03-03 \u2192 104; 2026-03-10 \u2192 97; 2026-03-12 \u2192 95; 2026-03-20 \u2192 87; 2026-03-25 \u2192 82." in OUT
    # counts
    cls = [r["cls"] for r in ROWS]
    n_in_principle = sum(c.startswith("In-principle agreement") for c in cls)
    n_accepted = sum(c == "Submittal accepted" for c in cls)
    n_intent = sum(c.startswith("Statement of intent") for c in cls)
    assert (len(ROWS), n_in_principle, n_accepted, n_intent) == (5, 1, 1, 1)
    assert "Counts (code): 5 documents on the trail, 1 in-principle agreement, 1 accepted method statement, 0 written instructions, 1 statement of intent" in OUT
    assert "Days since the in-principle agreement: 97. Days since the method statement was accepted: 87." in OUT
    assert [r["age"] for r in ROWS if r["cls"].startswith("In-principle")] == [97] and [r["age"] for r in ROWS if r["cls"] == "Submittal accepted"] == [87]
    # no instruction document in the file -> the 'Written instruction: not found' row
    assert "Written instruction: **not found**" in OUT and "| \u2014 | \u2014 | Written instruction | not found |" in OUT
    assert "No site instruction, engineer's instruction, or variation order in the file mentions Pier 2 soffit scaffold or MS-P2-ACC-03." in INPUT


def test_their_calc_produces_the_independent_figures():
    t = theirs()
    assert t["failed"] == []
    assert [(r["date"], r["age_days"], r["class_label"], r["id"], r["quote"]) for r in t["rows"]] == [(r["date"], r["age"], r["cls"], r["id"], r["quote"]) for r in ROWS]
    assert t["counts"] == {"documents": 5, "in_principle": 1, "accepted_ms": 1, "instructions": 0, "statements_of_intent": 1, "not_found": 1}
    assert (t["days_since_in_principle"], t["days_since_ms_accepted"]) == (97, 87)
    assert t["not_found"] == [{"class": "instruction", "label": "Written instruction", "result": "not found"}]
    assert t["missing_sources"] == ["instruction"]       # no instruction in the file: calc says so
    line = calc.counts_line(t)
    for s in ("5 documents on the trail", "1 in-principle agreement", "1 accepted method statement", "0 written instructions", "1 statement of intent",
              "Days since the in-principle agreement: 97", "Days since the method statement was accepted: 87"):
        assert s in line, s


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
WORDING_AND_AMBIGUITY = [
    ("wording", "specs/meeting-room/decision-trail.md:107 vs calc.counts_line",
     "spec: '1 statement of intent that sits next to the qualification in the minutes'; calc: '1 statement of intent.' (the statement of intent is an email, RCB-EML-0188, not the minutes)",
     "same count (1); spec's trailing clause is agent wording and is also factually loose"),
    ("ambiguity", "…md:84-86 vs 103",
     "the submittal register row carries two dates (received 2026-03-18, status updated 2026-03-20); the trail and ages use 2026-03-20, and no rule says which date a register row is dated by",
     "calc takes the fixture's single 'date' (2026-03-20); with 2026-03-18 the age would be 89, not 87"),
    ("ambiguity", "…md:107 Counts (code)", "'1 accepted method statement' and '1 in-principle agreement' are counted by class from the agent's classification; the spec does not say what code does when the classification and the document disagree",
     "calc validates id, class name and quote only (calc.py build_trail)"),
]


def test_inventory_is_real():
    assert NUMBER_MISMATCHES == []
    assert age("2026-03-18") == 89 and age("2026-03-20") == 87
    assert "that sits next to the qualification in the minutes" in TEXT
    assert "next to the qualification" not in calc.counts_line(theirs())
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
