"""Independent spec cross-check of contracts.change-register (Change-claims seat, written in the style of
Procurement's cross-check of notice-deadline-tracking, dcf0194).

Every figure in the spec's "Exact output" is recomputed here from the spec's own synthetic inputs (rates.csv,
productivity.csv and the three source texts printed in the spec) using plain Fractions and regexes. Nothing is
imported from calc.py for the recompute. Then the recompute is compared with (a) the spec text and (b) our tool's
output: calc.py and a demo-mode run of tool.py. Wording is compared line by line with the spec's Exact output.

Legal / standards content: none is used here. Demo data is fictional and uses example dates (March 2026).
"""
from __future__ import annotations

import csv
import io
import re
from fractions import Fraction
from pathlib import Path

from lib.common import load
from tools.contracts import run_demo

SPEC = (Path(__file__).resolve().parents[3] / "specs" / "contracts" / "change-register.md").read_text()
EXACT = SPEC.split("### Exact output", 1)[1].split("\n## ", 1)[0]
SOURCE_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def block(after: str, lang: str = "") -> str:
    """The first fenced block after the line containing `after` in the spec."""
    i = SPEC.index(after)
    m = re.search(r"```" + lang + r"\n(.*?)\n```", SPEC[i:], re.S)
    return m.group(1)


def money(x: Fraction) -> str:
    q = (x * 100 + Fraction(1, 2)).__floor__()  # half-up, non-negative values only
    return f"{q // 100:,}.{q % 100:02d}"


def spec_rows() -> dict:
    rows = {}
    for m in re.finditer(r"^\| (CR-\d{3}) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \| (.*?) \|$", EXACT, re.M):
        rows[m.group(1)] = {"description": m.group(2), "sources": m.group(3), "qty": m.group(4), "rate": m.group(5),
                            "amount": m.group(6), "duration": m.group(7), "status": m.group(8)}
    return rows


def independent_register():
    """Recompute amounts, durations, total and status from the spec's inputs only."""
    rates = {r["item_code"]: r for r in csv.DictReader(io.StringIO(block("`rates.csv`", "csv")))}
    prod = {r["item_code"]: r for r in csv.DictReader(io.StringIO(block("`productivity.csv`", "csv")))}
    src = {sid: block(f"`{sid}.txt`") for sid in ("ENG-012", "MOM-014", "C-044")}
    out = {}
    # ENG-012: "additional 40 m of DN1200 concrete pipe" -> quantity 40, unit m, item by rate description
    m = re.search(r"(\d+)\s*(m)\s+of\s+(DN\d+)\s+concrete pipe", src["ENG-012"])
    item = next(k for k, v in rates.items() if v["description"].startswith(f"{m.group(3)} concrete pipe"))
    out["CR-001"] = (Fraction(m.group(1)), m.group(2), item)
    # MOM-014: "six trial pits" -> 6 nr
    m = re.search(r"confirmed\s+(\w+)\s+trial\s+pits", src["MOM-014"])
    item = next(k for k, v in rates.items() if v["description"].lower() == "trial pit")
    out["CR-002"] = (Fraction(SOURCE_WORDS[m.group(1)]), rates[item]["unit"], item)
    # C-044: no quantity and no rate in the source
    assert not re.search(r"\d+\s*(m|nr)\b", src["C-044"])
    out["CR-003"] = None
    res, total = {}, Fraction(0)
    for cid, v in out.items():
        if v is None:
            res[cid] = None
            continue
        qty, unit, item = v
        assert rates[item]["unit"] == unit == prod[item]["unit"]
        amount = qty * Fraction(rates[item]["rate_eur"])
        dur = qty / Fraction(prod[item]["units_per_working_day"])
        total += amount
        res[cid] = {"qty": f"{qty} {unit}", "rate": f"{money(Fraction(rates[item]['rate_eur']))} /{unit}", "amount": money(amount),
                    "duration": f"{float(dur):.2f}", "qty_n": qty, "per_day": Fraction(prod[item]["units_per_working_day"]),
                    "rate_n": Fraction(rates[item]["rate_eur"])}
    return res, money(total)


