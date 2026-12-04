"""Numbered-list markers at the start of a line are not figures; everything else still is (C1, CEO addition)."""
import pytest

from lib.common import figures_in, unsupported_figures

SRC = {"extension_days": 10, "finish": "2026-07-17"}


@pytest.mark.parametrize("marker", ["1.", "2)", "(3)", "  4.", "\t5)", "10.", "(12)"])
def test_list_marker_is_not_a_figure(marker):
    assert unsupported_figures(f"{marker} Check the programme.", SRC) == set()


def test_marker_ignored_but_invented_number_in_same_text_still_flagged():
    draft = "Summary:\n1. Extension is 10 days.\n2) Impact is 913 days.\n(3) Finish 2026-07-17."
    assert unsupported_figures(draft, SRC) == {"913"}


def test_decimals_and_numbers_inside_a_sentence_still_count():
    assert unsupported_figures("1.5 days late", SRC) == {"1.5"}
    assert unsupported_figures("See item 3. Then stop.", SRC) == {"3"}
    assert unsupported_figures("Total 2) of them", SRC) == {"2"}
    assert unsupported_figures("1.\n2.5 days", SRC) == {"2.5"}


def test_marker_needs_whitespace_after_it():
    assert figures_in("3)x") == figures_in("3)x", skip_list_markers=True)


def test_sources_are_not_filtered_and_default_figures_in_is_unchanged():
    assert figures_in("1. one") == {"1"}
    assert figures_in("1. one", skip_list_markers=True) == set()
    # a number a source states as a list marker still supports the same number in a sentence
    assert unsupported_figures("There are 7 items.", "7. Seven items") == set()
