"""Figure kinds and German formats in lib/common (unsupported_figures, figures_in, typed_figures)."""
from decimal import Decimal

from lib.common import figures_in, source_figures, typed_figures, unsupported_figures

P, M, D, N = "percent", "money", "date", "number"


# ---- separators (German and English) --------------------------------------------------------

def test_german_and_english_amounts_normalise_to_the_same_value():
    assert typed_figures("59.892,75") == [(N, "59892.75")] == typed_figures("59,892.75")
    assert typed_figures("1.234,5") == [(N, "1234.5")]
    assert typed_figures("12,4") == [(N, "12.4")]                     # one comma, not a 3-digit group: decimal
    assert typed_figures("1.234.567") == [(N, "1234567")]             # dots in groups of three: German thousands


def test_ambiguous_single_separator_rule():
    assert typed_figures("1.234") == [(N, "1.234")]                   # one dot = decimal (the engine's own data)
    assert typed_figures("1,234") == [(N, "1234")]                    # one comma + 3 digits = English thousands
    assert typed_figures("1,2,3") == [(N, "1"), (N, "2"), (N, "3")]   # a comma list


def test_versions_item_numbers_and_trailing_zeros_stay_as_written():
    assert typed_figures("item 1.1.10 and v2.1.05") == [(N, "1.1.10")]   # v2.1.05 starts in a word: not a figure
    assert typed_figures("2.1.05") == [(N, "2.1.05")]
    assert typed_figures("55,265.30") == [(N, "55265.30")] and typed_figures("55,265.3") == [(N, "55265.3")]
    assert typed_figures("-4,627.45") == [(N, "-4627.45")]


def test_list_markers_are_skipped_in_drafts_only():
    text = "1. Claimed 500.\n2) Paid 300.\n(3) Left 200.\nThe 1.5 m step."
    assert figures_in(text, skip_list_markers=True) == {"500", "300", "200", "1.5"}
    assert {"1", "2", "3"} <= figures_in(text)


# ---- dates ---------------------------------------------------------------------------------

def test_german_iso_and_long_dates_are_the_same_date():
    assert typed_figures("31.10.2026") == typed_figures("2026-10-31") == typed_figures("31 October 2026") == [(D, "2026-10-31")]
    assert typed_figures("1.2.2027") == [(D, "2027-02-01")]
    assert typed_figures("31.02.2026") == [(N, "31.02"), (N, "2026")] or D not in {k for k, _ in typed_figures("31.02.2026")}


# ---- kinds in drafts -----------------------------------------------------------------------

def test_kinds_from_markers():
    assert typed_figures("5%") == typed_figures("5 %") == typed_figures("5 percent") == typed_figures("5,0 Prozent") == [(P, "5")]
    assert typed_figures("EUR 59,892.75") == typed_figures("€59.892,75") == typed_figures("59.892,75 EUR") == [(M, "59892.75")]
    assert typed_figures("5,989,275 cents") == [(M, "59892.75")]
    assert typed_figures("application 4") == [(N, "4")]


# ---- kinds in sources (field names) -----------------------------------------------------------

def test_source_kinds_from_field_names():
    s = source_figures({"retention_rate": "0.05", "amount_due_cents": 5989275, "fee_pct": 2.5, "net_eur": "100.00",
                        "unit_rate": 0.5, "application_no": 4, "valuation_date": "31.10.2026"})
    assert (P, "5") in s and (P, "2.5") in s
    assert (M, "59892.75") in s and (N, "5989275") in s and (M, "100.00") in s
    assert (P, "50") not in s                                        # unit_rate is a price, not a rate
    assert ("count", "4") in s and (P, "4") not in s and (M, "4") not in s and (N, "4") not in s   # application_no: a counter
    assert (D, "2026-10-31") in s


# ---- matching rules ------------------------------------------------------------------------

SRC = {"retention_rate": "0.05", "claimed_cents": 5989275, "difference": "4,627.45", "application_no": 4,
       "valuation_date": "2026-10-31"}


def test_percent_matches_only_percent():
    assert unsupported_figures("Retention 5%.", SRC) == set()
    assert unsupported_figures("Retention 4%.", SRC) == {"4"}        # 4 is a count here, not a percent
    assert unsupported_figures("Retention 0.05%.", SRC) == {"0.05"}


