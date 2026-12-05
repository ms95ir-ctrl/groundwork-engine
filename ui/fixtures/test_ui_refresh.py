"""UI refresh ("drawing sheet, with restraint"): render checks in headless Chrome against the real API in mock mode.

Synthetic data, no key, no model call. Serves ui/dist through api.app on a free 127.0.0.1 port.
"""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui"
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
TOOL = "qs-office.monthly-valuation-check"
TAGS = {"code": "CALCULATED", "agent": "DRAFT", "human": "SIGN-OFF: "}


def _free() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


@pytest.fixture(scope="module")
def base():
    sync = pytest.importorskip("playwright.sync_api")
    if not Path(CHROME).exists():
        pytest.skip("Chrome not installed")
    if not (UI / "dist" / "index.html").exists():
        subprocess.check_call(["npm", "run", "build"], cwd=UI)
    port = _free()
    env = {k: v for k, v in os.environ.items() if k not in ("OPENROUTER_API_KEY", "GW_LIVE")}
    env.update(GW_MOCK="1", GW_MOCK_STEP_MS="0", GROUNDWORK_DATA=tempfile.mkdtemp(prefix="gw-ui-refresh-"))
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.app:app", "--host", "127.0.0.1", "--port", str(port)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/api/health", timeout=1); break
        except Exception:
            time.sleep(0.2)
    with sync.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        yield url, browser
        browser.close()
    proc.terminate(); proc.wait(10)


def test_each_step_kind_renders_its_tag(base):
    url, browser = base
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(f"{url}/?tool={TOOL}")
    page.wait_for_selector('[data-testid^="step-kind-"]', timeout=15_000)
    tags = page.eval_on_selector_all('[data-testid^="step-kind-"]', "els => els.map(e => [e.dataset.kind, e.innerText])")
    kinds = {k for k, _ in tags}
    assert {"code", "agent", "human"} <= kinds, tags
    for kind, label in tags:
        assert label.startswith(TAGS[kind]), (kind, label)
    assert re.match(r"SIGN-OFF: \S", next(lbl for k, lbl in tags if k == "human"))
    assert "Calculated by code · Drafted by AI · Signed by a person" in page.inner_text('[data-testid="step-legend"]')
    page.close()


def test_waiting_card_then_stamp_after_approve(base):
    url, browser = base
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(f"{url}/?tool={TOOL}&run=1")
    page.wait_for_selector('[data-testid="signoff-panel"][data-state="waiting"]', timeout=60_000)
    assert page.inner_text('[data-testid="signoff-panel"] h2').startswith("Waiting for you: ")
    page.click('[data-testid="signoff-option"][data-option="Accept"]')
    stamp = page.wait_for_selector('[data-testid="signoff-stamp"]', timeout=30_000).inner_text()
    assert re.fullmatch(r"APPROVED · QUANTITY SURVEYOR · \d{2} [A-Z]{3} \d{4} \d{2}:\d{2}", stamp.strip()), stamp
    page.close()


@pytest.mark.parametrize("wire,title,tool_label", [("mock", "DEMO MODE", "Demo mode"), ("live", "LIVE MODEL", "Live model")])
def test_mode_label_from_health_in_both_modes(base, wire, title, tool_label):
    """Title block and tool list show the real mode from GET /api/health (stubbed for 'live': no key, no model call)."""
    url, browser = base
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.route("**/api/health", lambda r: r.fulfill(status=200, content_type="application/json",
                                                      body='{"ok": true, "llm_mode": "%s", "tools": 18}' % wire))
    page.goto(url + "/")
    page.wait_for_selector(f'[data-testid="mode-label"] [data-mode="{wire}"]', timeout=15_000)
    # The catalogue rows read 'Not built' until GET /api/tools lands; wait for the served row.
    page.wait_for_selector(f'[data-testid="tool-{TOOL}"][data-available="true"]', timeout=15_000)
    assert page.inner_text('[data-testid="mode-label"]').strip() == title
    assert page.inner_text(f'[data-testid="tool-mode-{TOOL}"]').strip() == tool_label
    assert "model run" not in page.inner_text('[data-testid="tool-picker"]').lower()
    page.close()


def test_signoff_buttons_say_what_they_do(base):
    url, browser = base
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(f"{url}/?tool={TOOL}&run=1")
    page.wait_for_selector('[data-testid="signoff-panel"][data-state="waiting"]', timeout=60_000)
    assert page.inner_text('[data-testid="signoff-option"][data-option="Accept"]').strip() == "Approve"
    page.close()
