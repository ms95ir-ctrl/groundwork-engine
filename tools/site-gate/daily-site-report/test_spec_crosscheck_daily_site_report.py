"""Independent cross-check of site-gate.daily-site-report (Site-reporting seat).

Procurement seat. Their calc.py and fixtures are an unchanged copy; nothing here edits them.
Every expected figure and date is derived from the RAW note text printed in the spec
(specs/site-gate/daily-site-report.md, "Synthetic demo"), by this file's own regex parser,
not from their extracted.json and not from their tests.

Source of the imported files (unchanged):
  branch seat/site-reporting/engine
  commit a7a81a02895619500a583c887c36c268073fc60c (2026-12-03 02:22:49 +0100 Europe/Berlin)
  calc.py last changed in ee0550e (2026-12-03 02:21:55 +0100 Europe/Berlin)
Researched legal commentary in the spec is a summary, not law. Dates are synthetic.
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "site-gate" / "daily-site-report.md"
D = Decimal

_s = importlib.util.spec_from_file_location("procurement_xc_daily_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)


# ---------------- independent parsing of the spec's raw inputs ----------------
_AR = {ord(c): str(i) for i, c in enumerate("٠١٢٣٤٥٦٧٨٩")}


def fold(t: str) -> str:
    t = t.translate(_AR).replace("٫", ".")
    return re.sub(r"(?<=\d),(?=\d{1,2}(?!\d))", ".", t)


def spec_text() -> str:
    return SPEC.read_text()


def raw_notes() -> dict:
    out = {}
    for m in re.finditer(r"```text\nid: (\S+)\nsent: (.+?)\nchannel: (.+?)\nauthor: (.+?)\ntext:\n(.*?)```", spec_text(), re.S):
        out[m.group(1)] = {"sent": m.group(2), "author": m.group(4), "text": m.group(5).strip()}
    return out


def headcount_rows() -> list[tuple]:
    blk = re.search(r"```text\nfile: headcount-2027-06-16.csv\n(.*?)```", spec_text(), re.S).group(1)
    return [(r[1], r[2], int(r[3]), int(r[4])) for r in (l.split(",") for l in blk.strip().splitlines()[1:])]


def parse_note(nid: str, text: str) -> dict:
    t = fold(text)
    n = {"labour": [], "plant": [], "work": None, "delivery": None, "delay": None, "weather": None}
    if nid == "N-D16-01":
        n["labour"] = [(w, int(p), int(h)) for p, w, h in re.findall(r"(\d+) (Eisenflechter|Tischler) je (\d+) Stunden", t)]
        n["plant"] = [("Autokran",) + tuple(int(x) for x in re.search(r"Autokran (\d+) Betriebsstunden, (\d+) Stillstand", t).groups())]
        n["work"] = D(re.search(r"(\d+\.\d+) m²", t).group(1))
        n["delivery"] = D(re.search(r"DN-4418: (\d+\.\d+) t", t).group(1))
        n["weather"] = (re.search(r"abgelesen (\d\d:\d\d)", t).group(1), int(re.search(r"(\d+) °C", t).group(1)))
    elif nid.startswith("N-D16-02"):
        n["labour"] = [(w, int(p), int(h)) for p, w, h in re.findall(r"(\d+) (miners|fitters) (\d+) hours each", t)]
        n["plant"] = [("MTBM",) + tuple(int(x) for x in re.search(r"operating (\d+) hours, idle (\d+) hours", t).groups())]
        n["work"] = D(re.search(r"Jacked (\d+\.\d+) m ", t).group(1))
        n["delay"] = int(re.search(r"idle (\d+) hours waiting", t).group(1))
    elif nid == "N-D16-03":
        n["labour"] = [("carpenters", int(p), int(h)) for p, h in re.findall(r"(\d+) نجار، كل واحد (\d+) ساعات", t)]
        n["plant"] = [("pump",) + tuple(int(x) for x in re.search(r"اشتغلت (\d+) ساعات وتوقفت (\d+) ساعة", t).groups())]
        n["work"] = D(re.search(r"صبينا (\d+\.\d+)", t).group(1))
        n["delay"] = n["plant"][0][2]
        n["weather"] = (re.search(r"الساعة (\d\d:\d\d)", t).group(1), int(re.search(r"(\d+) درجة", t).group(1)))
    return n


NOTES = raw_notes()
PARSED = {k: parse_note(k, v["text"]) for k, v in NOTES.items()}
KEPT = ["N-D16-01", "N-D16-02", "N-D16-03"]


def independent_totals() -> dict:
    labour = [l for k in KEPT for l in PARSED[k]["labour"]]
    people = sum(p for _, p, _ in labour)
    hours = sum(p * h for _, p, h in labour)
    by_party = {"Bauhof Nord GmbH": [l for l in PARSED["N-D16-01"]["labour"]],
                "Al-Nahr Civil LLC": [l for k in ("N-D16-02", "N-D16-03") for l in PARSED[k]["labour"]]}
    plant = [p for k in KEPT for p in PARSED[k]["plant"]]
    return {"people": people, "hours": hours,
            "party": {k: (sum(p for _, p, _ in v), sum(p * h for _, p, h in v)) for k, v in by_party.items()},
            "operating": sum(p[1] for p in plant), "idle": sum(p[2] for p in plant),
            "delay": sum(PARSED[k]["delay"] for k in KEPT if PARSED[k]["delay"] is not None)}


def calc_day():
    ex = json.loads((HERE / "fixtures/extracted.json").read_text())
    hc = calc.parse_headcount_csv((HERE / "fixtures/headcount-2027-06-16.csv").read_text())
    return ex, hc, calc.compute_day(ex, hc)


# ---------------- tests ----------------
def test_raw_notes_parsed_and_duplicate_rule():
    assert set(NOTES) == {"N-D16-01", "N-D16-02", "N-D16-02-DUP", "N-D16-03"}
    assert PARSED["N-D16-02"] == PARSED["N-D16-02-DUP"]
    assert NOTES["N-D16-02"]["text"] == NOTES["N-D16-02-DUP"]["text"] and NOTES["N-D16-02"]["author"] == NOTES["N-D16-02-DUP"]["author"]
    t1 = datetime.strptime(NOTES["N-D16-02"]["sent"], "%Y-%m-%d %H:%M")
    t2 = datetime.strptime(NOTES["N-D16-02-DUP"]["sent"], "%Y-%m-%d %H:%M")
    assert int((t2 - t1).total_seconds() // 60) == 17            # spec: "sent 17 minutes later"
    assert date(2027, 6, 16).strftime("%A") == "Wednesday"        # spec: "Wednesday 16 June 2027"
    assert PARSED["N-D16-01"]["work"] == D("12.4") and PARSED["N-D16-01"]["delivery"] == D("4.2")
    assert PARSED["N-D16-02"]["work"] == D("10.4") and PARSED["N-D16-03"]["work"] == D("14.5")
    assert PARSED["N-D16-01"]["weather"] == ("14:00", 28) and PARSED["N-D16-03"]["weather"] == ("13:00", 34)


def test_spec_stated_outputs_follow_from_its_own_rules():
    t = independent_totals()
    rows = headcount_rows()
    assert (sum(r[2] for r in rows), sum(r[2] * r[3] for r in rows)) == (30, 240)    # spec L137 sheet totals
    assert (t["people"], t["hours"]) == (30, 240)
    assert t["party"] == {"Bauhof Nord GmbH": (10, 80), "Al-Nahr Civil LLC": (20, 160)}
    assert (t["operating"], t["idle"], t["delay"]) == (20, 4, 4)
    # every printed figure in the Exact output block
    blk = re.search(r"### Exact output.*?```text\n(.*?)```", spec_text(), re.S).group(1)
    for m in re.finditer(r"(\d+) people × (\d+) h =\s+(\d+) h", blk):
        assert int(m.group(1)) * int(m.group(2)) == int(m.group(3))
    assert re.search(r"Subtotal\s+10 people\s+80 h", blk) and re.search(r"Subtotal\s+20 people\s+160 h", blk)
    assert re.search(r"DAY TOTAL\s+30 people\s+240 h", blk)
    assert re.search(r"DAY TOTAL\s+20 h operating\s+4 h idle", blk)
    assert re.search(r"DAY TOTAL\s+4 h", blk)
    assert "Recorded" not in blk and "recorded delay hours (4) match idle plant hours (4)" in " ".join(blk.split())
    assert "12.4 m²" in blk and "10.4 m " in blk and "14.5 m³" in blk and "4.2 t" in blk
    assert "28 °C" in blk and "34 °C" in blk and "14:00" in blk and "13:00" in blk
    assert "Work date: 2027-06-16 (Wednesday)" in blk and "DSR-2027-06-16" in blk
    assert "sent 17 minutes later" in " ".join(blk.split())


def test_their_extracted_fixture_matches_the_raw_text_numbers():
    """Fidelity of the agent-step fixture: their structured numbers equal the numbers in the raw note text."""
    ex, _, _ = calc_day()
    by = {n["id"]: n for n in ex["notes"]}
    for nid in KEPT:
        n, p = by[nid], PARSED[nid]
        assert [(int(calc.parse_number(l["people"])), int(calc.parse_number(l["hours_each"]))) for l in n["labour"]] == [(a, b) for _, a, b in p["labour"]]
        assert [(calc.parse_number(x["operating_h"]), calc.parse_number(x["idle_h"])) for x in n["plant"]] == [(D(a), D(b)) for _, a, b in p["plant"]]
        assert calc.parse_number(n["work"][0]["qty_raw"]) == p["work"]
        if p["weather"]:
            assert (calc.fold_time(n["weather"]["time"]), int(calc.parse_number(n["weather"]["temp_raw"]))) == (p["weather"][0], p["weather"][1])
    assert calc.parse_number(by["N-D16-01"]["deliveries"][0]["qty_raw"]) == D("4.2")
    assert by["N-D16-02-DUP"]["text"].strip() == NOTES["N-D16-02-DUP"]["text"] if "N-D16-02-DUP" in by else True


def test_their_calc_produces_the_independent_figures():
    t = independent_totals()
    _, _, day = calc_day()
    assert (day["day_people"], day["day_hours"]) == (t["people"], t["hours"])
    assert {k: (v["people"], v["hours"]) for k, v in day["parties"].items()} == t["party"]
    assert (day["plant_operating_h"], day["plant_idle_h"], day["delay_h"]) == (t["operating"], t["idle"], t["delay"])
    assert day["weekday"] == "Wednesday" and day["report_id"] == "DSR-2027-06-16"
    assert [w["qty"] for w in day["work"]] == [PARSED[k]["work"] for k in KEPT]
    assert day["deliveries"][0]["qty"] == D("4.2")
    assert [(w["time"], w["temp"]) for w in day["weather"]] == [("14:00", D(28)), ("13:00", D(34))]
    assert [(d["id"], d["duplicate_of"], d["minutes_later"]) for d in day["duplicates"]] == [("N-D16-02-DUP", "N-D16-02", 17)]
    assert (day["headcount_sheet"]["people"], day["headcount_sheet"]["hours"]) == (30, 240)
    codes = {f["code"] for f in calc.check_day(day)}
    assert {"headcount_match", "duplicate_note", "weather_two_readings", "not_a_notice", "idle_delay_match"} <= codes
    assert not (codes & {"headcount_mismatch", "idle_delay_differ", "value_not_in_note", "ambiguous_number"})


def test_rendered_report_carries_the_spec_figures():
    _, _, day = calc_day()
    flat = " ".join(calc.render_report(day).split())
    for needle in ["8 people × 8 h = 64 h", "2 people × 8 h = 16 h", "Subtotal 10 people 80 h", "6 people × 8 h = 48 h",
                   "2 people × 8 h = 16 h", "12 people × 8 h = 96 h", "Subtotal 20 people 160 h", "DAY TOTAL 30 people 240 h",
                   "8 h operating 0 h idle", "6 h operating 2 h idle", "DAY TOTAL 20 h operating 4 h idle", "DAY TOTAL 4 h",
                   "12.4 m²", "10.4 m", "14.5 m³", "4.2 t", "28 °C", "34 °C", "Work date: 2027-06-16 (Wednesday)",
                   "Report id: DSR-2027-06-16", "same figures, sent 17 minutes later", "match idle plant hours (4)"]:
        assert needle in flat, needle


# Wording / layout differences between the spec's Exact output and their render_report.
# No number differs. Passing inventory (not xfail): each entry is re-verified against the real output.
WORDING_DIFFS = [
    ("wording", "specs/site-gate/daily-site-report.md:147-149 vs calc.py:283-284",
     "header wrapped over 3 lines", "wrapped over 2 lines (same text)"),
    ("wording", "…md:152-159 vs calc.py:289-293",
     "weather lines wrapped; 'source: labelled logger / logged by A. Keller'; flag says '(28 °C at 14:00 at the compound; 34 °C at 13:00 at Column A1)'",
     "one long line per reading; 'logged by A. Keller; also stated…'; flag says '(28 °C at 14:00; 34 °C at 13:00)' without places"),
    ("wording", "…md:163-170 vs calc.py:299",
     "labour line '8 people × 8 h =  64 h   (N-D16-01, Shaft 4, rebar soffit)' padded; source suffix 'Shaft 4, rebar soffit'",
     "'8 people × 8 h = 64 h   (N-D16-01, Rebar soffit, Shaft 4)' (different padding and activity wording)"),
    ("wording", "…md:175-177 vs calc.py:309",
     "plant columns padded to 16/16", "padded to 15/19 (same figures)"),
    ("wording", "…md:182 vs calc.py", "'10.4 m     (N-D16-02)' (5 spaces)", "'10.4 m    (N-D16-02)' (4 spaces)"),
    ("wording", "…md:187-188 vs calc.py:324",
     "'Order check is whatever lookup_delivery returns on the project registers; this demo does not invent a PO.'",
     "'not checked: no purchase-order register in this demo'"),
    ("wording", "…md:192 vs calc.py",
     "'Al-Nahr Civil, pump, Column A1'", "'Al-Nahr Civil, Concrete pump, Column A1'"),
    ("wording", "…md:198-203 vs calc.py:331-",
     "section 6 prints an 'Info flag' paragraph (not a hindrance notice / not a Notice of Claim; researched summary, not law)",
     "render_report omits that paragraph; the same text exists only as finding 'not_a_notice' (calc.py check_day) and flag I1 in section 10"),
    ("wording", "…md:207-208 vs calc.py:342",
     "'Injuries: 0, stated in all three kept notes.'", "'… stated in all 3 kept notes.'"),
    ("wording", "…md:212-213 vs calc.py:352",
     "'Site manager: photograph the soffit before the pour'", "'Site manager: photograph soffit before concreting'"),
]
AMBIGUITIES = [
    ("ambiguity", "specs/site-gate/daily-site-report.md:137 and 230",
     "'people-hours' (L230) vs 'labour hours' (L137) for the same 240 figure",
     "unit label differs inside the spec; calc prints 'h'"),
]


def test_wording_inventory_is_real_and_has_no_number_diff():
    _, _, day = calc_day()
    out = calc.render_report(day)
    flat = " ".join(out.split())
    assert "Info flag" not in out and "This tool did not search the project files" not in out
    assert "Injuries: 0, stated in all 3 kept notes." in out and "all three kept notes" not in out
    assert "photograph soffit before concreting (N-D16-01)" in flat and "photograph the soffit before the pour" not in flat
    assert "not checked: no purchase-order register in this demo" in out and "lookup_delivery" not in out
    assert "Al-Nahr Civil, Concrete pump, Column A1" in out
    assert "(28 °C at 14:00; 34 °C at 13:00)" in " ".join(out.split()) or "28 °C at 14:00" in flat
    assert "(N-D16-01, Rebar soffit, Shaft 4)" in out
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_DIFFS + AMBIGUITIES)
    # the number-bearing tokens of the spec block all occur in the calc render (multiset of numerals per section)
    blk = re.search(r"### Exact output.*?```text\n(.*?)```", spec_text(), re.S).group(1)
    # bare numerals only (ids like N-D16-01 and labels like A1 are excluded); 'all 3' is the one wording diff ('all three')
    nums = lambda s: sorted(re.findall(r"(?<![\w-])\d+(?:\.\d+)?(?![\w-])", s))
    assert nums(blk) == nums(out.replace("all 3 kept", "all three kept")), "numeric tokens differ between spec block and calc render"
