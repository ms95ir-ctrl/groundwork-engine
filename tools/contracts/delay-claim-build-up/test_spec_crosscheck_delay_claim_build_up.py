"""Independent spec cross-check of contracts.delay-claim-build-up (Change-claims seat, in the style of Procurement's
cross-check of notice-deadline-tracking, dcf0194).

The spec's Exact output is recomputed here from the spec's own synthetic inputs (programme.csv, event.json,
cost-rates.csv, SITE-044.csv), with a plain date loop and Fractions. Nothing is imported from calc.py for the
recompute. The recompute is compared with (a) the spec text and (b) our tool's output (calc.py and a demo-mode run
of tool.py). Wording is compared line by line with the spec's Exact output.

Demo dates are fictional example dates (June 2026). Method and legal content in the spec is a researched summary of
public sources, not law and not an expert determination.
"""
from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

from lib.common import load
from tools.contracts import run_demo

SPEC = (Path(__file__).resolve().parents[3] / "specs" / "contracts" / "delay-claim-build-up.md").read_text()
EXACT = SPEC.split("### Exact output", 1)[1].split("\n## ", 1)[0]
D = Path(__file__).parent


def block(after: str, lang: str = "") -> str:
    i = SPEC.index(after)
    return re.search(r"```" + lang + r"\n(.*?)\n```", SPEC[i:], re.S).group(1)


def money(x: Fraction) -> str:
    q = (x * 100 + Fraction(1, 2)).__floor__()
    return f"{q // 100:,}.{q % 100:02d}"


# ---- independent calendar and schedule (no calc.py) -------------------------------------------------
def wd(d: date) -> bool:
    return d.weekday() < 5


def next_wd(d: date) -> date:
    while not wd(d):
        d += timedelta(days=1)
    return d


def after(d: date) -> date:
    return next_wd(d + timedelta(days=1))


def run_of(start: date, n: int) -> date:
    d = start
    for _ in range(n - 1):
        d = after(d)
    return d


def count(a: date, b: date) -> int:
    return sum(1 for i in range((b - a).days + 1) if wd(a + timedelta(days=i)))


def independent_case():
    acts = list(csv.DictReader(io.StringIO(block("`programme.csv`", "csv"))))
    ev = json.loads(block("`event.json`", "json"))
    rates = list(csv.DictReader(io.StringIO(block("`cost-rates.csv`", "csv"))))
    site = list(csv.DictReader(io.StringIO(block("`SITE-044.csv`", "csv"))))
    iso = date.fromisoformat
    dur = {a["activity_id"]: int(a["duration_wd"]) for a in acts}
    preds = {a["activity_id"]: [p for p in a["predecessor"].split(",") if p] for a in acts}
    planned = {a["activity_id"]: (iso(a["planned_start"]), iso(a["planned_finish"])) for a in acts}
    ws, wf, wid = iso(ev["window_start"]), iso(ev["window_finish"]), ev["withholds_activity"]

    def forward(release=None):
        res = {}
        for a in acts:  # file order is topological in this spec
            i = a["activity_id"]
            s = max([iso(a["planned_start"])] + [after(res[p][1]) for p in preds[i]]) if not preds[i] else max(after(res[p][1]) for p in preds[i])
            if i == wid and release and s < release:
                s = release
            res[i] = (next_wd(s), run_of(next_wd(s), dur[i]))
        return res
    base, imp = forward(), forward(release=after(wf))
    assert base == planned  # the spec's baseline replays from its own logic
    pc, nc = max(f for _, f in base.values()), max(f for _, f in imp.values())
    eot = count(pc + timedelta(days=1), nc)
    prelims = next(r for r in rates if r["item"].startswith("Site preliminaries"))
    crane = next(r for r in rates if r["item"].startswith("80t crane"))
    stand = [r for r in site if r["status"].startswith("standing") and wd(iso(r["date"])) and ws <= iso(r["date"]) <= wf]
    a1 = Fraction(prelims["rate_eur"]) * eot
    a2 = Fraction(crane["rate_eur"]) * len(stand)
    return {"ev": ev, "base": base, "imp": imp, "pc": pc, "nc": nc, "eot": eot, "span": (nc - pc).days,
            "window_wd": count(ws, wf), "release": after(wf), "prelims": a1, "crane": a2, "stand_days": [iso(r["date"]) for r in stand],
            "total": a1 + a2, "rates": (Fraction(prelims["rate_eur"]), Fraction(crane["rate_eur"]))}


def spec_lines(prefix: str) -> list[str]:
    return [l for l in EXACT.splitlines() if l.startswith(prefix)]


