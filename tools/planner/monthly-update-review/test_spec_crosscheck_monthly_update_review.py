"""Independent cross-check of planner.monthly-update-review (owner: Change-claims seat).

Procurement seat. calc.py and fixtures are an unchanged copy:
  branch seat/change-claims/engine, tip 152720f (calc.py last changed in a538c5b, 2026-12-03 02:25:11 +0100)
This file holds its OWN working-day CPM with progress (retained logic), earned schedule, slip tables and driving path,
written from the spec's stated demo convention, and recomputes every figure/date in the spec's output.
Fictional project (Northgate Pumping Station); synthetic example dates; researched-summary thresholds only.
Own conventions inferred where the spec is silent are listed in WORDING_AND_AMBIGUITY.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

HERE = Path(__file__).parent
SPEC = Path(__file__).resolve().parents[3] / "specs" / "planner" / "monthly-update-review.md"
_s = importlib.util.spec_from_file_location("procurement_xc_mur_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
sys.modules["procurement_xc_mur_calc"] = calc
_s.loader.exec_module(calc)

START = date(2026, 3, 2)
KEY = date(2026, 5, 29)


def ix(d: date) -> int:
    assert d.weekday() < 5, d
    w, r = divmod((d - START).days, 7)
    return w * 5 + r


def dt(i: int) -> date:
    w, r = divmod(i, 5)
    return START + timedelta(days=7 * w + r)


def first_wd_on_or_after(d: date) -> int:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return ix(d)


TEXT = SPEC.read_text()


def block(after: str) -> list[dict]:
    i = TEXT.index(after)
    m = re.search(r"```\n(.*?)```", TEXT[i:], re.S)
    return list(csv.DictReader(io.StringIO(m.group(1))))


ACT_ROWS = block("### Input (13 activities")
P3_ROWS = block("Rev 03 progress, data date")
P4_ROWS = block("Rev 04 progress, data date")
DD3, DD4 = date(2026, 4, 3), date(2026, 5, 1)


def net():
    acts, order = {}, []
    for r in ACT_ROWS:
        preds = [re.fullmatch(r"([A-Z]+\d+)FS", p).group(1) for p in r["predecessors"].split(";") if p]
        acts[r["id"]] = {"name": r["name"], "wbs": r["wbs"], "dur": int(r["dur_wd"]), "preds": preds}
        order.append(r["id"])
    return acts, order


ACTS, ORDER = net()


def cpm(prog: dict, dd: date | None):
    """Forward/backward pass. Complete: actual dates. In progress: remaining slots from first workday >= dd+1.
    Not started: after FS predecessors, not before first workday >= dd+1. Milestone sits on max predecessor finish.
    Backward from MS12 FNLT; TF = LF - EF (wd); complete activities report TF 0; critical = incomplete and TF <= 0."""
    floor = first_wd_on_or_after(dd + timedelta(days=1)) if dd else 0
    es, ef, status = {}, {}, {}
    for k in ORDER:
        a, p = ACTS[k], prog.get(k)
        pf = max((ef[x] for x in a["preds"]), default=None)
        if p and p["status"] == "cp":
            status[k] = "cp"
            es[k], ef[k] = ix(date.fromisoformat(p["actual_start"])), ix(date.fromisoformat(p["actual_finish"]))
        elif p and p["status"] == "ip":
            status[k] = "ip"
            es[k] = ix(date.fromisoformat(p["actual_start"]))
            ef[k] = max(floor, pf + 1 if pf is not None else 0) + int(p["remaining_wd"]) - 1
        else:
            status[k] = "ns"
            if a["dur"] == 0:
                es[k] = ef[k] = pf
            else:
                es[k] = max(floor, pf + 1 if pf is not None else 0)
                ef[k] = es[k] + a["dur"] - 1
    key = ix(KEY)
    lf, ls = {}, {}
    for k in reversed(ORDER):
        succ = [s for s in ORDER if k in ACTS[s]["preds"]]
        c = []
        for s in succ:
            c.append(ls[s] if ACTS[s]["dur"] == 0 else ls[s] - 1)
        lf[k] = min(c) if c else key
        rem = ACTS[k]["dur"] if status[k] == "ns" else (ef[k] - es[k] + 1 if status[k] == "cp" else int(prog[k]["remaining_wd"]))
        ls[k] = lf[k] - (rem if ACTS[k]["dur"] else 0) + (1 if ACTS[k]["dur"] else 0)
        if ACTS[k]["dur"] == 0:
            ls[k] = lf[k]
    tf = {k: 0 if status[k] == "cp" else lf[k] - ef[k] for k in ORDER}
    crit = {k: status[k] != "cp" and tf[k] <= 0 for k in ORDER}
    return {"es": es, "ef": ef, "tf": tf, "crit": crit, "status": status, "fin": ef["MS12"]}


PROG3 = {r["id"]: r for r in P3_ROWS}
PROG4 = {r["id"]: r for r in P4_ROWS}
R2, R3, R4 = cpm({}, None), cpm(PROG3, DD3), cpm(PROG4, DD4)


def r1(x):
    return Decimal(x).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def r2(x):
    return Decimal(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def earned(prog: dict, dd: date):
    total = sum(a["dur"] for a in ACTS.values())
    elapsed = ix(dd) + 1
    pv_cum = []                                    # baseline work units planned up to and including slot k
    run = 0
    for k in range(ix(dd) + 3):
        run += sum(1 for a in ORDER if ACTS[a]["dur"] and R2["es"][a] <= k <= R2["ef"][a])
        pv_cum.append(run)
    ev = 0
    for k in ORDER:
        d_ = ACTS[k]["dur"]
        p = prog.get(k)
        ev += d_ if p and p["status"] == "cp" else (d_ - int(p["remaining_wd"]) if p else 0)
    pv = pv_cum[elapsed - 1]
    c = max(i for i in range(len(pv_cum)) if pv_cum[i] <= ev) + 1       # whole days with PV <= EV
    es = Decimal(c) + (Decimal(ev - pv_cum[c - 1]) / Decimal(pv_cum[c] - pv_cum[c - 1]))
    return {"elapsed": elapsed, "pv": r1(Decimal(100 * pv) / total), "ev": r1(Decimal(100 * ev) / total), "es": es,
            "spi": r2(es / elapsed), "sv": es - elapsed, "ev_units": ev, "pv_units": pv}


E3, E4 = earned(PROG3, DD3), earned(PROG4, DD4)


def path4():
    cur, out = "MS12", ["MS12"]
    while True:
        c = [p for p in ACTS[cur]["preds"] if R4["status"][p] != "cp"]
        if not c:
            return out[::-1]
        cur = max(c, key=lambda p: R4["ef"][p])
        out.append(cur)


def theirs():
    f = HERE / "fixtures"
    return calc.compare((f / "northgate-rev02-activities.csv").read_text(), (f / "northgate-rev03-progress.csv").read_text(),
                        (f / "northgate-rev04-progress.csv").read_text(), json.loads((f / "run-input.json").read_text()))


# ---- spec tables ----
def spec_finish_table():
    out = []
    for line in TEXT.splitlines():
        if line.startswith("| Rev 0"):
            c = [x.strip() for x in line.strip("|").split("|")]
            out.append((c[0][:6], c[2], c[1], int(c[3]), int(c[4]), int(c[5])))
    return out


def spec_activity_table():
    rows = {}
    for m in re.finditer(r"^\| (A\d{3}|MS12) \| (.+?) \| (cp|ip|ns) \| (\S+) \| (\S+) \| (-?\d+) \| (-?\d+) \| (-?\d+) \| (-?\d+) \| (Y?) \| (Y?) \|$", TEXT, re.M):
        rows[m.group(1)] = dict(name=m.group(2), status=m.group(3), eef=m.group(4), tef=m.group(5), sc=int(m.group(6)), sw=int(m.group(7)),
                                etf=int(m.group(8)), ttf=int(m.group(9)), cthen=m.group(10) == "Y", cnow=m.group(11) == "Y")
    return rows


def spec_narrative():
    m = re.search(r"^> (At the data date.*)$", TEXT, re.M)
    return m.group(1).replace("**", "")


# ---- tests ----
def test_spec_inputs_equal_copied_fixtures():
    f = HERE / "fixtures"
    for name, rows in (("northgate-rev02-activities.csv", ACT_ROWS), ("northgate-rev03-progress.csv", P3_ROWS), ("northgate-rev04-progress.csv", P4_ROWS)):
        assert list(csv.DictReader(open(f / name))) == rows, name
    assert (len(ACT_ROWS), len(P3_ROWS), len(P4_ROWS)) == (13, 4, 7)


def test_spec_finish_table_follows_from_its_own_rules():
    t = spec_finish_table()
    assert len(t) == 3
    exp = []
    for name, R in (("Rev 02", R2), ("Rev 03", R3), ("Rev 04", R4)):
        fin = R["fin"]
        exp.append((name, dt(fin).isoformat(), "", (dt(fin) - dt(R2["fin"])).days, fin - R2["fin"], (KEY - dt(fin)).days))
    for (n, fin, _d, sc, sw, mg), e in zip(t, exp):
        assert (n, fin, sc, sw, mg) == (e[0], e[1], e[3], e[4], e[5])
    assert dt(R2["fin"]) == date(2026, 5, 22) and dt(R3["fin"]) == date(2026, 6, 1) and dt(R4["fin"]) == date(2026, 6, 8)
    assert ((dt(R4["fin"]) - dt(R3["fin"])).days, R4["fin"] - R3["fin"]) == (7, 5)
    assert "+7 calendar days, +5 working days" in TEXT and "17 calendar days / 11 working days" in TEXT


def test_spec_activity_table_follows_from_its_own_rules():
    S = spec_activity_table()
    assert list(S) == ORDER
    for k, s in S.items():
        assert s["status"] == R4["status"][k], k
        assert s["eef"] == dt(R3["ef"][k]).isoformat() and s["tef"] == dt(R4["ef"][k]).isoformat(), k
        assert s["sc"] == (dt(R4["ef"][k]) - dt(R3["ef"][k])).days and s["sw"] == R4["ef"][k] - R3["ef"][k], k
        assert (s["etf"], s["ttf"]) == (R3["tf"][k], R4["tf"][k]), k
        assert (s["cthen"], s["cnow"]) == (R3["crit"][k], R4["crit"][k]), k
    assert not [k for k in ORDER if R4["crit"][k] and not R3["crit"][k]]                         # none newly critical
    assert not [k for k in ORDER if R3["crit"][k] and not R4["crit"][k] and R4["status"][k] != "cp"]   # none dropped


def test_spec_wbs_path_and_earned_schedule_follow_from_rules():
    slipped = {}
    for k in ORDER:
        if ACTS[k]["dur"] == 0:
            continue
        w = slipped.setdefault(ACTS[k]["wbs"], {"n": 0, "s": 0, "best": 0, "on": None})
        sc = (dt(R4["ef"][k]) - dt(R3["ef"][k])).days
        w["n"] += 1
        w["s"] += sc > 0
        if sc > w["best"]:
            w["best"], w["on"] = sc, k
    assert slipped["1.2 Civils"] == {"n": 6, "s": 5, "best": 7, "on": "A005"}
    assert slipped["1.3 MEICA"] == {"n": 4, "s": 4, "best": 7, "on": "A007"}
    assert path4() == ["A005", "A007", "A010", "A011", "MS12"]
    assert all((dt(R4["ef"][k]) - dt(R3["ef"][k])).days == 7 for k in path4())
    # earned schedule table
    assert (E3["elapsed"], E3["pv"], E3["ev"], E3["es"], E3["spi"], E3["sv"]) == (25, Decimal("37.3"), Decimal("30.1"), 19, Decimal("0.76"), -6)
    assert (E4["elapsed"], E4["pv"], E4["ev"], E4["es"], E4["spi"], E4["sv"]) == (45, Decimal("80.7"), Decimal("57.8"), Decimal("35.5"), Decimal("0.79"), Decimal("-9.5"))
    assert "rev 03 30.1%; rev 04 57.8%" in TEXT


def test_their_calc_matches_the_independent_figures():
    r = theirs()
    for (name, fin, _d, sc, sw, mg), key in zip(spec_finish_table(), ("rev02", "rev03", "rev04")):
        f = r["files"][key]
        assert (f["forecast_finish"], f["slip_vs_baseline_cal"], f["slip_vs_baseline_wd"], f["margin_to_key_date_cal"]) == (fin, sc, sw, mg)
    assert r["rev04_vs_rev03"] == {"cal": 7, "wd": 5}
    rows = {x["id"]: x for x in r["activities"]}
    assert list(rows) == ORDER
    for k in ORDER:
        x = rows[k]
        assert (x["status_now"], x["earlier_ef"], x["this_ef"]) == (R4["status"][k], dt(R3["ef"][k]).isoformat(), dt(R4["ef"][k]).isoformat()), k
        assert (x["slip_cal"], x["slip_wd"]) == ((dt(R4["ef"][k]) - dt(R3["ef"][k])).days, R4["ef"][k] - R3["ef"][k]), k
        assert (x["earlier_tf"], x["this_tf"], x["crit_then"], x["crit_now"]) == (R3["tf"][k], R4["tf"][k], R3["crit"][k], R4["crit"][k]), k
    assert [p["id"] for p in r["driving_path"]] == path4()
    assert r["only_in_one_file"] == [] and r["newly_critical"] == [] and r["dropped_critical"] == []
    w = {x["wbs"]: x for x in r["slip_by_wbs"]}
    assert (w["1.2 Civils"]["slipped"], w["1.2 Civils"]["activities"], w["1.2 Civils"]["largest_slip_cal"], w["1.2 Civils"]["largest_on"]) == (5, 6, 7, "A005")
    assert (w["1.3 MEICA"]["slipped"], w["1.3 MEICA"]["activities"], w["1.3 MEICA"]["largest_slip_cal"], w["1.3 MEICA"]["largest_on"]) == (4, 4, 7, "A007")
    assert len(r["slip_by_wbs"]) == 2
    for key, E in (("rev03", E3), ("rev04", E4)):
        e = r["earned_schedule"][key]
        assert (e["elapsed_wd"], Decimal(str(e["planned_pct"])), Decimal(str(e["earned_pct"])), Decimal(str(e["es_wd"])),
                Decimal(str(e["spi_t"])), Decimal(str(e["sv_t_wd"]))) == (E["elapsed"], E["pv"], E["ev"], E["es"], E["spi"], E["sv"]), key


def norm(s):
    return " ".join(s.replace("**", "").split())


def test_their_narrative_vs_spec_narrative():
    got, exp = norm(calc.narrative_text(theirs())), norm(spec_narrative())
    nums = lambda s: re.findall(r"-?\d[\d.,-]*\d|\d", s)
    assert nums(got) == nums(exp)                           # every figure/date identical and in the same order
    assert [x for x in re.findall(r"20\d\d-\d\d-\d\d", got)] == re.findall(r"20\d\d-\d\d-\d\d", exp)
    assert got == exp                                        # word for word identical


# ---- inventory (passing; not xfail) ----
NUMBER_MISMATCHES = []
WORDING_AND_AMBIGUITY = [
    ("ambiguity", "specs/planner/monthly-update-review.md :132-135",
     "ties for 'Largest on': Civils has A005 and A009 both at 7 calendar days; MEICA has A007, A010, A011 at 7",
     "spec prints the first in file order (A005, A007) but states no tie rule; calc takes the first in file order (calc.py compare: strictly-greater test)"),
    ("ambiguity", "…md :116-128",
     "total float of a completed activity is printed 0 (A001, A002, A013 would have float if computed)",
     "the spec never states 'completed activities report TF 0 and are never critical'; inferred and matched by calc"),
    ("ambiguity", "…md:50 (demo convention)",
     "'remaining work starts on the first workday on or after data-date + 1' - the spec does not say not-started work is also floored there",
     "own CPM floors not-started work at data date + 1 and reproduces every date; calc agrees on all figures"),
    ("ambiguity", "…md:35 vs demo",
     "ES (earned schedule) interpolation rule is referenced ('arithmetic in 02-tools/core.js') but not printed",
     "own linear interpolation on cumulative baseline planned work reproduces ES 19 and 35.5"),
]


def test_inventory_is_real():
    assert NUMBER_MISMATCHES == []
    t = TEXT
    assert "A005 | Inlet chamber walls | ip | 2026-05-05 | 2026-05-12 | 7 | 5 | -1 | -6 | Y | Y" in t
    ties = [k for k in ORDER if ACTS[k]["wbs"] == "1.2 Civils" and ACTS[k]["dur"] and (dt(R4["ef"][k]) - dt(R3["ef"][k])).days == 7]
    assert ties == ["A005", "A009"]
    assert all(k in ("wording", "ambiguity") for k, *_ in WORDING_AND_AMBIGUITY)
