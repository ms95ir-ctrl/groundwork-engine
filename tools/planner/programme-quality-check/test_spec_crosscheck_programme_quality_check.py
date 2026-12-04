"""Independent cross-check of planner.programme-quality-check (Programme seat).

Procurement seat. Their calc.py, cpm_min.py and the CSV fixture are an unchanged copy; nothing here edits them.
This file contains its OWN small working-day CPM (Mon-Fri, no holidays, plan start 2026-03-02) written from the
spec's stated conventions and the spec's input CSV, and recomputes the finish, margin, longest path, every float,
every check count/percentage and the critical-path test. Their calc is then asserted to produce the same values.

Source of the imported files (unchanged):
  branch seat/programme/engine
  commit 074f5759467ac0324577c15134a5c45ead364471 (2026-12-03 02:21:13 +0100 Europe/Berlin)
  (calc.py, cpm_min.py: same commit; tip of the branch when tested)
Thresholds are a researched summary (DCMA-14-style defaults); the paid DCMA manual was not bought or opened.
Fictional project (Northgate Pumping Station). Synthetic example dates.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "planner" / "programme-quality-check.md"
_s = importlib.util.spec_from_file_location("procurement_xc_pqc_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

PLAN_START = date(2026, 3, 2)
KEY_DATE = date(2026, 5, 29)


# ----------------------------- own CPM -----------------------------
def wd_index(d: date) -> int:
    """Working-day index: number of Mon-Fri days from the plan start (0 = plan start)."""
    assert d.weekday() < 5
    weeks, rem = divmod((d - (PLAN_START)).days, 7)
    return weeks * 5 + rem


def wd_date(i: int) -> date:
    weeks, rem = divmod(i, 5)
    return PLAN_START + timedelta(days=weeks * 7 + rem)


def spec_text() -> str:
    return SPEC.read_text()


def spec_csv() -> list[dict]:
    t = spec_text()
    blk = re.search(r"### Input \(15 activities\).*?```\n(id,name.*?)```", t, re.S).group(1)
    return list(csv.DictReader(io.StringIO(blk)))


def parse_network(rows):
    acts, rels = {}, []
    for r in rows:
        acts[r["id"]] = {"dur": int(r["dur_wd"]), "cstr": r["constraint"] or None, "cdate": r["constraint_date"] or None}
        for p in filter(None, r["predecessors"].split(";")):
            m = re.fullmatch(r"([A-Z]+\d+)(FS|SS)([+-]\d+)?", p)
            rels.append((m.group(1), r["id"], m.group(2), int(m.group(3) or 0)))
    return acts, rels


def cpm(acts, rels, extra=None):
    """Forward/backward pass in working-day indices. A milestone occupies [s, s-1]. MSO pins the early start.
    Backward pass: MS12 LF = FNLT date; activities with no successor take the project early finish as LF.
    MSO is not applied backwards (the spec's float figures only follow if it is not)."""
    extra = extra or {}
    dur = {k: v["dur"] + extra.get(k, 0) for k, v in acts.items()}
    order, left = [], dict.fromkeys(acts)
    while left:                                            # simple topological order
        for k in list(left):
            if all(p in order for p, t, *_ in rels if t == k):
                order.append(k); left.pop(k)
    es, ef = {}, {}
    for k in order:
        s = 0
        for p, t, typ, lag in rels:
            if t != k:
                continue
            s = max(s, ef[p] + 1 + lag if typ == "FS" else es[p] + lag)
        if acts[k]["cstr"] == "MSO":
            s = wd_index(date.fromisoformat(acts[k]["cdate"]))
        es[k], ef[k] = s, s + dur[k] - 1
    fin = max(ef.values())
    lf, ls = {}, {}
    for k in reversed(order):
        cands = []
        for p, t, typ, lag in rels:
            if p != k:
                continue
            if typ == "FS":
                cands.append(ls[t] - 1 - lag)
            else:                                           # SS: LS(p) <= LS(t) - lag
                cands.append(ls[t] - lag + dur[k] - 1)
        lf[k] = min(cands) if cands else fin
        if acts[k]["cstr"] == "FNLT":
            lf[k] = min(lf[k], wd_index(date.fromisoformat(acts[k]["cdate"])))
        ls[k] = lf[k] - dur[k] + 1
    tf = {k: ls[k] - es[k] for k in acts}
    # driving path: from the finish, follow the predecessor with the latest early finish
    path, cur = [], max(ef, key=lambda k: (ef[k], k))
    while cur:
        path.append(cur)
        preds = [p for p, t, typ, lag in rels if t == cur]
        cur = max(preds, key=lambda p: ef[p]) if preds else None
    return {"es": es, "ef": ef, "tf": tf, "fin": fin, "path": path[::-1], "ls": ls, "lf": lf}


def pct1(a: int, b: int) -> Decimal:
    return (Decimal(100 * a) / Decimal(b)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


ACTS, RELS = parse_network(spec_csv())
BASE = cpm(ACTS, RELS)
N = len(ACTS)


def theirs():
    return calc.run_fixture(HERE / "fixtures" / "northgate-submitted-quality.csv")


def by_id(res):
    return {c["id"]: c for c in res["checks"]}


# ----------------------------- spec-side numbers -----------------------------
def spec_headline():
    t = spec_text()
    out = t[t.index("### Output (computed)"):]
    m = re.search(r"early finish: \*\*(\S+)\*\*\. Margin to the key date (\S+): \*\*(-?\d+) calendar days\*\*\. Longest path: \*\*(.*?)\*\*\. Checks failed: \*\*(\d+) / (\d+)\*\*", out)
    return {"finish": m.group(1).rstrip("."), "margin": int(m.group(3)), "path": m.group(4).split(" → "),
            "failed": int(m.group(5)), "tested": int(m.group(6))}


def spec_table():
    t = spec_text()
    rows = {}
    for m in re.finditer(r"^\| (\w+) \| (.+?) \| ([\d.]+) \| (\S*) \| (\d+) \| (pass|fail) \|$", t, re.M):
        rows[m.group(1)] = {"result": Decimal(m.group(3)), "unit": m.group(4), "limit": int(m.group(5)), "status": m.group(6)}
    return rows


def spec_findings():
    t = spec_text()
    return {m.group(2): (m.group(1), m.group(3).strip()) for m in re.finditer(r"^- \*\*\[(FAIL|PASS)\] (\w+):\*\* (.*)$", t, re.M)}


def spec_comments():
    t = spec_text()
    blk = t[t.index("Draft comment list"):]
    return [(int(m.group(1)), m.group(2), [x.strip() for x in m.group(3).split(",")], m.group(4))
            for m in re.finditer(r"^\| (\d) \| (\w+) \| (.+?) \| (.+?) \|$", blk, re.M)]


# ----------------------------- tests -----------------------------
def test_spec_input_matches_the_copied_fixture_and_plants_the_stated_defects():
    assert spec_csv() == list(csv.DictReader(open(HERE / "fixtures" / "northgate-submitted-quality.csv")))
    assert N == 15 and len(RELS) == 17
    assert ACTS["A005"]["dur"] == 60                                           # 60-day activity
    assert [r for r in RELS if r[3] < 0] == [("A005", "A007", "SS", -2)]       # negative lag
    assert [r for r in RELS if r[3] == 30] == [("A004", "A006", "FS", 30)]     # 30-working-day lag
    assert not [r for r in RELS if r[0] == "A014" or r[1] == "A014"]           # isolated activity
    assert not [r for r in RELS if r[0] == "A015"] and [r for r in RELS if r[1] == "A015"]   # open-ended design
    assert ACTS["A010"]["cstr"] == "MSO" and ACTS["MS12"]["cstr"] == "FNLT"
    assert PLAN_START.weekday() == 0 and date(2026, 7, 13).weekday() == 0 and KEY_DATE.weekday() == 4


def test_spec_stated_outputs_follow_from_its_own_rules():
    h = spec_headline()
    assert wd_date(BASE["fin"]) == date(2026, 7, 29) == date.fromisoformat(h["finish"])
    assert (KEY_DATE - wd_date(BASE["fin"])).days == -61 == h["margin"]
    assert BASE["path"] == h["path"] == ["A001", "A002", "A003", "A004", "A005", "A009", "A010", "A011", "MS12"]
    # logic: no-pred / no-succ with the natural open start and finish excluded
    preds = {k: [r for r in RELS if r[1] == k] for k in ACTS}
    succs = {k: [r for r in RELS if r[0] == k] for k in ACTS}
    no_pred = [k for k in ACTS if not preds[k] and k != "A001"]
    no_succ = [k for k in ACTS if not succs[k] and k != "MS12"]
    miss = sorted(set(no_pred) | set(no_succ))
    assert (no_pred, no_succ, miss) == (["A014"], ["A014", "A015"], ["A014", "A015"])
    T = spec_table()
    assert T["logic_missing"]["result"] == pct1(len(miss), N) == Decimal("13.3")
    assert T["open_ends"]["result"] == len(no_succ) == 2
    assert T["leads"]["result"] == len([r for r in RELS if r[3] < 0]) == 1
    assert T["lags"]["result"] == pct1(len([r for r in RELS if r[3] > 0]), len(RELS)) == Decimal("5.9")
    assert T["rel_types"]["result"] == pct1(len([r for r in RELS if r[2] == "FS"]), len(RELS)) == Decimal("94.1")
    assert T["hard_constraints"]["result"] == pct1(1, N) == Decimal("6.7")      # A010 MSO only; MS12 is contractual (milestone)
    tf = BASE["tf"]
    high = [k for k in ACTS if tf[k] > 44]
    neg = [k for k in ACTS if tf[k] < 0]
    assert (T["high_float"]["result"], T["negative_float"]["result"]) == (pct1(len(high), N), len(neg))
    assert T["high_duration"]["result"] == pct1(len([k for k in ACTS if ACTS[k]["dur"] > 44 and ACTS[k]["dur"] > 0]), N) == Decimal("6.7")
    # float figures printed in the findings (spec L122-123)
    assert (tf["A013"], tf["A014"], tf["A015"]) == (54, 104, 88)
    assert {k: tf[k] for k in neg} == {"A001": -42, "A002": -42, "A003": -42, "A004": -42, "A005": -42, "A006": -20,
                                         "A008": -19, "A009": -42, "A010": -43, "A011": -43, "MS12": -43}
    assert tf["A007"] == 19 and "A007" not in neg                                # A007 is absent from the spec's negative list
    # pass/fail column and the headline count
    status = {k: v["status"] for k, v in T.items()}
    assert status == {"logic_missing": "fail", "open_ends": "fail", "leads": "fail", "lags": "fail", "rel_types": "pass",
                      "hard_constraints": "fail", "high_float": "fail", "negative_float": "fail", "high_duration": "fail",
                      "critical_path_test": "fail"}
    assert (sum(v == "fail" for v in status.values()), len(status)) == (h["failed"], h["tested"]) == (9, 10)
    # critical-path test: add 10 wd to A001 (first driving activity) and re-run; MSO pins A010 so the finish does not move
    moved = cpm(ACTS, RELS, {"A001": 10})
    assert moved["fin"] - BASE["fin"] == 0 and wd_date(moved["fin"]) == date(2026, 7, 29)
    assert T["critical_path_test"]["result"] == 0 and T["critical_path_test"]["limit"] == 10
    # Without the MSO pin the delay WOULD move the finish by 10 wd (proves the pin is what hides it)
    free = {k: dict(v, cstr=None if v["cstr"] == "MSO" else v["cstr"]) for k, v in ACTS.items()}
    assert cpm(free, RELS, {"A001": 10})["fin"] - cpm(free, RELS)["fin"] == 10
    # the draft comment list: one row per failed check, in table order
    assert [c[1] for c in spec_comments()] == [k for k, v in status.items() if v == "fail"]
    assert len(spec_comments()) == 9
    assert (KEY_DATE - date(2026, 7, 29)).days == -61


def test_their_calc_produces_the_independent_figures():
    r = theirs()
    assert r["recomputed_finish"] == wd_date(BASE["fin"]).isoformat() == "2026-07-29"
    assert r["margin_calendar_days"] == (KEY_DATE - wd_date(BASE["fin"])).days == -61
    assert r["longest_path"] == BASE["path"]
    assert r["float"] == BASE["tf"]
    assert (r["failed"], r["tested"]) == (9, 10)
    c = by_id(r)
    preds_missing = ["A014", "A015"]
    assert (c["logic_missing"]["value"], c["logic_missing"]["ids"]) == (float(pct1(2, N)), preds_missing)
    assert c["open_ends"]["value"] == 2 and c["open_ends"]["ids"] == ["A014", "A015"]
    assert c["leads"]["value"] == 1
    assert c["lags"]["value"] == float(pct1(1, len(RELS)))
    assert c["rel_types"]["value"] == float(pct1(16, len(RELS))) and c["rel_types"]["status"] == "pass"
    assert c["hard_constraints"]["value"] == float(pct1(1, N))
    assert c["high_float"]["value"] == float(pct1(3, N)) and c["high_float"]["ids"] == ["A013", "A014", "A015"]
    assert c["negative_float"]["value"] == 11
    assert c["high_duration"]["value"] == float(pct1(1, N)) and c["high_duration"]["ids"] == ["A005"]
    assert (c["critical_path_test"]["value"], c["critical_path_test"]["limit"], c["critical_path_test"]["status"]) == (0, 10, "fail")
    assert r["critical_path_test"]["new_finish"] == "2026-07-29" and r["critical_path_test"]["moved"] == 0
    T = spec_table()
    for k, row in T.items():
        assert c[k]["status"] == row["status"] and Decimal(str(c[k]["value"])) == row["result"] and c[k]["limit"] == row["limit"], k


def test_their_findings_and_comment_list_equal_the_spec_text():
    r = theirs()
    sf = spec_findings()
    for k, ch in by_id(r).items():
        status, text = sf[k]
        assert status.lower() == ch["status"]
        assert " ".join(text.split()) == " ".join(ch["text"].split()), k
    got = [(d["n"], d["check"], [x.replace("→", "→") for x in d["ids"]], d["topic"]) for d in r["draft_comments"]]
    exp = [(n, k, [i.replace("→", "→") for i in ids], topic) for n, k, ids, topic in spec_comments()]
    assert got == exp


def test_cpt_pass_rule_is_not_in_the_spec_and_a_delay_that_does_carry_through_passes():
    """Ambiguity probe: the spec never states how close 'moved' must be to the delay; calc accepts |moved - delay| <= 1."""
    acts, rels = calc.load_csv(HERE / "fixtures" / "northgate-submitted-quality.csv")
    no_mso = [dict(a) for a in acts]
    for a in no_mso:
        a.pop("cstr", None) if a["id"] == "A010" else None
    r = calc.quality_check(no_mso, rels)
    cpt = by_id(r)["critical_path_test"]
    # independent expectation: without the MSO pin the finish moves by exactly the 10 working days
    free = {k: dict(v, cstr=None if v["cstr"] == "MSO" else v["cstr"]) for k, v in ACTS.items()}
    assert cpm(free, RELS, {"A001": 10})["fin"] - cpm(free, RELS)["fin"] == 10
    assert cpt["value"] == 10 and cpt["status"] == "pass"


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []          # none found: every figure, date, count and float equals the independent recompute
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "specs/planner/programme-quality-check.md:112 and 125",
     "critical_path_test is shown 'fail' with result 0 vs limit 10, while the prose says the non-movement 'is the point of the test'",
     "calc marks fail (moved 0, delay 10); the spec never says whether a fail here is a defect of the programme or of the test; calc passes only if |moved - delay| <= 1 (calc.py critical-path block), a tolerance the spec does not state"),
    ("ambiguity", "…md:56 and 58 ('same CPM convention as 01-monthly-update-review.md')",
     "the CPM convention (milestone placement, SS handling, MSO applied forwards only, open ends take the project finish as late finish) is referenced, not printed",
     "this test had to infer it; the inferred convention reproduces every float in the spec (A013 54, A014 104, A015 88, negatives -42/-20/-19/-43), so calc and inference agree, but the spec text alone does not define it"),
    ("ambiguity", "…md:121 vs 108",
     "MS12 (FNLT) is counted as 'contractual' because it is a milestone; the spec does not state this rule",
     "calc.py contractual = kind 'ms' or name matches completion|handover|key date; MS12's name 'Sectional completion' also matches"),
    ("wording", "…md:121 vs calc output", "'A010 MS 2026-07-13' (constraint code shown as MS)", "same string; 'MSO' is the CSV code, 'MS' the calc's short code"),
    ("wording", "…md:103-111 vs calc", "result '20' for high_float", "calc value 20.0 (float); the spec drops the trailing .0"),
]


def test_inventory_is_real():
    r = theirs()
    c = by_id(r)
    assert NUMBER_MISMATCHES == []
    assert c["high_float"]["value"] == 20.0 and "20%" in c["high_float"]["text"]
    assert "A010 MS 2026-07-13" in c["hard_constraints"]["text"]
    assert "MS12" in c["hard_constraints"]["text"] and "looks contractual: MS12" in c["hard_constraints"]["text"]
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
