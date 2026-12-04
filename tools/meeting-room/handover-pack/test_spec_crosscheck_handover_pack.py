"""Independent cross-check of meeting-room.handover-pack (owner: Info-search seat).

Procurement seat. calc.py and fixtures/demo.json are an unchanged copy:
  branch seat/info-search/engine, tip b5e6af8 (calc.py last changed in d335560, 2026-12-03 02:23:02 +0100)
Recomputes every age, overdue-day count, sort order, count and early/late figure of the spec's demo from the spec's own five
register CSV blocks (as-of 2026-06-15, calendar days), and asserts (a) the spec's printed output follows from its stated rules
and (b) the copied calc agrees. Fictional project (Helmsford Riverside Cycle Bridge); synthetic data.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "meeting-room" / "handover-pack.md"
TEXT = SPEC.read_text()
_s = importlib.util.spec_from_file_location("procurement_xc_hp_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_hp_calc"] = calc
_s.loader.exec_module(calc)
DEMO = json.loads((HERE / "fixtures" / "demo.json").read_text())

ASOF = date(2026, 6, 15)
INPUT = TEXT[TEXT.index("### Input (synthetic, complete)"):TEXT.index("### Output (exactly")]
OUT = TEXT[TEXT.index("### Output (exactly"):TEXT.index("### Existing Groundwork")]


def csv_after(label):
    i = INPUT.index(label)
    return list(csv.DictReader(io.StringIO(re.search(r"```csv\n(.*?)```", INPUT[i:], re.S).group(1))))


# register -> (rows, issued column, due column)
REG = {"RFI": (csv_after("RFI register"), "issued", "response_required_by"), "NCR": (csv_after("NCR register"), "raised_on", "target_close"),
       "Submittal": (csv_after("Submittal register"), "issued", "review_due"), "Variation proposal": (csv_after("Variation proposal register"), "submitted", "decision_on"),
       "Early warning": (csv_after("Early warning register"), "notified", None)}
CLOSE_COL = {"RFI": "answered_on", "NCR": "closed_on", "Submittal": "closed_on", "Variation proposal": None, "Early warning": "closed_on"}


def d(s):
    return date.fromisoformat(s) if s else None


def independent():
    over, nodue, closed = [], [], []
    for name, (rows, icol, dcol) in REG.items():
        for r in rows:
            issued, due = d(r[icol]), d(r[dcol]) if dcol else None
            cl = d(r[CLOSE_COL[name]]) if CLOSE_COL[name] else None
            if r["status"] == "closed" or cl:
                closed.append({"id": r["id"], "reg": name, "due": due, "closed": cl, "early": (due - cl).days, "late": max(0, (cl - due).days)})
            elif due is None:
                nodue.append({"id": r["id"], "reg": name, "issued": issued, "age": (ASOF - issued).days, "status": r["status"]})
            elif ASOF > due:
                over.append({"id": r["id"], "reg": name, "due": due, "over": (ASOF - due).days, "age": (ASOF - issued).days, "issued": issued})
    over.sort(key=lambda x: (-x["over"], x["id"]))
    return over, nodue, closed


OVER, NODUE, CLOSED = independent()


def spec_table(heading):
    i = OUT.index(heading)
    blk = OUT[i:].split("\n\n")[1]
    return [[c.strip() for c in l.strip("|").split("|")] for l in blk.splitlines()[2:]]


def theirs():
    return calc.build_pack(DEMO["registers"], DEMO["as_of"], DEMO["expected_deliverables"], DEMO["package"])


def test_spec_input_registers_agree_with_the_copied_fixture_on_shared_fields():
    cols = {"RFI": ("issued", "response_required_by", "answered_on"), "NCR": ("raised_on", "target_close", "closed_on"), "Submittal": ("issued", "review_due", "closed_on"),
            "Variation proposal": ("submitted", "decision_on", None), "Early warning": ("notified", None, "closed_on")}
    for name, rows in DEMO["registers"].items():
        spec_rows = REG[name][0]
        ic, dc, cc = cols[name]
        assert [r["id"] for r in rows] == [r["id"] for r in spec_rows], name
        for f, s in zip(rows, spec_rows):
            assert (f["issued"], f["due"], f["closed_on"], f["status"], f["package"]) == (s[ic], (s[dc] or None) if dc else None, (s[cc] or None) if cc else None, s["status"], s["package"]), f["id"]
    assert DEMO["as_of"] == "2026-06-15" and DEMO["package"] == "TW-P2"


def test_spec_output_follows_from_its_own_rules():
    assert [(x["id"], x["due"].isoformat(), x["over"], x["age"]) for x in OVER] == [("RCB-NCR-0014", "2026-05-20", 26, 48), ("RCB-RFI-0061", "2026-06-01", 14, 28), ("RCB-SUB-0077", "2026-06-05", 10, 24)]
    rows = spec_table("**Open and overdue")
    assert [(r[0], r[2], int(r[3]), r[4]) for r in rows] == [(x["id"], x["due"].isoformat(), x["over"], f"{x['age']} (from {x['issued']})") for x in OVER]
    # open, no due date: ages
    assert {x["id"]: x["age"] for x in NODUE} == {"RCB-VOP-0008": 42, "RCB-EW-0003": 61}
    nd = spec_table("**Open, no due date**")
    assert [(r[0], r[2], int(r[3])) for r in nd] == [("RCB-VOP-0008", "2026-05-04", 42), ("RCB-EW-0003", "2026-04-15", 61)]
    # recently closed: answered 1 day early, 0 days late
    assert len(CLOSED) == 1 and (CLOSED[0]["id"], CLOSED[0]["early"], CLOSED[0]["late"]) == ("RCB-RFI-0044", 1, 0)
    assert "0 (1 calendar day early)" in OUT and "| RCB-RFI-0044 | RFI | 2026-04-16 | 2026-04-15 |" in OUT
    # counts
    n_open = len(OVER) + len(NODUE)
    pending = sum(1 for x in NODUE if x["status"] == "pending")
    assert (n_open, len(OVER), pending, len(CLOSED)) == (5, 3, 1, 1)
    assert "**5 open items**, of which **3 overdue**; **1 pending decision** with no due date (aged 42 days); **1 expected document not found**; **1 recently closed RFI** (answered on time)" in OUT
    assert [x["age"] for x in NODUE if x["status"] == "pending"] == [42]
    # date-check sentence
    assert "Date check: 2026-06-15 minus 2026-05-20 = 26; minus 2026-06-01 = 14; minus 2026-06-05 = 10; minus 2026-05-04 = 42; minus 2026-04-15 = 61; minus 2026-04-28 = 48; 2026-04-16 minus 2026-04-15 = 1 day early." in OUT
    # every quote is a verbatim span of its own extract in the input
    for q in re.findall(r"\| \"(.+?)\" \|", OUT):
        flat = " ".join(INPUT.split())
        if not q.startswith("Closed row"):
            assert " ".join(q.split()) in flat, q


def test_their_calc_produces_the_independent_figures():
    p = theirs()
    assert [(r["id"], r["register"], r["due"], r["overdue_days"], r["age_days"]) for r in p["open_overdue"]] == [(x["id"], x["reg"], x["due"].isoformat(), x["over"], x["age"]) for x in OVER]
    assert {r["id"]: (r["age_days"], r["overdue_days"]) for r in p["open_no_due"]} == {"RCB-VOP-0008": (42, None), "RCB-EW-0003": (61, None)}
    assert p["open_not_yet_due"] == []
    c = p["recently_closed"][0]
    assert (c["id"], c["days_early"], c["days_late"], c["closed_on"], c["due"]) == ("RCB-RFI-0044", 1, 0, "2026-04-15", "2026-04-16") and len(p["recently_closed"]) == 1
    assert p["counts"] == {"open": 5, "overdue": 3, "no_due": 2, "pending_decision_no_due": 1, "not_found": 1, "recently_closed": 1}
    assert p["not_found"] == [{"item": "As-built sketch of the east berm platform", "source": "RCB-A-012-01, package start-up note", "result": "not found in the file as of 2026-06-15"}]
    assert p["closure_unsupported"] == []
    ok, bad = calc.verify_quotes(p, DEMO["quotes"], [{"id": k, "text": v} for k, v in {x["id"]: x["text"] for x in DEMO["documents"]}.items()])
    assert bad == [] and len(ok) == 6


def test_cover_line_uses_pending_decision_no_due():
    """Fixed to match specs/meeting-room/handover-pack.md:119 ('1 pending decision with no due date')."""
    p = theirs()
    line = calc.cover_line(p["counts"], DEMO["package"], DEMO["as_of"])
    assert p["counts"]["pending_decision_no_due"] == 1
    assert "1 pending decision with no due date" in line
    assert "2 open with no due date" not in line
    assert line == (
        "Package TW-P2, as of 2026-06-15. Counts (code): 5 open items, of which 3 overdue; "
        "1 pending decision with no due date; 1 expected document not found; 1 recently closed.")


def test_no_due_order_is_age_descending_then_id():
    """No stated spec rule matches the printed VOP-then-EW order; calc keeps age descending, then id (ASSUMPTION in the YAML)."""
    p = theirs()
    assert [r["id"] for r in p["open_no_due"]] == ["RCB-EW-0003", "RCB-VOP-0008"]
    assert [r["age_days"] for r in p["open_no_due"]] == [61, 42]


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []  # cover_line now matches the spec phrase at md:119
WORDING_AND_AMBIGUITY = [
    ("order", "specs/meeting-room/handover-pack.md:133-134 vs calc.py build_pack",
     "spec table 'Open, no due date' lists RCB-VOP-0008 (42 days) then RCB-EW-0003 (61 days); calc sorts open_no_due by age descending, giving EW-0003 then VOP-0008",
     "no stated rule explains the printed order (not by id, type, or register); line 40 is for overdue items only. ASSUMPTION in catalog/meeting-room/handover-pack.yaml: keep age descending, then id"),
    ("ambiguity", "…md:40 vs 121",
     "sort rule is 'overdue first, then due date, then id' in the steps and 'sorted by overdue days, then id' in the heading", "identical on the demo (distinct overdue days); calc sorts (-overdue_days, due, id)"),
    ("ambiguity", "…md:125-127 'Owner on file'",
     "the input CSV snippets have no owner column; the owner values (Contractor, TW-P2; Engineer; Engineer review) appear only in the output",
     "calc takes 'owner' from the fixture (demo.json), which carries owner values not present in the spec's input"),
    ("wording", "…md:119 'Overdue is counted only where a due or target date exists and is before 2026-06-15.'", "calc: overdue if as-of > due (same meaning)", "none"),
    ("wording", "…md:146 'Days late' column", "spec prints '0 (1 calendar day early)'; calc has separate days_late 0 and days_early 1", "same figures"),
]


def test_inventory_is_real():
    p = theirs()
    assert NUMBER_MISMATCHES == []
    assert "1 pending decision with no due date" in calc.cover_line(p["counts"], "TW-P2", "2026-06-15")
    assert [r["id"] for r in p["open_no_due"]] == ["RCB-EW-0003", "RCB-VOP-0008"]          # calc order; the spec prints VOP-0008 first
    assert [x["id"] for x in sorted(NODUE, key=lambda x: x["age"])] == ["RCB-VOP-0008", "RCB-EW-0003"]
    assert all("owner" not in r for rows in REG.values() for r in rows[0])
    assert all(k in ("wording", "ambiguity", "order") for k, *_ in WORDING_AND_AMBIGUITY)