def test_money_matches_money_or_an_amount_shaped_number():
    assert unsupported_figures("Claimed EUR 59,892.75; difference €4.627,45.", SRC) == set()
    assert unsupported_figures("Claimed 5,989,275 cents.", SRC) == set()
    assert unsupported_figures("Pay EUR 4.", SRC) == {"4"}
    assert unsupported_figures("Claimed EUR 59,892.", SRC) == {"59892"}


def test_date_matches_only_date():
    assert unsupported_figures("Valued 31.10.2026, 31 October 2026 and 2026-10-31.", SRC) == set()
    assert unsupported_figures("Valued 4.10.2026.", SRC) == {"2026-10-04"}


def test_plain_numbers_keep_the_old_behaviour():
    assert unsupported_figures("Application 4; 5989275 cents in the record.", SRC) - {"59892.75"} == set()
    assert unsupported_figures("It is 4627.45 and 7.", SRC) == {"7"}


def test_text_sources_are_typed_by_their_own_markers():
    assert unsupported_figures("Rate 12.5%.", "the variance is 12.5% of budget") == set()
    assert unsupported_figures("Rate 12.5%.", "the variance is 12.5 of budget") == {"12.5"}
    assert unsupported_figures("Pay EUR 1,200.", "EUR 1,200 agreed") == set()


# ---- C&C review of d23ac3a ------------------------------------------------------------------

def test_percent_field_names_by_word_part():
    for key in ("percent_complete", "pct_complete", "progress_percent", "percentage", "fee_pct"):
        assert unsupported_figures("It is 50% done.", {key: 50}) == set(), key
    assert unsupported_figures("It is 50% done.", {"percentiles": 50}) == {"50"}      # a word part, not a substring
    assert unsupported_figures("It is 50% done.", {"progress": 50}) == {"50"}


def test_money_matches_a_plain_number_of_equal_value():
    assert unsupported_figures("Total EUR 12,500.", {"total": 12500}) == set()
    assert unsupported_figures("Total EUR 340.", "The total was 340.") == set()
    assert unsupported_figures("Total EUR 12,500.00.", {"total": 12500}) == set()


def test_counts_and_identifiers_are_never_money_sources():
    for key in ("application_no", "item_number", "invoice_id", "id", "row_count", "page_index", "works_rows",
                "steps_total", "findings_total", "line", "version"):
        assert unsupported_figures("Pay EUR 4.", {key: 4}) == {"4"}, key
        assert unsupported_figures("See 4.", {key: 4}) == set(), key                  # a plain number still matches
    assert unsupported_figures("Pay EUR 4.", {"findings_by_severity": {"medium": 4}}) == {"4"}
    assert unsupported_figures("Pay EUR 4.", '[draft] data only: {"application_no": 4, "works_rows": 4}') == {"4"}
    assert unsupported_figures("Pay EUR 4.", '{"fee": 4}') == set()


def test_figures_compare_by_numeric_value():
    assert unsupported_figures("It is 12,500.00.", {"total": 12500}) == set()
    assert unsupported_figures("It is 12500.", {"total": "12,500.00"}) == set()
    assert unsupported_figures("Rate 5.0%.", {"rate_pct": 5}) == set()
    assert unsupported_figures("It is 12,500.01.", {"total": 12500}) == {"12500.01"}
    assert unsupported_figures("Valued 2026-10-31.", {"total": 20261031}) == {"2026-10-31"}   # a date is never a number


def test_short_integer_enumeration_with_one_comma_is_read_as_a_decimal_fail_safe():
    """Documented choice: 'pages 1,2 and 3' reads '1,2' as the German decimal 1.2 (one comma, not a 3-digit group),
    because '1,2' really is 1.2 in German text and must not silently become two integers. Against sources with
    1, 2, 3 the draft is flagged (a safe false positive, never a false pass). With two or more commas it is a list."""
    assert unsupported_figures("See pages 1,2 and 3.", {"pages": [1, 2, 3]}) == {"1.2"}
    assert unsupported_figures("See pages 1,2,3.", {"pages": [1, 2, 3]}) == set()
    assert unsupported_figures("Length 1,2 m.", {"length_m": 1.2}) == set()


# ---- C&C follow-ups (non-blocking) ----------------------------------------------------------

