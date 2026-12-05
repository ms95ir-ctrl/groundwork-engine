"""parse_qty / parse_money / parse_date for QS fixture variants (German formats, scaled money)."""
from decimal import Decimal

from tools.qs_office_numbers import parse_date, parse_money, parse_qty


def test_existing_english_values_are_unchanged():
    assert parse_qty("18.50") == Decimal("18.50")
    assert parse_qty("42.000") == Decimal("42.000")          # a tonne quantity, not 42000
    assert parse_qty("0.05") == Decimal("0.05")
    assert parse_money("1650.00") == Decimal("1650.00")
    assert parse_money("85000.00") == Decimal("85000.00")


def test_german_and_space_formats():
    assert parse_qty("59.892,75") == parse_money("59.892,75") == Decimal("59892.75")
    assert parse_qty("12 000") == Decimal("12000")
    assert parse_money("12.000 EUR") == parse_money("12.000") == Decimal("12000")
    assert parse_date("31.10.2026") == parse_date("31 Oct 2026") == parse_date("2026-10-31") == "2026-10-31"


def test_scaled_money_is_strict():
    assert parse_money("EUR 2.5m") == parse_money("2.5m") == parse_money("2.5 Mio") == Decimal("2500000")
    assert parse_money("€1.2k") == Decimal("1200")
    assert parse_money("2.5") == Decimal("2.5")               # a bare 2.5 is not 2,500,000
