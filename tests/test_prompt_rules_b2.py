"""B2: the figure-rules and sign-off rules reach the model (the loader sends only `## <name>` sections)."""
import re
from pathlib import Path

import pytest

from engine.registry import prompt_loader_for

ROOT = Path(__file__).resolve().parents[1] / "tools"
FIXED = ["contracts/change-register", "contracts/notice-deadline-tracking", "planner/three-week-look-ahead",
         "qs-office/budget-against-forecast", "site-gate/labour-and-plant-records", "site-gate/weekly-progress-report"]
SIGNED = [("site-gate/weekly-progress-report", "weekly_study"), ("site-gate/weekly-progress-report", "weekly_issues"),
          ("contracts/notice-deadline-tracking", "draft_notice"), ("planner/three-week-look-ahead", "draft_note")]


@pytest.mark.parametrize("tool", FIXED)
def test_every_section_carries_the_figure_rules(tool):
    load = prompt_loader_for(ROOT / tool)
    names = re.findall(r"(?m)^## (\S+)", (ROOT / tool / "prompts.md").read_text())
    assert names
    for n in names:
        assert "FIGURE RULES" in load(n) and '"not given"' in load(n), (tool, n)


ENDING = ("ENDING: End with the last required sentence (named where this prompt requires one) or with the last content item. "
          "Write nothing after it. No thank-you, courtesy or closing sentence.")
OPENING = "OPENING: Start directly with the first content item. No greeting or salutation."


def _ending_line(text):
    lines = [l for l in text.splitlines() if l.startswith("ENDING:")]
    assert len(lines) == 1, lines
    return lines[0]


@pytest.mark.parametrize("tool,name", SIGNED)
def test_message_sections_end_after_last_required_item(tool, name):
    """B2 run4: any conditional about a signer invited a role line, so the rule is one plain positive sentence
    (replaces the earlier check for the 'SIGN-OFF RULE' wording; exact text, so stricter)."""
    text = prompt_loader_for(ROOT / tool)(name)
    assert _ending_line(text) == ENDING
    opening = [l for l in text.splitlines() if l.startswith("OPENING:")]
    assert opening == [OPENING]
    assert "SIGN-OFF RULE" not in text


@pytest.mark.parametrize("tool,name", SIGNED)
def test_sign_off_rule_leaves_nothing_quotable(tool, name):
    """The rules must not contain a phrase a model could copy into its output (run3 leaked 'no name',
    run4 'Role: not given' and a bare 'Site Manager')."""
    text = prompt_loader_for(ROOT / tool)(name)
    for leak in ("[Your Name]", "no name", "Sign-off as", "Best regards", "write no name", "Role:", "Site Manager",
                 "signer", "signer role", "Thank you", "Dear", "Kind regards", "Hello", "Hi "):
        assert leak not in text, (tool, name, leak)
    for line in (_ending_line(text), OPENING):
        low = line.lower()
        for word in ("role", "name", "signature", "signer", "sign-off", "placeholder", "not given"):
            assert not re.search(r"\b%s\b" % re.escape(word), low), (tool, name, word)
    end = _ending_line(text).lower()
    for word in ("role", "name", "signature", "signer", "sign-off", "placeholder", "not given"):
        assert not re.search(r"\b%s\b" % re.escape(word), end), (tool, name, word)  # 'named' (prescribed wording) is fine


def test_not_given_is_scoped_to_asked_values():
    for tool in FIXED:
        s = (ROOT / tool / "prompts.md").read_text()
        assert 'If a value is missing, write "not given".' not in s
        assert "If a value this prompt asks for is missing" in s and "never add a line of its own" in s


def test_look_ahead_loading_and_week_rules():
    load = prompt_loader_for(ROOT / "planner/three-week-look-ahead")
    assert "never judge it from the dates" in load("study") and "no week labels" in load("study")
    note = load("draft_note")
    for needle in ("W1, W2, W3", "never add days across activities", "only when its flag in DATA is OVER"):
        assert needle in note
    study = load("study")
    assert "do not\ncomment on how a material is classified" in study or "do not comment on how a material is classified" in study.replace("\n", " ")
    assert "same\nweek" not in study and "in the same week," not in study.split("DATA here has no week labels")[0]
    assert "DATA.flags.need_by_past" in note


def test_weekly_study_asks_only_about_listed_items():
    """B2 run5: the draft claimed 'plan items with no work' although DATA has only plan_lines, daily_rows, unsigned
    (and the calc shows all three plan items with work, unplanned = [])."""
    text = prompt_loader_for(ROOT / "site-gate/weekly-progress-report")("weekly_study")
    assert "one question per date in DATA.unsigned" in text and '"Unsigned days: none"' in text
    assert "no preamble stating a status DATA does not give" in text
    assert "Do not state or ask anything about activities off the plan or plan items without work" in text
    assert "list questions for the project manager: unsigned or missing days" not in text


def test_look_ahead_study_has_fixed_lines_only():
    study = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("study")
    for label in ('"No crew:"', '"No material:"', '"Started before the data date:"', '"Crew on two activities:"'):
        assert label in study
    assert "or none" in study and "No heading and no other activity or material" in study
    assert "likely make-ready" not in study and "make-ready issues" not in study
