"""Pins the evidence parser: all five recorded drafts of B1 run 90fc275869dd load, including the plain-fence narrative."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay_unverified import recorded_drafts  # noqa: E402


def test_all_five_drafts_load():
    d = recorded_drafts()
    assert [n for n, _ in d] == ["gather", "normalise", "normalise", "study", "narrative"]


def test_narrative_is_the_recorded_text():
    text = dict(recorded_drafts())["narrative"]
    assert text.startswith("The total amount is") and "```" not in text


def test_four_backtick_drafts_keep_their_inner_json_fence():
    for name, draft in recorded_drafts()[:4]:
        assert draft.startswith("```json") and draft.rstrip().endswith("```"), name
