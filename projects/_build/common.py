"""Shared builder for the three demo projects (R2).

Each project is written as a compact spec (projects/_build/<project>.py). This module turns a spec into
facts.yaml: code computes every date (forward pass, finish-to-start, Monday to Friday, no holidays),
every line value (quantity x rate), the contract sum and the progress at the data date.
Nothing here is typed in by hand twice, so all files built from facts.yaml agree with each other.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent  # projects/


# ---- working-day calendar (Mon-Fri, no holidays) -------------------------------------------------
def is_wd(d: dt.date) -> bool:
    return d.weekday() < 5


def next_wd(d: dt.date) -> dt.date:
    while not is_wd(d):
        d += dt.timedelta(days=1)
    return d


def add_wd(d: dt.date, n: int) -> dt.date:
    """The date n working days after d (n=0 -> d itself, moved to a working day)."""
    d = next_wd(d)
    step = 1 if n >= 0 else -1
    while n != 0:
        d += dt.timedelta(days=step)
        if is_wd(d):
            n -= step
    return d


def wd_between(a: dt.date, b: dt.date) -> int:
    """Working days from a to b inclusive (0 if b < a)."""
    if b < a:
        return 0
    n, d = 0, a
    while d <= b:
        n += is_wd(d)
        d += dt.timedelta(days=1)
    return n


def money(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---- spec ----------------------------------------------------------------------------------------
@dataclass
class Act:
    id: str
    name: str
    wbs: str
    dur: int                      # planned working days
    preds: list[str]
    qty: float
    unit: str
    rate: float                   # EUR per unit, net
    crew: str
    overrun: int = 0              # extra working days the activity really took (or is taking)
    late_start: int = 0           # working days the real start was late beyond its logic
    valuation_line: bool = True
    milestone: bool = False
    overrun_known_from: str = ""   # date the overrun became known (e.g. the supplier's revised date); earlier reports show the plan


@dataclass
class Spec:
    id: str
    name: str
    sector: str
    description: str
    location: str
    parties: dict
    people: list[dict]
    contract: dict
    start: dt.date
    data_date: dt.date
    maturity_word: str
    objectives: list[dict]
    acts: list[Act]
    extra: dict = field(default_factory=dict)


def tie_ends(acts: list[Act], links: dict[str, list[str]]) -> None:
    """Close open ends: links = {successor id: [extra predecessor ids]} (so every activity but the finish has a successor)."""
    by = {a.id: a for a in acts}
    for succ, preds in links.items():
        by[succ].preds = by[succ].preds + [p for p in preds if p not in by[succ].preds]


# ---- schedule ------------------------------------------------------------------------------------
def _forward(acts: list[Act], start: dt.date, actual: bool) -> dict[str, tuple[dt.date, dt.date]]:
    out: dict[str, tuple[dt.date, dt.date]] = {}
    by = {a.id: a for a in acts}
    done: set[str] = set()
    while len(done) < len(acts):
        progressed = False
        for a in acts:
            if a.id in done or any(p not in done for p in a.preds):
                continue
            es = start if not a.preds else add_wd(max(out[p][1] for p in a.preds), 1)
            if not a.preds:
                es = next_wd(start)
            if actual and a.late_start:
                es = add_wd(es, a.late_start)
            dur = a.dur + (a.overrun if actual else 0)
            ef = es if dur <= 1 else add_wd(es, dur - 1)
            if a.milestone and a.preds:  # a finish milestone falls on the day its last predecessor ends (as P6 and the tools read it)
                es = ef = max(out[p][1] for p in a.preds)
            elif a.milestone:
                ef = es
            out[a.id] = (es, ef)
            done.add(a.id)
            progressed = True
        if not progressed:
            missing = sorted(set(by) - done)
            raise ValueError(f"logic loop or unknown predecessor among {missing}")
    return out


def build(spec: Spec) -> dict:
    base = _forward(spec.acts, spec.start, actual=False)
    real = _forward(spec.acts, spec.start, actual=True)
    dd = spec.data_date
    acts_out, total = [], Decimal(0)
    for a in spec.acts:
        bs, bf = base[a.id]
        rs, rf = real[a.id]
        value = money(Decimal(str(a.qty)) * Decimal(str(a.rate)))
        total += value
        if rf <= dd:
            status, pct, a_s, a_f, fc_f = "complete", 100, rs, rf, rf
        elif rs <= dd:
            real_dur = a.dur + a.overrun
            done = wd_between(rs, dd)
            status, pct, a_s, a_f, fc_f = "in_progress", min(95, round(100 * done / max(1, real_dur))), rs, None, rf
        else:
            status, pct, a_s, a_f, fc_f = "not_started", 0, None, None, rf
        acts_out.append({
            "id": a.id, "name": a.name, "wbs": a.wbs, "duration_wd": a.dur, "predecessors": a.preds,
            "quantity": a.qty, "unit": a.unit, "rate_eur": a.rate, "value_eur": float(value), "crew": a.crew,
            "milestone": a.milestone, "valuation_line": a.valuation_line,
            **({"overrun_known_from": a.overrun_known_from} if a.overrun_known_from else {}),
            "baseline_start": bs.isoformat(), "baseline_finish": bf.isoformat(),
            "status": status, "percent_complete": pct,
            "actual_start": a_s.isoformat() if a_s else None, "actual_finish": a_f.isoformat() if a_f else None,
            "forecast_start": rs.isoformat(), "forecast_finish": fc_f.isoformat(),
        })
    base_finish = max(f for _, f in base.values())
    fc_finish = max(f for _, f in real.values())
    earned = sum(Decimal(str(x["value_eur"])) * x["percent_complete"] / 100 for x in acts_out)
    maturity_pct = round(float(earned / total) * 100)
    facts = {
        "project": {"id": spec.id, "name": spec.name, "sector": spec.sector, "description": spec.description,
                    "location": spec.location, "currency": "EUR", "vat": "excluded",
                    "calendar": "Monday to Friday, no holidays", "fictional": True},
        "parties": spec.parties,
        "people": spec.people,
        "contract": {**spec.contract, "contract_sum_eur": float(money(total)),
                     "start_date": spec.start.isoformat(), "baseline_completion_date": base_finish.isoformat()},
        "status_at_data_date": {"data_date": dd.isoformat(), "forecast_completion_date": fc_finish.isoformat(),
                                "slip_wd": wd_between(base_finish, fc_finish) - 1 if fc_finish > base_finish else 0,
                                "earned_value_eur": float(money(earned))},
        "maturity": {"word": spec.maturity_word, "percent": maturity_pct,
                     "basis": "earned value (quantity x rate x percent complete) / contract sum, computed by code"},
        "objectives": spec.objectives,
        "activities": acts_out,
        **spec.extra,
    }
    return facts


def write(spec: Spec) -> Path:
    facts = build(spec)
    out = ROOT / spec.id / "facts.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    head = (f"# {spec.name}: shared project facts (fictional, synthetic, figures from projects/SOURCES.md).\n"
            f"# GENERATED by projects/_build/{spec.id.replace('-', '_')}.py - do not edit by hand.\n")
    out.write_text(head + yaml.safe_dump(facts, sort_keys=False, allow_unicode=True, width=120))
    return out
