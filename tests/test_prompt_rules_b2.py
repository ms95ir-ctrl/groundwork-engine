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
    # run6: the materials-to-check list moved from the model (run4/5: 'only DATA.flags.need_by_past') to code, so the
    # field is now named only inside the do-not-restate sentence (replaces the earlier 'DATA.flags.need_by_past' check)
    assert "flags.need_by_past and outside_window: code shows those beside the note" in note.replace("\n", " ")
    assert "only the materials listed in" not in note


def test_weekly_study_asks_only_about_listed_items():
    """B2 run5: the draft claimed 'plan items with no work' although DATA has only plan_lines, daily_rows, unsigned
    (and the calc shows all three plan items with work, unplanned = [])."""
    text = prompt_loader_for(ROOT / "site-gate/weekly-progress-report")("weekly_study")
    assert "one question per date in DATA.unsigned" in text and '"Unsigned days: none"' in text
    assert "no preamble stating a status DATA does not give" in text
    assert "Do not state or ask anything about activities off the plan or plan items without work" in text
    assert "list questions for the project manager: unsigned or missing days" not in text


def test_look_ahead_study_has_fixed_lines_only():
    """Run6 replaced the quoted labels by unquoted ones (the model copied the quote marks) and 'or none' by an
    explicit 'write none if there are none' (stricter: none is mandatory, 'not given' is forbidden for empty cases)."""
    study = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("study")
    for label in ("\nNo crew: ", "\nNo material: ", "\nStarted before the data date: ", "\nCrew on two activities: "):
        assert label in study
    # run7: the started-before line now copies DATA.started_before (code decides membership); the other three
    # lines keep "write none if there are none". Replaces the earlier count of 4 (equal coverage, one line stricter).
    assert study.count("write none if there are none") + study.count("write none\nif there are none") == 3
    assert "write none if DATA.started_before is empty" in study.replace("\n", " ")
    assert "No heading and no other activity or material" in study
    assert "likely make-ready" not in study and "make-ready issues" not in study
    assert 'No crew:"' not in study and '"No crew' not in study  # no quoted labels to copy


def test_look_ahead_study_none_and_no_quotes_and_not_given_scope():
    study = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("study")
    assert "no quote marks anywhere" in study
    assert 'An empty case always ends with the word none, never with "not given"' in study
    assert "only for a value that\nis null or empty in a field this prompt quotes" in study


def test_look_ahead_draft_note_does_not_write_the_two_lists():
    """Run6: the model listed all five materials as 'needed on site' and said no activity is outside the cut (A011 is).
    Code shows both lists; the note must not restate them."""
    note = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("draft_note")
    assert "code shows those beside the note" in note
    assert "do not restate, list or mention" in note.replace("\n", " ")
    assert "activities outside the cut" in note and "need-by dates" in note  # named only inside the prohibition
    for old in ('as "check these are on site"', "Mention: how many activities are in the window and which are critical; "
                "every OVER crew week with its crew-days and the assumed capacity (say it is an assumption); materials"):
        assert old not in note.replace("\n", " ")
    assert "the need-by dates; activities outside the cut." not in note.replace("\n", " ")


def test_weekly_issues_has_no_summing_wording():
    text = prompt_loader_for(ROOT / "site-gate/weekly-progress-report")("weekly_issues")
    assert ("When a day's total hours figure is given, quote it as that day's total as given; never use "
            '"totaling", "in total" or "combined" to imply you added figures.') in text
    assert "totaling" not in prompt_loader_for(ROOT / "site-gate/weekly-progress-report")("weekly_study")

def test_look_ahead_study_copies_started_before_and_does_not_compare_dates():
    """Run7 wrote 'Started before the data date: none' although A005 started 2026-04-23, before data date 2026-05-01.
    Study DATA has no started-before list today; the prompt is written for the Programme change that passes
    DATA.started_before (they must land together). The model must not compare dates."""
    study = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("study")
    assert "DATA.started_before" in study
    assert "Do not compare dates and do not\ndecide membership of this list (code computed it)." in study or (
        "Do not compare dates and do not decide membership of this list (code computed it)." in study.replace("\n", " "))
    assert "whose early start is" not in study
    assert "before DATA.data_date" not in study

def test_look_ahead_draft_note_labels_critical_as_a_subset():
    """Run8: '5 activities in the window, with 4 being critical: A005, A007, A009, A010' reads as if those are all five.
    DATA.counts has in_window, critical and critical_ids (code-computed); the ids must be labelled as the critical subset."""
    note = prompt_loader_for(ROOT / "planner/three-week-look-ahead")("draft_note")
    assert "DATA.counts.in_window" in note and "DATA.counts.critical" in note and "DATA.counts.critical_ids" in note
    assert "Critical (copy ids as given):" in note
    assert "do not list those ids as if they were all the window activities" in note.replace("\n", " ")
    assert "Mention: how many activities are in the window and which are critical" not in note

