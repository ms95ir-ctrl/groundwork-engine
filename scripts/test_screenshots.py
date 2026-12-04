"""Light test: --dry-run lists the planned shots and starts no server or browser."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import screenshots as s  # noqa: E402


def test_plan_is_overview_plus_waiting_and_finished_for_three_starred(tmp_path):
    shots = s.planned_shots(tmp_path)
    assert shots[0]["name"] == "overview" and shots[0]["kind"] == "overview"
    assert [x["tool"] for x in shots if x["kind"] == "signoff"] == s.FINISH_TOOLS
    assert "site-gate.daily-site-report" in s.FINISH_TOOLS
    names = [x["name"] for x in shots]
    assert names == [
        "overview",
        "minutes-action-tracker", "minutes-action-tracker-finished",
        "monthly-valuation-check", "monthly-valuation-check-finished",
        "daily-site-report", "daily-site-report-finished",
    ]
    assert shots[-1]["path"] == tmp_path / "daily-site-report-finished.png"
    assert len(shots) == 7


def test_dry_run_prints_plan(capsys, tmp_path):
    assert s.main(["--dry-run", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.count(".png") == 7 and "overview.png" in out and "signoff-panel" in out
    assert "daily-site-report-finished.png" in out
    assert "same stack as demo.sh" in out


def test_selectors_use_testids_only():
    assert all("data-testid" in v for v in s.SEL.values())
