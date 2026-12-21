"""Quantity reconciliation: design vs bill, installed vs design, installed vs bill. Pure code.

Quantities are Decimal (tonnes 3 decimals, counts whole, others 2 decimals); no money here.
Difference is always first minus second; percent = difference / second x 100 (refused if second is missing or zero).
Spec: PR #70 sketch 03. Researched summary, not a standard: NRM2, CESMM and VOB/C ATV texts were not bought,
so every row prints `method: none` and nothing says a quantity complies with a measurement rule.
"""
from __future__ import annotations

import csv
import io
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from tools.qs_office_numbers import parse_date, parse_qty

FIXTURES = Path(__file__).parent / "fixtures"
PAIRS = ("design_vs_bill", "installed_vs_design", "installed_vs_bill")
STATUSES = ("not_started", "in_progress", "complete")


class CalcRefusal(ValueError):
    pass


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else parse_qty(x)


def _opt(s):
    s = (s or "").strip()
    return None if s == "" else D(s)


def fmt(q, unit: str) -> str:
    q = D(q)
    step = Decimal("0.001") if unit == "t" else Decimal(1) if unit == "nr" else Decimal("0.01")
    return str(q.quantize(step, rounding=ROUND_HALF_UP))


def pct2(ratio: Decimal) -> str:
    return f"{(ratio * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"



def _project(path: Path) -> dict:
    p = json.loads(Path(path).read_text())
    for k in ("valuation_date", "cutoff_date"):
        if k in p:
            p[k] = parse_date(p[k])
    return p

def load_fixture_bundle(folder: Path = FIXTURES) -> dict:
    folder = Path(folder)
    return {"items": list(csv.DictReader(io.StringIO((folder / "items.csv").read_text()))),
            "project": _project(folder / "project.json")}


def _band(project: dict, unit: str):
    b = project["bands"].get(unit)
    if b is None:
        raise CalcRefusal(f"no tolerance band for unit {unit!r}; units are compared, not guessed")
    return "exact" if b == "exact" else D(b)


def _pair(name, first, second, unit, status, band, price_band, complete_price):
    """first/second are Decimal or None. Returns the pair verdict dict."""
    r = {"pair": name, "first": None if first is None else fmt(first, unit),
         "second": None if second is None else fmt(second, unit),
         "diff": None, "pct": None, "verdict": None, "cause": "—", "remaining": None,
         "band": "exact" if band == "exact" else f"{band * 100:f}% relative",
         "price_band_flag": False}
    installed_pair = name.startswith("installed_vs_")
    ref_name = "design" if name.endswith("design") else "bill"
    if first is None and second is None:
        r.update(verdict="no_data", cause="unexplained")
        return r
    if second is None:
        # the reference is missing: percent refused
        if name == "design_vs_bill" or ref_name == "bill":
            r.update(verdict="extra_element", cause="extra_element")
        else:
            r.update(verdict="no_design_content", cause="no_design_content")
        return r
    if first is None:
        if name == "design_vs_bill":
            r.update(verdict="no_design_content", cause="no_design_content")
        elif status != "complete":
            r.update(verdict=status, cause=status)
        else:
            r.update(verdict="outside_tolerance", cause="unexplained")  # complete but no installed quantity
        return r
    diff = first - second
    r["diff"] = fmt(diff, unit)
    if second == 0:
        r.update(verdict="outside_tolerance" if diff != 0 else "within_tolerance", cause="unexplained" if diff != 0 else "—")
        r["pct"] = "refused (zero divisor)"
        return r
    ratio = diff / second
    r["pct"] = pct2(ratio)
    if installed_pair and status != "complete":
        r.update(verdict=status, cause=status, remaining=fmt(second - first, unit))
        return r
    if band == "exact":
        ok = first == second
        r.update(verdict="within_tolerance" if ok else "outside_tolerance", cause="—" if ok else "count")
    else:
        ok = abs(ratio) <= band
        r.update(verdict="within_tolerance" if ok else "outside_tolerance", cause="—" if ok else "unexplained")
    if complete_price and ref_name == "bill":
        r["price_band_flag"] = abs(ratio) > price_band
    return r


