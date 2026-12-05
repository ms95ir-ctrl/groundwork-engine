"""Changelog format (owner brief 4 Dec, E1). No test here reads the wall clock: dates are injected.

The real docs/changelog/ is checked for format only. scripts/check_changelog.py's today's-file
check is tested on temp dirs with an injected date.
"""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import check_changelog as cc  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HDR = "# Changelog {d} (Europe/Berlin)\n\nConvention: one file per day.\n"


def _mk(tmp_path, name, text):
    d = tmp_path / "docs" / "changelog"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_real_changelog_format():
    assert cc.format_problems(ROOT) == []


def test_pre_convention_exemption_is_explicit():
    assert cc.PRE_CONVENTION == {"2026-12-03.md"}


def test_header_only_file_is_valid(tmp_path):
    assert cc.format_problems(_mk(tmp_path, "2026-12-05.md", HDR.format(d="2026-12-05"))) == []


def test_good_entries_pass(tmp_path):
    t = HDR.format(d="2026-12-05") + "\n09:00 platform: a\n09:00 site-reporting: b\n10:15 Platform: c\n"
    assert cc.format_problems(_mk(tmp_path, "2026-12-05.md", t)) == []


@pytest.mark.parametrize("name,text,needle", [
    ("2026-12-05.md", "09:00 platform: no header\n", "convention header"),
    ("2026-12-05.md", HDR.format(d="2026-12-05") + "\nno time here\n", "not `HH:MM <seat>: ...`"),
    ("2026-12-05.md", HDR.format(d="2026-12-05") + "\n10:00 a: x\n09:59 b: y\n", "before the previous"),
    ("2026-12-05.md", HDR.format(d="2026-12-05") + "\n10:00 a: x\n10:00 a: x\n", "duplicate line"),
    ("2026-13-05.md", "", "not a real date"),
    ("notes.md", "", "not YYYY-MM-DD.md"),
])
def test_bad_files_are_reported(tmp_path, name, text, needle):
    probs = cc.format_problems(_mk(tmp_path, name, text))
    assert any(needle in p for p in probs), probs


def test_status_and_morning_files_are_skipped(tmp_path):
    _mk(tmp_path, "2026-12-05-STATUS.md", "# anything\nfree text\n")
    assert cc.format_problems(_mk(tmp_path, "2026-12-04-MORNING.md", "free text\n")) == []


def test_today_inside_window_missing_warns_or_fails_strict(tmp_path, capsys):
    root = _mk(tmp_path, "2026-12-04.md", HDR.format(d="2026-12-04"))
    ok, msg = cc.today_check(root, dt.date(2026, 12, 5))
    assert not ok and "docs/changelog/2026-12-05.md" in msg
    assert cc.main(["--root", str(root), "--today", "2026-12-05"], env={}) == 0
    assert "WARNING" in capsys.readouterr().err
    assert cc.main(["--root", str(root), "--today", "2026-12-05"], env={"GW_CHANGELOG_STRICT": "1"}) == 1


def test_future_day_file_is_not_required(tmp_path, capsys):
    # on 4 Dec only 04 exists: neither 05 nor 06 is expected, even in strict mode
    root = _mk(tmp_path, "2026-12-04.md", HDR.format(d="2026-12-04"))
    assert cc.today_check(root, dt.date(2026, 12, 4))[0]
    assert cc.main(["--root", str(root), "--today", "2026-12-04"], env={"GW_CHANGELOG_STRICT": "1"}) == 0
    # on 5 Dec with 04 and 05 present, 06 is not required (strict)
    _mk(tmp_path, "2026-12-05.md", HDR.format(d="2026-12-05"))
    assert cc.main(["--root", str(root), "--today", "2026-12-05"], env={"GW_CHANGELOG_STRICT": "1"}) == 0
    assert "2026-12-06" not in capsys.readouterr().out
    # once it is 6 Dec, the missing 06 file warns again (and fails strict)
    assert not cc.today_check(root, dt.date(2026, 12, 6))[0]
    assert cc.main(["--root", str(root), "--today", "2026-12-06"], env={"GW_CHANGELOG_STRICT": "1"}) == 1


def test_today_inside_window_present_passes(tmp_path):
    root = _mk(tmp_path, "2026-12-06.md", HDR.format(d="2026-12-06"))
    assert cc.today_check(root, dt.date(2026, 12, 6))[0]
    assert cc.main(["--root", str(root), "--today", "2026-12-06"], env={"GW_CHANGELOG_STRICT": "1"}) == 0


def test_after_window_needs_only_one_dated_file(tmp_path):
    root = _mk(tmp_path, "2026-12-06.md", HDR.format(d="2026-12-06"))
    assert cc.today_check(root, dt.date(2026, 12, 9))[0]
    assert cc.main(["--root", str(root), "--today", "2026-12-09"], env={"GW_CHANGELOG_STRICT": "1"}) == 0


def test_after_window_without_any_dated_file_fails_strict(tmp_path):
    root = _mk(tmp_path, "2026-12-06-STATUS.md", "report\n")
    assert not cc.today_check(root, dt.date(2026, 12, 9))[0]
    assert cc.main(["--root", str(root), "--today", "2026-12-09"], env={}) == 0
    assert cc.main(["--root", str(root), "--today", "2026-12-09"], env={"GW_CHANGELOG_STRICT": "1"}) == 1


def test_berlin_date_with_and_without_tz_data(monkeypatch):
    late = dt.datetime(2026, 12, 4, 23, 30, tzinfo=dt.timezone.utc)   # 00:30 CET on 5 Dec
    early = dt.datetime(2026, 12, 4, 22, 30, tzinfo=dt.timezone.utc)  # 23:30 CET on 4 Dec
    summer = dt.datetime(2026, 7, 1, 22, 30, tzinfo=dt.timezone.utc)  # 00:30 CEST on 2 Jul
    assert cc.today_berlin(late) == dt.date(2026, 12, 5)
    assert cc.today_berlin(early) == dt.date(2026, 12, 4)
    import zoneinfo

    def no_tz(key):
        raise zoneinfo.ZoneInfoNotFoundError(key)
    monkeypatch.setattr(zoneinfo, "ZoneInfo", no_tz)
    assert cc.today_berlin(late) == dt.date(2026, 12, 5)
    assert cc.today_berlin(early) == dt.date(2026, 12, 4)
    assert cc.today_berlin(summer) == dt.date(2026, 7, 2)
