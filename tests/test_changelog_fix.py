"""scripts/check_changelog.py --fix on temp git repos (never the real tree, never the wall clock).

Includes the regression for the normalisation that dropped four `- HH:MM quantities-cost:` lines:
--fix must keep every line (count preserved), rewriting each in place.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import check_changelog as cc  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
HDR = "# Changelog 2026-12-05 (Europe/Berlin)\n\nConvention: one file per day.\n"
QS = [
    "- 23:27 quantities-cost: (B1 checker, read-only) scripts/check_live_evidence.py",
    "- 23:31 quantities-cost: lib/common figure check per Change and Claims' review",
    "- 23:31 quantities-cost: authorship note: commits show the shared author",
    "- 23:35 quantities-cost: chat never signs off",
]


def _git(repo, *a, date=None):
    env = {**os.environ, "GIT_AUTHOR_NAME": "Groundwork Platform", "GIT_AUTHOR_EMAIL": "p@x.invalid",
           "GIT_COMMITTER_NAME": "Groundwork Platform", "GIT_COMMITTER_EMAIL": "p@x.invalid"}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", *a], cwd=repo, check=True, env=env, capture_output=True)


def _repo(tmp_path, name="2026-12-05.md"):
    r = tmp_path / "repo"
    (r / "docs" / "changelog").mkdir(parents=True)
    _git(r, "init", "-q", "-b", "engine")
    return r, r / "docs" / "changelog" / name


def _commit(r, f, text, msg, date, branch=None):
    if branch:
        _git(r, "checkout", "-q", "-B", branch)
    f.write_text(text)
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", msg, date=date)


def _fix(r, *args):
    return cc.main(["--root", str(r), "--fix", *args], env={})


def test_regression_four_dashed_quantities_cost_lines_are_all_kept(tmp_path):
    r, f = _repo(tmp_path)
    body = ["23:23 Studio: merged engine", QS[0], QS[1], "23:32 Platform: A3 follow-ups", QS[2], QS[3],
            "23:36 info-search: status_report.py"]
    _commit(r, f, HDR + "\n" + "\n".join(body) + "\n", "changelog", "2026-12-05T23:40:00+01:00")
    before = f.read_text().split("\n")
    assert _fix(r) == 0
    after = f.read_text().split("\n")
    assert len(after) == len(before)
    for q in QS:
        assert q[2:] in after, q
    assert cc.format_problems(r) == []


def test_untimed_seat_and_bracket_lines_take_commit_time(tmp_path):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n09:00 Platform: start\n- programme: reworded the check\n- [procurement] tooling\n",
            "changelog", "2026-12-05T10:15:00+01:00")
    assert _fix(r) == 0
    lines = f.read_text().split("\n")
    assert "10:15 programme: reworded the check" in lines
    assert "10:15 procurement: tooling" in lines


def test_bare_bullet_seat_from_seat_branch(tmp_path):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n08:00 Platform: start\n", "changelog", "2026-12-05T08:00:00+01:00")
    _commit(r, f, f.read_text() + "- wrote the B1 checker\n", "notes", "2026-12-05T09:05:00+01:00",
            branch="seat/quantities-cost/engine")
    assert _fix(r) == 0
    assert "09:05 quantities-cost: wrote the B1 checker" in f.read_text().split("\n")


def test_bare_bullet_seat_from_subject_prefix(tmp_path):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n08:00 Platform: start\n- request box verified\n", "ui: request box", "2026-12-05T08:30:00+01:00")
    assert _fix(r) == 0
    assert "08:30 Studio: request box verified" in f.read_text().split("\n")


def test_summer_time_uses_cest(tmp_path):
    r, f = _repo(tmp_path, "2027-07-01.md")
    hdr = "# Changelog 2027-07-01 (Europe/Berlin)\n\nConvention: x\n"
    _commit(r, f, hdr + "\n- programme: summer line\n", "c", "2027-07-01T10:00:00+00:00")
    assert _fix(r) == 0
    assert "12:00 programme: summer line" in f.read_text()


def test_unresolved_lines_stay_and_exit_1(tmp_path, capsys):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n09:00 Platform: a\n```\n- something with no seat anywhere\n",
            "misc words", "2026-12-05T09:30:00+01:00")
    before = f.read_text()
    assert _fix(r) == 1
    after = f.read_text()
    assert "```" in after and "- something with no seat anywhere" in after
    assert len(after.split("\n")) == len(before.split("\n"))
    assert "UNRESOLVED" in capsys.readouterr().out


def test_uncommitted_untimed_line_is_unresolved(tmp_path):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n09:00 Platform: a\n", "c", "2026-12-05T09:00:00+01:00")
    f.write_text(f.read_text() + "- programme: not committed yet\n")
    assert _fix(r) == 1
    assert "- programme: not committed yet" in f.read_text()


def test_duplicates_reported_not_removed_unless_dedupe(tmp_path, capsys):
    r, f = _repo(tmp_path)
    text = HDR + "\n09:00 Platform: same\n09:00 Platform: same\n10:00 Studio: b\n"
    _commit(r, f, text, "c", "2026-12-05T10:00:00+01:00")
    assert _fix(r) == 1
    assert f.read_text() == text and "exact duplicate" in capsys.readouterr().out
    assert _fix(r, "--dedupe") == 0
    assert f.read_text().count("09:00 Platform: same") == 1


def test_sort_only_when_needed_and_report_moves(tmp_path, capsys):
    r, f = _repo(tmp_path)
    _commit(r, f, HDR + "\n10:00 Studio: b\n- 09:00 [procurement] a\n11:00 Platform: c\n", "c", "2026-12-05T11:00:00+01:00")
    n = len(f.read_text().split("\n"))
    assert _fix(r) == 0
    lines = f.read_text().split("\n")
    assert len(lines) == n
    assert lines[4:7] == ["09:00 procurement: a", "10:00 Studio: b", "11:00 Platform: c"]
    assert "moved for time order" in capsys.readouterr().out
    capsys.readouterr()
    assert _fix(r) == 0 and "moved" not in capsys.readouterr().out  # already in order: nothing moves


def test_missing_header_is_added_and_old_titles_kept(tmp_path):
    r, f = _repo(tmp_path)
    _commit(r, f, "# Changelog 4 Dec\n\n09:00 Platform: a\n", "c", "2026-12-05T09:00:00+01:00")
    assert _fix(r) == 1  # the old title line cannot be resolved; it stays
    lines = f.read_text().split("\n")
    assert cc.is_header(lines, __import__("datetime").date(2026, 12, 5))
    assert "# Changelog 4 Dec" in lines and "09:00 Platform: a" in lines


def test_dry_run_prints_diff_and_writes_nothing(tmp_path, capsys):
    r, f = _repo(tmp_path)
    text = HDR + "\n" + QS[0] + "\n"
    _commit(r, f, text, "c", "2026-12-05T23:40:00+01:00")
    assert _fix(r, "--dry-run") == 0
    out = capsys.readouterr().out
    assert f.read_text() == text
    assert "-" + QS[0] in out and "+" + QS[0][2:] in out


def test_pre_convention_file_exempt_unless_named(tmp_path):
    r, f = _repo(tmp_path, "2026-12-03.md")
    text = "# Changelog 2026-12-03\n\n- 02:13 [consultant] scan\n"
    _commit(r, f, text, "c", "2026-12-03T02:20:00+01:00")
    assert _fix(r) == 0 and f.read_text() == text
    assert _fix(r, "2026-12-03.md") == 1  # its title line stays unresolved; the bullet is fixed
    assert "02:13 consultant: scan" in f.read_text() and "# Changelog 2026-12-03" in f.read_text()