def compute_reconciliation(bundle: dict) -> dict:
    proj = bundle["project"]
    price_band = D(proj.get("price_band", "0.10"))
    rows = []
    for raw in bundle["items"]:
        item, unit = raw["item"], raw["unit"]
        status = raw.get("status", "").strip()
        if status not in STATUSES:
            raise CalcRefusal(f"{item}: status {status!r} is not one of {STATUSES}")
        design, bill, inst = _opt(raw.get("design_qty")), _opt(raw.get("bill_qty")), _opt(raw.get("installed_qty"))
        u_design = (raw.get("design_unit") or "").strip() or unit
        u_bill = (raw.get("bill_unit") or "").strip() or unit
        u_inst = (raw.get("installed_unit") or "").strip() or unit
        complete = status == "complete"

        def pair_or_mismatch(name, first, second, u_first, u_second):
            if first is not None and second is not None and u_first != u_second:
                return {
                    "pair": name, "first": fmt(first, u_first), "second": fmt(second, u_second),
                    "diff": None, "pct": None, "verdict": "unit_mismatch", "cause": "unit_mismatch",
                    "remaining": None, "band": "—", "price_band_flag": False,
                    "units": f"{u_first} vs {u_second}",
                }
            band = _band(proj, u_second or u_first or unit)
            return _pair(name, first, second, u_second or u_first or unit, status, band, price_band, complete)

        pairs = {
            "design_vs_bill": pair_or_mismatch("design_vs_bill", design, bill, u_design, u_bill),
            "installed_vs_design": pair_or_mismatch("installed_vs_design", inst, design, u_inst, u_design),
            "installed_vs_bill": pair_or_mismatch("installed_vs_bill", inst, bill, u_inst, u_bill),
        }
        needs = any(p["verdict"] in ("outside_tolerance", "unit_mismatch") for p in pairs.values()) \
            or design is None or bill is None
        rows.append({
            "item": item, "description": raw.get("description", ""), "unit": unit, "status": status,
            "method": (raw.get("method") or "none").strip() or "none",
            "design": None if design is None else fmt(design, unit),
            "bill": None if bill is None else fmt(bill, unit),
            "installed": None if inst is None else fmt(inst, unit),
            "pairs": pairs, "needs_decision": needs,
        })
    # Remaining work on in-progress and not-started items (installed shortfalls are not a tolerance test).
    remaining_work = []
    for r in rows:
        if r["status"] not in ("in_progress", "not_started"):
            continue
        bits = []
        for key, against in (("installed_vs_design", "design"), ("installed_vs_bill", "bill")):
            pr = r["pairs"][key]
            if pr.get("remaining") is not None and pr["verdict"] in ("in_progress", "not_started"):
                bits.append({"pair": key, "against": against, "remaining": pr["remaining"], "verdict": pr["verdict"]})
        if bits:
            remaining_work.append({"item": r["item"], "description": r["description"], "status": r["status"],
                                   "unit": r["unit"], "pairs": bits})
    return {
        "rows": rows,
        "needs_decision": [r["item"] for r in rows if r["needs_decision"]],
        "remaining_work": remaining_work,
        "price_band_label": proj.get("price_band_label", ""),
        "summary": {"rows": len(rows), "needs_decision": sum(r["needs_decision"] for r in rows),
                    "within": sum(not r["needs_decision"] for r in rows)},
        "note": "Draft compare record. Not a revised bill and not a certificate. Every row prints its method (none unless a project names one).",
    }


def check_reconciliation(result: dict) -> list[str]:
    bad = []
    for r in result["rows"]:
        if not r.get("method"):
            bad.append(f"{r['item']}: no method line")
        for p in r["pairs"].values():
            if p["diff"] is not None and p["pct"] is None:
                bad.append(f"{r['item']} {p['pair']}: diff without percent")
            if p["pct"] and p["pct"].endswith("%") and (p["second"] is None):
                bad.append(f"{r['item']} {p['pair']}: percent with missing divisor")
    if result["summary"]["needs_decision"] + result["summary"]["within"] != result["summary"]["rows"]:
        bad.append("summary does not add up")
    return bad


NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?%?")


def allowed_figures(result: dict) -> set[str]:
    out = {str(result["summary"][k]) for k in result["summary"]}
    for r in result["rows"]:
        for k in ("design", "bill", "installed"):
            if r[k] is not None:
                out.add(r[k])
        for p in r["pairs"].values():
            for k in ("first", "second", "diff", "pct", "remaining"):
                v = p.get(k)
                if isinstance(v, str):
                    out.add(v.lstrip("-"))
    return out


def unsupported_figures(text: str, result: dict, extra: set[str] | None = None) -> list[str]:
    ok = allowed_figures(result) | (extra or set())
    bad = []
    for m in NUM_RE.findall(text):
        tok = m.rstrip(".,")
        # item ids such as 1.1.10 are identifiers, not figures
        if tok.isdigit() and len(tok) <= 2 or tok in ok or any(tok in r["item"] for r in result["rows"]):
            continue
        bad.append(m)
    return bad
