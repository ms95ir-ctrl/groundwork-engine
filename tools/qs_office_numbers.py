"""Parse numbers in QS fixture files: English and German separators, space thousands, k/m/Mio/Mrd money.

Used only at the load/compare boundary. Existing English fixtures (18.50, 42.000 t, 0.05) keep the same values.
"""
from __future__ import annotations

from decimal import Decimal

from lib.common import typed_figures, _dot_thousands, _plain_value

MONEY, NUMBER, COUNT, PERCENT, DATE = "money", "number", "count", "percent", "date"


def _dec(v: str) -> Decimal:
    return Decimal(v)


def parse_qty(raw) -> Decimal:
    """A quantity or rate fraction (not scaled money). '42.000' stays 42.000; '59.892,75' is 59892.75; '12 000' is 12000."""
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, bool):
        raise ValueError("not a quantity")
    if isinstance(raw, int):
        return Decimal(raw)
    s = str(raw).strip()
    figs = typed_figures(s)
    if len(figs) == 1 and figs[0][0] in (NUMBER, COUNT, PERCENT, MONEY):
        return _dec(figs[0][1])
    raise ValueError(f"not a quantity: {raw!r}")


def parse_money(raw) -> Decimal:
    """An amount in euros. '12.000 EUR', '12.000' and 'EUR 2.5m' are 12000, 12000 and 2500000.
    A money field with one dot and exactly three digits is thousands (German), unlike a quantity."""
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, bool):
        raise ValueError("not money")
    if isinstance(raw, int):
        return Decimal(raw)
    s = str(raw).strip()
    figs = typed_figures(s)
    if len(figs) == 1 and figs[0][0] == MONEY:
        return _dec(figs[0][1])
    # Prepend EUR so '2.5m' and '12.000' in a money cell scale / group as money (a bare 2.5 stays 2.5).
    figs = typed_figures("EUR " + s)
    if len(figs) == 1 and figs[0][0] in (MONEY, NUMBER):
        return _dec(figs[0][1])
    raise ValueError(f"not money: {raw!r}")


def parse_date(raw) -> str:
    """Return an ISO date if the value is a date (31.10.2026, 31 Oct 2026, 2026-10-31); otherwise the original string."""
    s = str(raw).strip()
    figs = typed_figures(s)
    if len(figs) == 1 and figs[0][0] == DATE:
        return figs[0][1]
    return s