def test_independent_recompute_matches_the_spec_exact_output():
    c = independent_case()
    imp, base = c["imp"], c["base"]
    iso = lambda t: f"{t[0]} to {t[1]}"
    rows = {l.split("|")[1].strip(): [x.strip() for x in l.split("|")[2:4]] for l in spec_lines("| ") if re.match(r"\| [A-E](,| )", l)}
    assert rows["C Culvert install (west)"] == [f"{iso(base['C'])} (15 wd)", f"{iso(imp['C'])} (15 wd)"]
    assert rows["E Reinstatement"] == [f"{iso(base['E'])} (10 wd)", f"{iso(imp['E'])} (10 wd)"]
    assert [k for k in base if base[k] == imp[k]] == ["A", "B", "D"] and "| A, B, D | unchanged | unchanged |" in EXACT
    assert f"| Completion | {c['pc']} | {c['nc']} |" in EXACT
    assert (str(c["pc"]), str(c["nc"]), c["eot"], c["span"], c["window_wd"]) == ("2026-07-03", "2026-07-17", 10, 14, 10)
    assert f"{money(c['rates'][0])} /wd | {money(c['prelims'])} | EOT × prelims-sheet-P3 |" in EXACT
    assert f"| 80t crane standing | {len(c['stand_days'])} wd | {money(c['rates'][1])} /wd | {money(c['crane'])} |" in EXACT
    assert f"| **Calculated case total** |  |  | **{money(c['total'])}** | Sum of calculated lines only |" in EXACT
    assert f"{money(c['prelims'])} + {money(c['crane'])} = {money(c['total'])} EUR." in EXACT
    assert money(c["total"]) == "15,100.00"


def test_spec_workings_follow_from_the_recompute():
    c = independent_case()
    w = [l[2:] for l in EXACT.splitlines() if l.startswith("- ")]
    assert f"Event window 2026-06-01 to 2026-06-12 on this calendar is {c['window_wd']} working days (1–5 and 8–12 June 2026). " \
           "4 June is a Thursday and is a working day in this lab calendar." in w
    assert date(2026, 6, 4).strftime("%A") == "Thursday" and date(2026, 6, 4) in c["stand_days"]
    assert any(l.startswith(f"Activity C cannot start until {c['imp']['C'][0]}. Fifteen working days from 15 June end on {c['imp']['C'][1]}") for l in w)
    assert any(l.startswith(f"Activity E starts on the next working day, {c['imp']['E'][0]}, and ten working days end on {c['imp']['E'][1]}") for l in w)
    assert any(f"Planned completion {c['pc']}, new completion {c['nc']}. Calendar span: {c['span']} calendar days. "
               f"EOT in the authored unit: {c['eot']} working days" in l and f"The {c['span']}-day span is not reported as the EOT." in l for l in w)


def our_outputs():
    calc = load("delay-claim-build-up", "calc")
    F = D / "fixtures"
    case = json.loads((F / "case-input.json").read_text())
    res = calc.calculate_case((F / "programme.csv").read_text(), json.loads((F / "event.json").read_text()),
                              (F / "cost-rates.csv").read_text(), (F / "SITE-044.csv").read_text(), case.get("calendar_notes"))
    return calc, res, calc.render_case(res, case, "2026-06-15", "Europe/Berlin")


def test_our_calc_matches_the_independent_recompute():
    c = independent_case()
    _, res, _ = our_outputs()
    ti = res["time_impact"]
    assert (ti["planned_completion"], ti["impacted_completion"], ti["eot_working_days"], ti["calendar_span_days"]) == (str(c["pc"]), str(c["nc"]), c["eot"], c["span"])
    for r in ti["rows"]:
        assert (r["impacted_start"], r["impacted_finish"]) == tuple(str(x) for x in c["imp"][r["activity_id"]])
        assert (r["planned_start"], r["planned_finish"]) == tuple(str(x) for x in c["base"][r["activity_id"]])
    amounts = {l["line"]: l["amount_eur"] for l in res["cost_lines"]}
    assert amounts["Time-related site preliminaries"] == money(c["prelims"]) and amounts["80t crane standing"] == money(c["crane"])
    assert res["total_eur"] == money(c["total"]) and res["event_window_working_days"] == c["window_wd"]


def test_our_rendered_output_has_every_spec_exact_line():
    """Wording check against the spec's Exact output: table rows, completeness list, workings, verbatim."""
    _, _, out = our_outputs()
    have = set(out.splitlines())
    want = [l for l in EXACT.splitlines() if l.startswith("|") or l.startswith("- ") or l.startswith("Completeness list:")
            or l.startswith("Time-impact result") or l.startswith("Cost sheet:") or l.startswith("Coded workings")]
    assert len(want) >= 30
    missing = [l for l in want if l not in have]
    assert not missing, missing
    assert "not a legal finding of entitlement" in out and "Example dates" in out


def test_tool_run_in_demo_mode_carries_the_spec_figures_and_draft_header():
    status, ctx, at = run_demo.run("delay-claim-build-up", {}, log=lambda *_: None)
    assert (status, at) == ("waiting", "review")
    p = ctx.results["produce"]
    spec_header = re.search(r"Draft case header \(not issued\):\n\n```\n(.*?)\n```", EXACT, re.S).group(1)
    assert p["draft_case_header"].strip() == spec_header and p["draft_source"].startswith("agent")
    for l in EXACT.splitlines():
        if l.startswith("| C Culvert") or l.startswith("| E Reinstatement") or l.startswith("| Completion") or "crane standing" in l:
            assert l in p["case_pack"], l
    assert ctx.results["review"]["options"] == ["ready_to_issue", "needs_more_records", "do_not_issue"]