def test_percent_sources_never_support_money():
    assert unsupported_figures("Above EUR 100.", {"threshold_pct": 100}) == {"100"}
    assert unsupported_figures("Above 100%.", {"threshold_pct": 100}) == set()
    assert unsupported_figures("Threshold 100.", {"threshold_pct": 100}) == set()      # a plain number still matches
    assert unsupported_figures("Pay EUR 0.05.", {"retention_rate": "0.05"}) == {"0.05"}


def test_quantity_and_time_fields_never_support_money():
    assert unsupported_figures("Cost EUR 340.", {"qty": 340}) == {"340"}
    assert unsupported_figures("Cost EUR 340.", {"total": 340}) == set()
    assert unsupported_figures("Cost EUR 12.", {"delay_days": 12}) == {"12"}
    assert unsupported_figures("Cost EUR 2026.", {"year": 2026}) == {"2026"}
    for key in ("quantity", "days", "hours", "weeks", "month", "n_items", "activities", "relationships",
                "length_m", "area_m2", "volume_m3", "steel_t", "mass_kg", "progress_weeks"):
        assert unsupported_figures("Cost EUR 7.", {key: 7}) == {"7"}, key
        assert unsupported_figures("It is 7.", {key: 7}) == set(), key
    for key in ("total", "net", "item_cost", "unit_rate", "tm"):                           # still money sources
        assert unsupported_figures("Cost EUR 7.", {key: 7}) == set(), key


def test_number_after_a_counter_word_in_text_is_a_count():
    assert unsupported_figures("Pay EUR 4.", "This is application 4.") == {"4"}
    assert unsupported_figures("This is application 4.", "This is application 4.") == set()
    for src in ("see page 12", "Step 12 failed", "item 12", "clause 12", "Rev. 12", "drawing #12", "No. 12"):
        assert unsupported_figures("Pay EUR 12.", src) == {"12"}, src
        assert unsupported_figures("It is 12.", src) == set(), src
    assert unsupported_figures("Pay EUR 12.", "the total was 12") == set()
    assert unsupported_figures("Valued 2026-10-31.", "application 4 valued 2026-10-31") == set()


def test_ratio_does_not_support_a_percentage():
    assert unsupported_figures("Half: 50%.", {"ratio": 0.5}) == {"50"}
    assert unsupported_figures("Ratio 0.5.", {"ratio": 0.5}) == set()


# ---- C&C follow-ups, round 2 ------------------------------------------------------------------

def test_programme_durations_and_float_never_support_money():
    for key in ("duration", "float", "lag", "total_float", "free_float", "activity_duration"):
        assert unsupported_figures("Cost EUR 12.", {key: 12}) == {"12"}, key
        assert unsupported_figures("It takes 12.", {key: 12}) == set(), key


def test_number_with_a_unit_word_in_text_is_a_quantity():
    assert unsupported_figures("Pay EUR 12.", "a delay of 12 days") == {"12"}
    assert unsupported_figures("Pay EUR 340.", "excavated 340 m3") == {"340"}
    assert unsupported_figures("A delay of 12.", "a delay of 12 days") == set()
    assert unsupported_figures("Excavated 340.", "excavated 340 m3") == set()
    for src in ("12 working days", "12 weeks", "12 hrs", "12 m²", "12 kg", "12 t", "12 tonnes", "12 mm"):
        assert unsupported_figures("Pay EUR 12.", src) == {"12"}, src
    assert unsupported_figures("Pay EUR 12.", "budget EUR 12 m") == set()            # currency before: money, not metres
    assert unsupported_figures("Valued 2026-10-31.", "valued 31 October 2026 after 12 days") == set()   # dates unaffected
    assert unsupported_figures("Pay EUR 12.", "12 items") == set()                     # 'items' is not a unit word (documented)


def test_rate_fraction_supports_the_percent_only():
    assert unsupported_figures("Retention 5%.", {"retention_rate": 0.05}) == set()
    assert unsupported_figures("Retention 5.", {"retention_rate": 0.05}) == {"5"}       # strict: a bare 5 is not 5%
    assert unsupported_figures("Retention 0.05.", {"retention_rate": 0.05}) == set()


