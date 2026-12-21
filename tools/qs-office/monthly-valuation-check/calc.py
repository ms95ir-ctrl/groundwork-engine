"""Monthly valuation check: pure code maths (no model, no I/O except fixture loading).

Money is integer cents; each line value is round-half-up(quantity x rate) in cents.
Quantities are Decimal (tonnes shown to 3 decimals). Synthetic data only.
Spec: PR #72 sketch 01 (researched summary, not legal advice; JCT/NEC4 texts not bought).
"""
from __future__ import annotations

import csv
import io
import json
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from tools.qs_office_numbers import parse_date, parse_money, parse_qty

FIXTURES = Path(__file__).parent / "fixtures"
DEFAULT_RETENTION = Decimal("0.05")


class CalcRefusal(ValueError):
    """Raised when a rate, quantity or previous certificate is missing: code refuses, never invents."""


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else parse_qty(x)


def cents(x) -> int:
    """Round half up to whole cents from a Decimal amount in euro-cents (already x100)."""
    return int(D(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def eur_to_cents(s) -> int:
    return cents(parse_money(s) * 100)


def eur(c: int) -> str:
    sign = "-" if c < 0 else ""
    return f"{sign}€{abs(c) // 100:,}.{abs(c) % 100:02d}"


def qstr(q: Decimal, unit: str) -> str:
    q = D(q)
    if unit == "t":
        return f"{q:.3f}"
    return str(int(q)) if q == q.to_integral_value() else f"{q.normalize():f}"


def line_value(qty, rate_cents: int) -> int:
    return cents(D(qty) * rate_cents)


def _need(row: dict, key: str, label: str):
    v = row.get(key)
    if v is None or str(v).strip() == "":
        raise CalcRefusal(f"{label}: missing {key}; value refused, not invented")
    return v


def _read(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))



def _project(path: Path) -> dict:
    p = json.loads(Path(path).read_text())
    for k in ("valuation_date", "cutoff_date"):
        if k in p:
            p[k] = parse_date(p[k])
    return p

def load_fixture_bundle(folder: Path = FIXTURES) -> dict:
    folder = Path(folder)
    return {
        "works": _read((folder / "works.csv").read_text()),
        "variations": _read((folder / "variations.csv").read_text()),
        "materials": _read((folder / "materials.csv").read_text()),
        "project": _project(folder / "project.json"),
    }


def _lines(rows, id_key, rate_key, prev_key, claimed_key, rec_key, head):
    out = []
    for r in rows:
        lid = _need(r, id_key, head)
        rate = eur_to_cents(_need(r, rate_key, lid))
        prev_q, claim_q, rec_q = (D(_need(r, k, lid)) for k in (prev_key, claimed_key, rec_key))
        unit = r.get("unit", "")
        out.append({
            "id": lid, "description": r.get("description", ""), "unit": unit, "head": head,
            "rate_cents": rate,
            "prev_qty": qstr(prev_q, unit), "claimed_qty": qstr(claim_q, unit), "recommended_qty": qstr(rec_q, unit),
            "prev_cents": line_value(prev_q, rate),
            "claimed_cents": line_value(claim_q, rate),
            "recommended_cents": line_value(rec_q, rate),
            "formula": f"{qstr(rec_q, unit)} × {eur(rate)[1:]} = {eur(line_value(rec_q, rate))[1:]}",
        })
    return out


def _sum(lines, key):
    return sum(l[key] for l in lines)


def compute_valuation(bundle: dict, retention_rate=None) -> dict:
    """Return every head, retention, net and amount due for claimed, recommended and previous."""
    rate = D(retention_rate if retention_rate is not None else bundle.get("project", {}).get("retention_rate", DEFAULT_RETENTION))
    works = _lines(bundle["works"], "item", "rate_eur", "prev_certified_qty", "claimed_qty", "measured_qty", "measured_works")
    vos = _lines(bundle["variations"], "vo_id", "agreed_rate_or_lump_eur", "prev_certified_qty", "claimed_qty", "measured_or_agreed_qty", "variations")
    mos = _lines(bundle["materials"], "mos_id", "rate_eur", "prev_certified_qty", "claimed_qty", "inspected_qty", "materials_on_site")
    # materials on site are a current stock figure that replaces the previous one (not a running total)
    heads = {}
    for col in ("claimed", "recommended", "prev"):
        k = f"{col}_cents"
        w, v, m = _sum(works, k), _sum(vos, k), _sum(mos, k)
        gross = w + v + m
        ret = cents(D(gross) * rate)
        heads[col] = {"measured_works": w, "variations": v, "materials_on_site": m,
                      "gross": gross, "retention": ret, "net": gross - ret}
    prev_net = heads["prev"]["net"]
    due_claimed = heads["claimed"]["net"] - prev_net
    due_rec = heads["recommended"]["net"] - prev_net
    gap_lines = [
        {"id": l["id"], "gap_cents": l["claimed_cents"] - l["recommended_cents"],
         "formula": f"({l['claimed_qty']} − {l['recommended_qty']}) × {eur(l['rate_cents'])[1:]}"}
        for l in works + vos + mos if l["claimed_cents"] != l["recommended_cents"]
    ]
    gross_gap = heads["claimed"]["gross"] - heads["recommended"]["gross"]
    ret_gap = cents(D(gross_gap) * rate)
    return {
        "retention_rate": str(rate),
        "works": works, "variations": vos, "materials": mos,
        "heads": heads,
        "previous_certified_net_cents": prev_net,
        "amount_due_claimed_cents": due_claimed,
        "amount_due_recommended_cents": due_rec,
        "difference_cents": due_claimed - due_rec,
        "gap_lines": gap_lines,
        "gross_gap_cents": gross_gap,
        "retention_on_gap_cents": ret_gap,
        "formulas": {
            "gross": "measured works + variations + materials on site",
            "retention": f"{rate} × gross",
            "net": "gross − retention",
            "amount_due": "net − previous certified net",
        },
    }


def check_valuation(result: dict) -> list[str]:
    """Identities that must hold. Returns a list of failures (empty = all hold). Code does not approve."""
    bad = []
    for col, h in result["heads"].items():
        if h["measured_works"] + h["variations"] + h["materials_on_site"] != h["gross"]:
            bad.append(f"{col}: heads do not add to gross")
        if h["gross"] - h["retention"] != h["net"]:
            bad.append(f"{col}: gross − retention ≠ net")
    r = result
    if r["amount_due_claimed_cents"] - r["amount_due_recommended_cents"] != r["difference_cents"]:
        bad.append("difference ≠ claimed − recommended")
    if r["gross_gap_cents"] - r["retention_on_gap_cents"] != r["difference_cents"]:
        bad.append("gap lines after retention ≠ difference")
    if sum(g["gap_cents"] for g in r["gap_lines"]) != r["gross_gap_cents"]:
        bad.append("gap lines do not add to gross gap")
    return bad


def build_record(result: dict, project: dict) -> dict:
    """Draft valuation record. Still a draft: not a certificate, not a payment notice."""
    h = result["heads"]
    return {
        "status": "draft",
        "project": project.get("project"),
        "application_no": project.get("application_no"),
        "valuation_date": project.get("valuation_date"),
        "previous_certificate_no": project.get("previous_certificate_no"),
        "currency": project.get("currency"),
        "recommended_amount_due_cents": result["amount_due_recommended_cents"],
        "claimed_amount_due_cents": result["amount_due_claimed_cents"],
        "difference_cents": result["difference_cents"],
        "heads_recommended": h["recommended"],
        "heads_claimed": h["claimed"],
        "previous_certified_net_cents": result["previous_certified_net_cents"],
        "disagreed_lines": result["gap_lines"],
        "formulas": result["formulas"],
        "notice": "Draft for the quantity surveyor. Not a certificate and not a payment notice.",
    }


NUM_RE = re.compile(r"€?\d[\d,]*(?:\.\d+)?%?")


def allowed_figures(result: dict) -> set[str]:
    """Every figure a draft text may quote: formatted from the code result."""
    out = set()

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, int) and not isinstance(o, bool):  # every int in a result is money in cents
            out.add(eur(abs(o))[1:])
        elif isinstance(o, str) and key.endswith("qty"):
            out.add(o)
        elif isinstance(o, (int, str)) and key in ("retention_rate",):
            out.add(f"{D(o) * 100:f}".rstrip("0").rstrip(".") + "%")

    walk(result)
    return out


def unsupported_figures(text: str, result: dict, extra: set[str] | None = None) -> list[str]:
    """Numbers in `text` that are not in the code result (bare small integers, such as 1 or 4, are ignored)."""
    ok = allowed_figures(result) | (extra or set())
    bad = []
    for lid in sorted((l["id"] for k in ("works", "variations", "materials") for l in result[k]), key=len, reverse=True):
        text = text.replace(lid, " ")  # line ids such as 1.1.10 or MOS-1 are identifiers, not figures
    for m in NUM_RE.findall(text):
        tok = m.lstrip("€").rstrip(".,")
        if tok.isdigit() and len(tok) <= 2 or tok in ok:
            continue
        bad.append(m)
    return bad
