"""Budget against forecast: pure code maths. Money is integer cents; progress is Decimal.

Spec: PR #71 sketch 02 (commitment-based forecast is the draft recommendation; CPI-style IEAC is comparison).
The 10% divergence threshold is a project rule, not an AACE variance threshold. Synthetic data only.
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
THRESHOLD = Decimal("0.10")


class CalcRefusal(ValueError):
    """A divisor or input is missing or zero: refuse, never invent."""


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else parse_qty(x)


def cents(x) -> int:
    return int(D(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def eur_to_cents(s) -> int:
    return cents(parse_money(s) * 100)


def eur(c: int) -> str:
    sign = "-" if c < 0 else ""
    return f"{sign}€{abs(c) // 100:,}.{abs(c) % 100:02d}"


def pct2(x: Decimal) -> str:
    return f"{(D(x) * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def _read(text):
    return list(csv.DictReader(io.StringIO(text)))



def _project(path: Path) -> dict:
    p = json.loads(Path(path).read_text())
    for k in ("valuation_date", "cutoff_date"):
        if k in p:
            p[k] = parse_date(p[k])
    return p

def load_fixture_bundle(folder: Path = FIXTURES) -> dict:
    folder = Path(folder)
    return {"packages": _read((folder / "packages.csv").read_text()),
            "risks": _read((folder / "risks.csv").read_text()),
            "project": _project(folder / "project.json")}


def _progress(row: dict):
    """Return (progress Decimal, kind, qty_budget, qty_installed, basis text)."""
    basis = (row.get("progress_basis") or "").strip()
    if basis == "quantity":
        qb, qi = row.get("qty_budget", "").strip(), row.get("qty_installed", "").strip()
        if not qb or not qi:
            raise CalcRefusal(f"{row['package']}: quantity progress needs qty_budget and qty_installed")
        if D(qb) == 0:
            raise CalcRefusal(f"{row['package']}: qty_budget is zero; progress refused")
        return D(qi) / D(qb), "quantity", D(qb), D(qi), f"{qi} / {qb}"
    m = re.fullmatch(r"stated_(\d*\.?\d+)", basis)
    if m:
        p = D(m.group(1))
        return p, "stated", None, None, f"stated {p} (time-related, a project assumption)"
    raise CalcRefusal(f"{row.get('package')}: no progress (basis {basis!r}); forecast refused")


def compute_package(row: dict, threshold: Decimal = THRESHOLD) -> dict:
    code = row["package"]
    B, C, AC = (eur_to_cents(row[k]) for k in ("budget_eur", "committed_eur", "invoiced_eur"))
    p, kind, qb, qi, p_text = _progress(row)
    ev = cents(D(B) * (qi / qb if kind == "quantity" else p))
    open_c = max(C - AC, 0)
    uncomm = max(B - C, 0)
    etc_c = open_c + uncomm
    eac_c = AC + etc_c
    if AC == 0:
        cpi, eac_cpi = None, None   # refused: invoiced is zero
        cpi_text = "refused: invoiced is zero"
    else:
        cpi = (D(ev) / D(AC)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if p == 0 or (kind == "quantity" and qi == 0):
            eac_cpi = None
        elif kind == "quantity":
            eac_cpi = cents(D(AC) * qb / qi)
        else:
            eac_cpi = cents(D(AC) / p)
        cpi_text = f"{eur(ev)[1:]} / {eur(AC)[1:]} = {cpi}"
    etc_cpi = None if eac_cpi is None else eac_cpi - AC
    flag, div = False, None
    if eac_cpi is not None and B != 0:
        div = abs(D(eac_c - eac_cpi)) / D(B)
        flag = div >= threshold
    return {
        "package": code, "description": row.get("description", ""),
        "budget_cents": B, "committed_cents": C, "invoiced_cents": AC,
        "progress": str(p), "progress_kind": kind, "progress_text": p_text,
        "ev_cents": ev, "cpi": None if cpi is None else str(cpi), "cpi_text": cpi_text,
        "open_commitment_cents": open_c, "uncommitted_budget_cents": uncomm,
        "etc_commit_cents": etc_c, "eac_commit_cents": eac_c,
        "eac_cpi_cents": eac_cpi, "etc_cpi_cents": etc_cpi,
        "vac_commit_cents": B - eac_c,
        "vac_cpi_cents": None if eac_cpi is None else B - eac_cpi,
        "divergence": None if div is None else pct2(div),
        "flag": flag,
        "formulas": {
            "ev": "budget × progress", "open_commitment": "max(committed − invoiced, 0)",
            "uncommitted_budget": "max(budget − committed, 0)",
            "etc_commit": "open commitment + uncommitted budget", "eac_commit": "invoiced + ETC_commit",
            "eac_cpi": "invoiced × qty_budget / qty_installed" if kind == "quantity" else "invoiced / progress",
            "vac": "budget − EAC", "flag": f"|EAC_commit − EAC_cpi| / budget ≥ {threshold * 100:f}%",
        },
    }


def compute_forecast(bundle: dict) -> dict:
    thr = D(bundle.get("project", {}).get("divergence_flag_threshold", THRESHOLD))
    pkgs = [compute_package(r, thr) for r in bundle["packages"]]
    risks = [{"risk_id": r["risk_id"], "description": r["description"],
              "allowance_cents": eur_to_cents(r["allowance_eur"]), "status": r.get("status", "unaccepted")}
             for r in bundle["risks"]]
    s = lambda k: sum(p[k] for p in pkgs)
    risk_sum = sum(r["allowance_cents"] for r in risks)
    tot = {
        "budget_cents": s("budget_cents"), "committed_cents": s("committed_cents"),
        "invoiced_cents": s("invoiced_cents"), "ev_cents": s("ev_cents"),
        "etc_commit_cents": s("etc_commit_cents"), "eac_commit_cents": s("eac_commit_cents"),
        "eac_cpi_cents": None if any(p["eac_cpi_cents"] is None for p in pkgs) else s("eac_cpi_cents"), "vac_commit_cents": s("vac_commit_cents"),
        "risks_cents": risk_sum,
    }
    tot["eac_commit_with_risks_cents"] = tot["eac_commit_cents"] + risk_sum
    tot["etc_commit_with_risks_cents"] = tot["etc_commit_cents"] + risk_sum
    tot["vac_commit_with_risks_cents"] = tot["budget_cents"] - tot["eac_commit_with_risks_cents"]
    return {"packages": pkgs, "risks": risks, "totals": tot,
            "flagged": [p["package"] for p in pkgs if p["flag"]],
            "note": "Portfolio figures are sums of the lines, not a second method. Risks are at full allowance, unaccepted, outside EAC_commit."}


def check_forecast(result: dict) -> list[str]:
    bad = []
    for p in result["packages"]:
        if p["eac_commit_cents"] != p["invoiced_cents"] + p["etc_commit_cents"]:
            bad.append(f"{p['package']}: EAC ≠ invoiced + ETC")
        if p["vac_commit_cents"] != p["budget_cents"] - p["eac_commit_cents"]:
            bad.append(f"{p['package']}: VAC ≠ budget − EAC")
        if p["eac_cpi_cents"] is not None and p["etc_cpi_cents"] != p["eac_cpi_cents"] - p["invoiced_cents"]:
            bad.append(f"{p['package']}: ETC_cpi ≠ EAC_cpi − invoiced")
    t = result["totals"]
    if t["eac_commit_cents"] != t["invoiced_cents"] + t["etc_commit_cents"]:
        bad.append("totals: EAC ≠ invoiced + ETC")
    if t["vac_commit_cents"] != t["budget_cents"] - t["eac_commit_cents"]:
        bad.append("totals: VAC ≠ budget − EAC")
    return bad


NUM_RE = re.compile(r"€?\d[\d,]*(?:\.\d+)?%?")


def allowed_figures(result: dict) -> set[str]:
    out = set()

    def walk(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, k)
        elif isinstance(o, list):
            for v in o:
                walk(v, key)
        elif isinstance(o, int) and not isinstance(o, bool) and key.endswith("cents"):
            out.add(eur(abs(o))[1:])
        elif isinstance(o, str) and key in ("divergence", "cpi", "progress"):
            out.add(o)

    walk(result)
    return out


def unsupported_figures(text: str, result: dict, extra: set[str] | None = None) -> list[str]:
    ok = allowed_figures(result) | (extra or set())
    bad = []
    for m in NUM_RE.findall(text):
        tok = m.lstrip("€").rstrip(".,")
        if tok.isdigit() and len(tok) <= 2 or tok in ok:
            continue
        bad.append(m)
    return bad