def test_section_number_in_a_draft_is_flagged_when_not_in_the_data():
    """Documented: draft-side counter words are not exempt; 'Section 3' is a figure like any other."""
    assert unsupported_figures("Section 3 total EUR 3,000.", {"total": 3000}) == {"3"}
    assert unsupported_figures("Section 3 total EUR 3,000.", {"total": 3000, "section_no": 3}) == set()


# ---- C&C follow-ups, round 3 ------------------------------------------------------------------

def test_scaled_money_m_k_mio_mrd():
    """2.5m = 2,500,000 (k=1e3, m/Mio=1e6, Mrd=1e9). Strict: a bare 2.5 is not that amount.
    'EUR 2.5m' is one money figure (not a leftover 2). 'EUR 12 m' (currency before, space, m) stays 12.
    340 m3 stays a quantity."""
    for src in ("EUR 2.5m", "2.5 m EUR", "EUR 2.5 Mio", "€2.5m", "2.5m EUR"):
        assert typed_figures(src) == [(M, "2500000")], src
        assert unsupported_figures("The budget is EUR 2,500,000.", src) == set(), src
        assert unsupported_figures("The budget is EUR 2.5m.", {"total": 2500000}) == set()
        assert unsupported_figures("The budget is EUR 2.5.", src) == {"2.5"}, src
    assert typed_figures("EUR 2.5m") == [(M, "2500000")]          # not '2'
    assert typed_figures("€1.2k") == [(M, "1200")]
    assert typed_figures("EUR 1.5 Mrd") == [(M, "1500000000")]
    assert typed_figures("EUR 12 m") == [(M, "12")]
    assert unsupported_figures("Pay EUR 12.", "budget EUR 12 m") == set()
    assert unsupported_figures("Pay EUR 340.", "excavated 340 m3") == {"340"}
    assert unsupported_figures("Excavated 340.", "excavated 340 m3") == set()


def test_space_and_dot_thousands_next_to_currency():
    for src in ("12 000 EUR", "EUR 12 000", "12.000 EUR", "EUR 12.000",
                "12\u00A0000 EUR", "12\u2009000 EUR", "12\u202F000 EUR"):
        assert typed_figures(src) == [(M, "12000")], repr(src)
        assert unsupported_figures("Pay EUR 12,000.", src) == set(), repr(src)
    assert typed_figures("1.234") == [(N, "1.234")]                 # no currency: still a decimal
    assert typed_figures("59.892,75") == [(N, "59892.75")]
    assert typed_figures("31.10.2026") == [(D, "2026-10-31")]
    assert unsupported_figures("Valued 31.10.2026.", "59.892,75 EUR on 31.10.2026") == set()


def test_short_month_names_english_and_german():
    for src in ("31 Oct 2026", "31 Oct. 2026", "31. Okt. 2026", "31. Okt 2026", "31 Okt 2026"):
        assert typed_figures(src) == [(D, "2026-10-31")], src
        assert unsupported_figures("Valued 31.10.2026.", src) == set(), src
    assert typed_figures("1 Mrz 2026") == typed_figures("1. Mär. 2026") == [(D, "2026-03-01")]
    assert typed_figures("30 Sept 2026") == [(D, "2026-09-30")]
    assert typed_figures("15 Dez 2026") == typed_figures("15 Dec 2026") == [(D, "2026-12-15")]
    assert typed_figures("5 Mai 2026") == [(D, "2026-05-05")]
    assert unsupported_figures("31. Okt. 2026", {"valuation_date": "2026-10-31"}) == set()  # also as a whole draft


def test_plural_units_tons_and_litres():
    assert unsupported_figures("Pay EUR 12.", "12 tons") == {"12"} and unsupported_figures("Pay EUR 12.", "12 litres") == {"12"} and unsupported_figures("It is 12.", "12 tons and 12 litres") == set()


# ---- C&C follow-ups after cfe3b0d --------------------------------------------------------------

def test_space_thousands_without_currency_never_support_money():
    """Space-grouped thousands with no currency, or with a counter/unit word next to the group
    (pcs, items, Stk, count, nos), are a count or quantity and never support money.
    '12 000 EUR' still supports EUR 12,000."""
    for src in ("items 12 000", "12 000 items", "12 000 pcs", "the count is 12 000"):
        assert unsupported_figures("Pay EUR 12,000.", src) == {"12000"}, src
    assert unsupported_figures("Pay EUR 12,000.", "12 000 EUR") == set()