def test_independent_recompute_matches_the_spec_exact_output():
    got, total = independent_register()
    rows = spec_rows()
    assert set(rows) == {"CR-001", "CR-002", "CR-003"}
    for cid in ("CR-001", "CR-002"):
        g, r = got[cid], rows[cid]
        assert (r["qty"], r["rate"], r["amount"], r["duration"], r["status"]) == (g["qty"], g["rate"], g["amount"], g["duration"], "estimate_ready")
    r3 = rows["CR-003"]
    assert got["CR-003"] is None and r3["qty"] == "not in source" and r3["rate"] == "no rate"
    assert r3["amount"] == "not calculated — no quantity and no rate"
    assert r3["duration"] == "not calculated — no productivity input" and r3["status"] == "estimate_incomplete"
    assert total == "41,500.00" and f"= {total} EUR." in EXACT


def test_spec_workings_follow_from_the_recompute():
    got, total = independent_register()
    lines = [l[2:] for l in EXACT.splitlines() if l.startswith("- ")]
    for cid in ("CR-001", "CR-002"):
        g = got[cid]
        q = int(g["qty_n"])
        want = (f"{cid} amount: {q} × {g['rate'].split()[0]} = {g['amount']} EUR. "
                f"Duration: {q} ÷ {int(g['per_day'])} = {g['duration']} working days.")
        assert want in lines, want
    assert f"Calculated register total (only CR-001 and CR-002): {got['CR-001']['amount']} + {got['CR-002']['amount']} = {total} EUR." in lines
    assert "CR-003 is excluded from the total." in lines


def our_outputs():
    calc = load("change-register", "calc")
    F = Path(__file__).parent / "fixtures"
    import json
    cands = json.loads((F / "candidates.json").read_text())["candidates"]
    res = calc.calculate_register(cands, (F / "rates.csv").read_text(), (F / "productivity.csv").read_text())
    return calc, res, calc.render_register(res, "2026-03-20", "Europe/Berlin")


def test_our_calc_matches_the_independent_recompute_and_the_spec():
    got, total = independent_register()
    calc, res, _ = our_outputs()
    rows = spec_rows()
    for r in res["rows"]:
        s = rows[r["change_id"]]
        assert r["description"] == s["description"] and r["status"] == s["status"]
        if got[r["change_id"]]:
            g = got[r["change_id"]]
            assert (r["quantity"], r["rate"], r["amount_eur"], r["duration_wd"]) == (g["qty"], g["rate"], g["amount"], g["duration"])
    assert res["total_eur"] == total


def test_our_rendered_output_has_every_spec_exact_line():
    """Wording check: header, table, workings, closing sentence, all verbatim."""
    _, _, out = our_outputs()
    have = set(out.splitlines())
    want = [l for l in EXACT.splitlines() if l.startswith("|") or l.startswith("- ") or l.startswith("Register extract at desk date")
            or l.startswith("The commercial manager has not yet decided.")]
    assert len(want) >= 10  # header, table head + separator + 3 rows, 4 workings, closing sentence
    missing = [l for l in want if l not in have]
    assert not missing, missing
    assert "not a legal determination" in out and "Example dates" in out


def test_tool_run_in_demo_mode_carries_the_spec_figures_and_note():
    status, ctx, at = run_demo.run("change-register", {}, log=lambda *_: None)
    assert (status, at) == ("waiting", "decision")
    p = ctx.results["produce"]
    spec_note = re.search(r"draft note on the extract, for the commercial manager: “(.*?)”", EXACT, re.S).group(1)
    assert p["note"].strip() == spec_note and p["note_source"] == "agent"
    for line in EXACT.splitlines():
        if line.startswith("| CR-"):
            assert line in p["register_table"], line
    assert ctx.results["calculate"]["total_eur"] == "41,500.00"
    assert ctx.results["decision"]["options"] == ["pursue", "do_not_pursue", "need_more_information"]
    assert all(r["status"] not in ("pursue", "do_not_pursue") for r in p["register_json"]["rows"])
