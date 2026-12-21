"""Light test: --dry-run lists the planned shots and starts no server or browser."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts import screenshots as s  # noqa: E402


def test_plan_is_overview_plus_route_waiting_finished_for_three_starred(tmp_path):
    shots = s.planned_shots(tmp_path)
    assert shots[0]["name"] == "overview" and shots[0]["kind"] == "overview"
    tools = list(s.CREW_TOOLS)
    assert len(tools) >= 3
    assert {"site-gate.daily-site-report", "qs-office.monthly-valuation-check"} <= set(tools)
    for t in tools:
        short = t.split(".", 1)[1]
        assert [x["name"] for x in shots if x["tool"] == t] == [f"{short}-route", short, f"{short}-finished"]
        assert [x["kind"] for x in shots if x["tool"] == t] == ["route", "signoff", "finished"]
    assert len(shots) == 1 + 3 * len(tools) + 1
    unv = [x for x in shots if x["kind"] == "unverified"]
    assert unv and unv[0]["name"] == "change-register-unverified"
    assert unv[0]["tool"] == "contracts.change-register"


def test_every_crew_request_routes_to_its_tool_in_mock_mode():
    from engine.coordinator import canned_pick
    for tool, request in s.CREW_TOOLS.items():
        assert canned_pick(request)[0] == tool, request


def test_dry_run_prints_plan(capsys, tmp_path):
    assert s.main(["--dry-run", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert out.count(".png") == 11 and "overview.png" in out and "signoff-panel" in out
    assert "change-register-unverified.png" in out and "crew-handover" in out
    assert "chat-input" in out and "chat-send" in out
    assert "daily-site-report-route.png" in out and "monthly-valuation-check-finished.png" in out
    assert "same stack as demo.sh" in out and "request-input" in out


def test_selectors_use_testids_only():
    assert all("data-testid" in v for v in s.SEL.values())

    for key in ("crew_handover", "feed_tab_crew", "chat_input", "chat_send", "unverified_badge", "unverified_finding_link", "mock_badge"):
        assert key in s.SEL


def test_planned_shots_at_390_adds_feed_tabs_chat_and_findings(tmp_path):
    assert len(s.planned_shots(tmp_path)) == 1 + 3 * len(s.CREW_TOOLS) + 1
    assert all(x["kind"] not in {"feed-all", "chat", "findings"} for x in s.planned_shots(tmp_path))
    shots = s.planned_shots(tmp_path, width=390)
    kinds = [x["kind"] for x in shots]
    for k in (
        "overview", "route", "signoff", "finished", "unverified",
        "feed-all", "feed-agent", "feed-crew", "feed-code", "feed-sign-off", "feed-errors",
        "chat", "findings", "mock-badge",
    ):
        assert k in kinds, k
    extras = [x for x in shots if x["kind"] in {
        "feed-all", "feed-agent", "feed-crew", "feed-code", "feed-sign-off", "feed-errors", "chat", "findings"
    }]
    assert extras and all(x["tool"] == "site-gate.daily-site-report" for x in extras)
    assert all(x["path"].parent == tmp_path for x in extras)
    badge = next(x for x in shots if x["kind"] == "mock-badge")
    assert badge["name"] == "mock-badge" and badge["path"].name == "mock-badge.png"
    assert badge["tool"] == "qs-office.monthly-valuation-check"
    assert len(shots) == 1 + 3 * len(s.CREW_TOOLS) + 6 + 2 + 1 + 1


def test_dry_run_width_390_lists_mobile_shots_and_defaults_out_dir(capsys):
    assert s.main(["--dry-run", "--width", "390"]) == 0
    out = capsys.readouterr().out
    assert "viewport: 390x844" in out
    assert "docs/shots/390/overview.png" in out
    assert "docs/shots/390/daily-site-report-feed-all.png" in out
    assert "docs/shots/390/daily-site-report-feed-crew.png" in out
    assert "docs/shots/390/daily-site-report-feed-sign-off.png" in out
    assert "docs/shots/390/daily-site-report-chat.png" in out
    assert "docs/shots/390/daily-site-report-findings.png" in out
    assert "docs/shots/390/change-register-unverified.png" in out
    assert "docs/shots/390/mock-badge.png" in out
    assert "docs/shots/overview.png " not in out
    assert out.count(".png") == 20


def test_viewport_for_390_and_default():
    assert s.viewport_for(1440) == {"width": 1440, "height": 900}
    assert s.viewport_for(390) == {"width": 390, "height": 844}