def test_long_month_date_accepts_optional_day_dot():
    """A line starting '1. October 2026' is a date; the optional day-dot is not a list marker."""
    assert typed_figures("1. October 2026", skip_list_markers=True) == [(D, "2026-10-01")]
    assert typed_figures("1. October 2026") == [(D, "2026-10-01")]
    assert unsupported_figures("1. October 2026", {"valuation_date": "2026-10-01"}) == set()


def test_spaced_capital_M_stays_unscaled_and_bn_billion_are_not_multipliers():
    """'EUR 2.5 M' (currency before, space, capital M) stays 2.5, same as 'EUR 12 m'.
    bn and billion are not multipliers: 'EUR 2.5 bn' and 'EUR 2.5 billion' stay 2.5."""
    assert typed_figures("EUR 2.5 M") == [(M, "2.5")]
    assert unsupported_figures("Pay EUR 2.5.", "budget EUR 2.5 M") == set()
    assert unsupported_figures("Pay EUR 2,500,000.", "budget EUR 2.5 M") == {"2500000"}
    for src in ("EUR 2.5 bn", "EUR 2.5 billion"):
        assert typed_figures(src) == [(M, "2.5")], src
        assert unsupported_figures("Pay EUR 2.5.", src) == set(), src
        assert unsupported_figures("Pay EUR 2,500,000.", src) == {"2500000"}, src


def test_iso_datetime_clock_parts_are_not_numbers():
    """Event timestamps in run data are ISO datetimes (e.g. 2026-12-05T06:21:04.489Z).
    The date is a DATE; minute and second must not become NUMBERs. Otherwise EUR 4 is
    wrongly supported whenever a stored ts has minutes or seconds equal to 04
    (engine/test_chat_c2.py::test_chat_c2_money_needs_money_not_a_count)."""
    ts = "2026-12-05T06:21:04.489Z"
    assert typed_figures(ts) == [(D, "2026-12-05")]
    assert unsupported_figures("The difference is EUR 4.", {"ts": ts}) == {"4"}
    assert unsupported_figures("The difference is EUR 21.", {"ts": ts}) == {"21"}
    assert unsupported_figures("Valued 2026-12-05.", {"ts": ts}) == set()
    # space separator and a timezone offset must not leak clock parts either
    assert typed_figures("2026-12-05 06:21:04") == [(D, "2026-12-05")]
    assert typed_figures("2026-12-05T06:21:04+01:00") == [(D, "2026-12-05")]
    assert unsupported_figures("Pay EUR 4.", "logged at 2026-12-05T06:04:21.001Z") == {"4"}


def test_count_four_never_supports_money_across_hash_seeds():
    """PYTHONHASHSEED is random per process. source_figures/_index use sets, but the
    money/count decision is by membership (a COUNT never supports money; a NUMBER of
    the same value does). The result must be the same under every hash seed, including
    when an event timestamp's seconds are 04."""
    import json, os, subprocess, sys
    snippet = (
        "import json, os, sys; sys.path.insert(0, os.getcwd()); "
        "from lib.common import unsupported_figures, source_figures, typed_figures; "
        "src = {'application_no': 4, 'works_rows': 4, "
        "'events': [{'ts': '2026-12-05T06:25:04.123Z', 'seq': 4}]}; "
        "print(json.dumps({"
        "'typed': typed_figures('2026-12-05T06:25:04.123Z'), "
        "'unsupported': sorted(unsupported_figures('The difference is EUR 4.', src)), "
        "'kinds_for_4': sorted((k, v) for k, v in source_figures(src) if v == '4')"
        "}))"
    )
    results = []
    for seed in ("0", "1", "4", "21", "42", "99", "128", "200"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": os.getcwd()}
        r = subprocess.run([sys.executable, "-c", snippet], cwd=os.getcwd(),
                           env=env, capture_output=True, text=True)
        assert r.returncode == 0, (seed, r.stderr)
        results.append(json.loads(r.stdout))
    assert all(x["typed"] == [["date", "2026-12-05"]] for x in results)
    assert all(x["unsupported"] == ["4"] for x in results)
    assert all(x["kinds_for_4"] == [["count", "4"]] for x in results)
