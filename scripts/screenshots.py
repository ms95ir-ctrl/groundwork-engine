#!/usr/bin/env python3
"""Headless screenshots of Studio's war room (README material). Mock mode only, synthetic data, no key.

    python scripts/screenshots.py --dry-run          # list the planned shots, start nothing
    python scripts/screenshots.py                    # serve like `sh demo.sh`, save PNGs at 1440
    python scripts/screenshots.py --width 390        # 390 px mobile viewport; saves under docs/shots/390/
    python scripts/screenshots.py --ui-dist PATH     # unused for serving (api.app mounts ui/dist);
                                                     # still accepted so a missing ui/dist is reported
    python scripts/screenshots.py --base-url URL     # shoot an already-running demo instead

Server: the same stack as `sh demo.sh` — uvicorn api.app:app (which mounts ui/dist), mock LLM,
GW_MOCK=1, GW_MOCK_STEP_MS=0, no OPENROUTER_API_KEY / GW_LIVE, a fresh GROUNDWORK_DATA / temp DB
(an old DB crashes minutes-action-tracker). Nothing in api/ or ui/ is edited. Binds 127.0.0.1
on ${PORT:-a free port} and stops cleanly at the end. The extra shot docs/shots/change-register-unverified.png is taken against ui/fixtures/replay_unverified.py (default port 8010): recorded drafts through the real engine, no key, no model call. --width 390 writes a mobile set under docs/shots/390/ (same crew shots plus every feed tab, chat, findings with explain, and one mock-badge shot at ?fallback=no-key) and does not overwrite the desktop PNGs.

UI build: the served tree is <repo>/ui/dist (same as demo.sh). Rebuild with scripts/build_ui.sh
when that directory is missing. Selectors are the data-testid names Studio announced; they live
in SEL below. Nothing else is guessed: if a testid is missing the shot fails with a clear
message instead of using another selector.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WIDTH, HEIGHT = 1440, 900
MOBILE_WIDTH, MOBILE_HEIGHT = 390, 844
DEFAULT_OUT = ROOT / "docs" / "shots"
# Extra 390 px panels (every feed tab, chat, findings+explain) are taken on this starred site-gate tool.
MOBILE_EXTRA_TOOL = "site-gate.daily-site-report"
# (SEL key, shot kind, filename slug) — tab labels match Studio's feed-tab-<label> testids.
FEED_TABS = [
    ("feed_tab_all", "feed-all", "feed-all"),
    ("feed_tab_agent", "feed-agent", "feed-agent"),
    ("feed_tab_crew", "feed-crew", "feed-crew"),
    ("feed_tab_code", "feed-code", "feed-code"),
    ("feed_tab_signoff", "feed-sign-off", "feed-sign-off"),
    ("feed_tab_errors", "feed-errors", "feed-errors"),
]
SIGNOFF_TIMEOUT_MS = 90_000
TERMINAL = {"finished", "failed", "done", "ended", "rejected"}
# Crew flow (A1-A3) for at least three starred tools, including daily-site-report and monthly-valuation-check:
# a plain request routed by the Coordinator (canned pick in mock mode), a waiting sign-off with the
# crew handover in the graph and a Coordinator chat answer, and the finished run with findings.
CREW_TOOLS = {
    "qs-office.monthly-valuation-check": "check this month's valuation against the measured quantities",
    "site-gate.daily-site-report": "write today's daily site report from the foremen's notes and the headcount sheet",
    "meeting-room.minutes-action-tracker": "chase the overdue actions from the last site meeting minutes",
}
FINISH_TOOLS = list(CREW_TOOLS)

# Selector config: Studio's data-testid names. Change here only.
# Ready state is the first sign-off option (labels come from the specs; do not wait for the text "Sign off").
SEL = {
    "picker": '[data-testid="tool-picker"]',
    "tool": '[data-testid="tool-{id}"]',
    "run": '[data-testid="run-start"]',
    "run_status": '[data-testid="run-status"]',
    "signoff_panel": '[data-testid="signoff-panel"]',
    "signoff_ready": '[data-testid="signoff-panel"][data-state="waiting"]',
    "signoff_option": '[data-testid="signoff-option"]',
    "signoff_note": '[data-testid="signoff-note"]',
    "signoff_shows": '[data-testid="signoff-shows"]',
    "graph": '[data-testid="graph"]',
    "feed": '[data-testid="feed"]',
    "findings": '[data-testid="findings"]',
    "chat": '[data-testid="chat"]',
    "feed_tab_all": '[data-testid="feed-tab-All"]',
    "feed_tab_agent": '[data-testid="feed-tab-Agent"]',
    "feed_tab_code": '[data-testid="feed-tab-Code"]',
    "feed_tab_signoff": '[data-testid="feed-tab-Sign-off"]',
    "feed_tab_errors": '[data-testid="feed-tab-Errors"]',
    "request_box": '[data-testid="request-box"]',
    "request_input": '[data-testid="request-input"]',
    "request_submit": '[data-testid="request-submit"]',
    "route_pick": '[data-testid="route-pick"]',
    "route_reason": '[data-testid="route-reason"]',
    "route_confirm": '[data-testid="route-confirm"]',
    "handover": '[data-testid="handover"]',
    "handover_item": '[data-testid="handover-item"]',
    "feed_handover": '[data-testid="feed-handover"]',
    "chat_message": '[data-testid="chat-message"]',
    "explain": '[data-testid^="explain-"]',
    "crew_handover": '[data-testid="crew-handover"]',
    "feed_tab_crew": '[data-testid="feed-tab-Crew"]',
    "chat_input": '[data-testid="chat-input"]',
    "chat_send": '[data-testid="chat-send"]',
    "unverified_badge": '[data-testid="unverified-badge"]',
    "unverified_finding_link": '[data-testid="unverified-finding-link"]',
    "mock_badge": '[data-testid="mock-badge"]',
}

# All catalogued tools are served on this tree. Leave empty unless a tool is absent again.
NOT_SERVED: dict[str, str] = {}


def viewport_for(width: int) -> dict:
    h = MOBILE_HEIGHT if width == MOBILE_WIDTH else HEIGHT
    return {"width": width, "height": h}


def planned_shots(out_dir: Path, width: int = WIDTH) -> list[dict]:
    """Overview, then per crew tool: route confirm, waiting sign-off with the crew visible, finished,
    then the recorded unverified change-register case (replay fixture, no model call).

    At width 390, also plan every feed tab plus chat and findings-with-explain for MOBILE_EXTRA_TOOL,
    and one mock-badge shot (live-to-mock 'no key' fallback at ?fallback=no-key; no model call).
    """
    shots = [{"name": "overview", "tool": None, "kind": "overview", "path": out_dir / "overview.png"}]
    for t in CREW_TOOLS:
        short = t.split(".", 1)[1]
        shots.append({"name": f"{short}-route", "tool": t, "kind": "route", "path": out_dir / f"{short}-route.png"})
        shots.append({"name": short, "tool": t, "kind": "signoff", "path": out_dir / f"{short}.png"})
        shots.append({"name": f"{short}-finished", "tool": t, "kind": "finished", "path": out_dir / f"{short}-finished.png"})
    if width == MOBILE_WIDTH:
        short = MOBILE_EXTRA_TOOL.split(".", 1)[1]
        for _sel, kind, slug in FEED_TABS:
            shots.append({
                "name": f"{short}-{slug}",
                "tool": MOBILE_EXTRA_TOOL,
                "kind": kind,
                "path": out_dir / f"{short}-{slug}.png",
            })
        shots.append({
            "name": f"{short}-chat",
            "tool": MOBILE_EXTRA_TOOL,
            "kind": "chat",
            "path": out_dir / f"{short}-chat.png",
        })
        shots.append({
            "name": f"{short}-findings",
            "tool": MOBILE_EXTRA_TOOL,
            "kind": "findings",
            "path": out_dir / f"{short}-findings.png",
        })
    shots.append({
        "name": "change-register-unverified",
        "tool": "contracts.change-register",
        "kind": "unverified",
        "path": out_dir / "change-register-unverified.png",
    })
    if width == MOBILE_WIDTH:
        shots.append({
            "name": "mock-badge",
            "tool": "qs-office.monthly-valuation-check",
            "kind": "mock-badge",
            "path": out_dir / "mock-badge.png",
        })
    return shots


def find_dist(arg: str | None) -> Path | None:
    # api.app mounts <repo>/ui/dist only, matching demo.sh. --ui-dist is accepted if it *is* that path.
    for c in ([Path(arg)] if arg else []) + [ROOT / "ui" / "dist"]:
        if (c / "index.html").is_file():
            return c
    return None


def free_port() -> int:
    if os.environ.get("PORT"):
        return int(os.environ["PORT"])
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Server:
    """uvicorn in a thread, same stack as `sh demo.sh`. Stops cleanly."""

    def __init__(self, port: int):
        self.port, self.tmp = port, Path(tempfile.mkdtemp(prefix="gw-shots-"))
        self.server = self.thread = None

    def start(self):
        import uvicorn
        os.environ["GROUNDWORK_DATA"] = str(self.tmp)
        os.environ["GROUNDWORK_LLM_MODE"] = "mock"
        os.environ["GW_MOCK"] = "1"
        os.environ["GW_MOCK_STEP_MS"] = "0"
        os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ.pop("GW_LIVE", None)
        cfg = uvicorn.Config("api.app:app", host="127.0.0.1", port=self.port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        t0 = time.time()
        while not self.server.started:
            if time.time() - t0 > 30 or not self.thread.is_alive():
                raise RuntimeError("server did not start")
            time.sleep(0.05)

    def stop(self):
        if self.server:
            self.server.should_exit = True
        if self.thread:
            self.thread.join(timeout=15)
        shutil.rmtree(self.tmp, ignore_errors=True)


def _dump_text(png_path: Path, page) -> None:
    """Write visible page text under /tmp for a name-scan (not a committed artifact)."""
    dest = Path("/tmp/gw-shot-text")
    if "390" in png_path.parts:
        dest = dest / "390"
    dest.mkdir(parents=True, exist_ok=True)
    txt = dest / (png_path.stem + ".txt")
    try:
        txt.write_text(page.inner_text("body") or "", encoding="utf-8")
    except Exception as e:
        txt.write_text(f"(could not read body: {e})\n", encoding="utf-8")


def _status(page) -> str:
    try:
        return page.locator(SEL["run_status"]).get_attribute("data-status") or ""
    except Exception:
        return ""


def _finish_run(page) -> str:
    """Click the first sign-off option at each gate until the run reaches a terminal status."""
    for _ in range(12):
        st = _status(page)
        if st in TERMINAL:
            return st
        page.wait_for_selector(SEL["signoff_option"], timeout=SIGNOFF_TIMEOUT_MS)
        panel = page.locator(SEL["signoff_panel"])
        prev = panel.inner_text()
        page.locator(SEL["signoff_option"]).first.click()
        # The panel either clears (data-state idle) or is replaced by the next gate (text changes),
        # or the run finishes. Do not require status to leave 'waiting' — the next gate can appear
        # without an intervening non-waiting frame.
        page.wait_for_function(
            """({terminal, prev}) => {
              const s = document.querySelector('[data-testid="run-status"]');
              const st = s && s.getAttribute('data-status');
              if (terminal.includes(st)) return true;
              const panel = document.querySelector('[data-testid="signoff-panel"]');
              if (!panel) return false;
              if (panel.getAttribute('data-state') !== 'waiting') return true;
              return (panel.innerText || '') !== prev;
            }""",
            arg={"terminal": list(TERMINAL), "prev": prev},
            timeout=SIGNOFF_TIMEOUT_MS,
        )
        st = _status(page)
        if st in TERMINAL:
            return st
        # Panel may have gone idle while the last steps run; wait for the next gate or a terminal status.
        page.wait_for_function(
            """(terminal) => {
              const s = document.querySelector('[data-testid="run-status"]');
              const st = s && s.getAttribute('data-status');
              if (terminal.includes(st)) return true;
              return !!document.querySelector('[data-testid="signoff-panel"][data-state="waiting"] [data-testid="signoff-option"]');
            }""",
            arg=list(TERMINAL),
            timeout=SIGNOFF_TIMEOUT_MS,
        )
    raise TimeoutError(f"run still not finished after 12 sign-off clicks (status={_status(page) or '?'})")


ALL_TOOLS = [
    "planner.monthly-update-review", "planner.programme-quality-check", "planner.three-week-look-ahead",
    "meeting-room.decision-trail", "meeting-room.handover-pack", "meeting-room.minutes-action-tracker",
    "qs-office.monthly-valuation-check", "qs-office.budget-against-forecast", "qs-office.quantity-reconciliation",
    "buyer.quote-levelling", "buyer.procurement-schedule", "buyer.po-invoice-matching",
    "contracts.change-register", "contracts.notice-deadline-tracking", "contracts.delay-claim-build-up",
    "site-gate.daily-site-report", "site-gate.weekly-progress-report", "site-gate.labour-and-plant-records",
]


def _require_footer(page, PWTimeout) -> None:
    body = page.inner_text("body") or ""
    if "Synthetic data only. Not deployed." not in body:
        raise PWTimeout("footer 'Synthetic data only. Not deployed.' is missing")


def _shoot(page, path: Path, result: dict, name: str, PWTimeout) -> None:
    _require_footer(page, PWTimeout)
    page.screenshot(path=str(path), full_page=True)
    _dump_text(path, page)
    result["ok"].append(name)


DEPT_NAMES = ("Planner", "Meeting room", "QS office", "Buyer", "Contracts", "Site gate")


def _assert_crew_handover(page, PWTimeout) -> str:
    """Pinned [data-testid=crew-handover] at the top of the graph: Coordinator, department name, step title."""
    page.wait_for_selector(SEL["crew_handover"], timeout=10_000)
    text = page.inner_text(SEL["crew_handover"]) or ""
    if "Coordinator" not in text:
        raise PWTimeout("crew-handover is missing the Coordinator label")
    if "department:" in text or "step:" in text:
        raise PWTimeout(f"crew-handover still shows node ids: {text[:240]}")
    if not any(d in text for d in DEPT_NAMES):
        raise PWTimeout(f"crew-handover is missing a department name: {text[:240]}")
    return text


def _open_tab(page, name: str) -> None:
    """UI refresh: Activity and Chat sit in tabs under the columns; open one if the tab bar exists."""
    loc = page.locator(f'[data-testid="tab-{name}"]')
    if loc.count():
        _to_top(loc)
        loc.click()


def _to_top(loc) -> None:
    """On a phone a waiting sign-off is a sticky bottom sheet; scroll the target to the top so the sheet does not cover it."""
    loc.first.evaluate("e => e.scrollIntoView({block: 'start'})")


def _ask_chat(page, PWTimeout) -> None:
    """Type into [data-testid=chat-input] and send, then wait for a Coordinator reply (canned, no model call)."""
    _open_tab(page, "chat")
    page.wait_for_selector(SEL["chat_input"], timeout=10_000)
    loc = page.locator('[data-testid^="finding-"]').first
    loc.wait_for(timeout=10_000)
    tid = loc.get_attribute("data-testid") or ""
    fid = tid[len("finding-"):] if tid.startswith("finding-") else ""
    msg = f"explain finding {fid}" if fid else "What should I look at first?"
    _to_top(page.locator(SEL["chat_input"]))
    page.fill(SEL["chat_input"], msg)
    page.click(SEL["chat_send"])
    page.wait_for_function(
        """() => [...document.querySelectorAll('[data-testid="chat-message"]')]
                 .some((m) => !/^\\s*You:/.test(m.innerText))""",
        timeout=20_000,
    )


def _click_feed_tab(page, sel_key, PWTimeout) -> bool:
    _open_tab(page, "activity")
    loc = page.locator(SEL[sel_key])
    if not loc.count():
        return False
    _to_top(loc)
    loc.click()
    page.wait_for_function(
        """(sel) => { const b = document.querySelector(sel); return b && b.getAttribute('aria-selected') === 'true'; }""",
        arg=SEL[sel_key],
        timeout=5_000,
    )
    return True


def _shoot_feed_tabs(page, shots: dict, result: dict, PWTimeout) -> None:
    """Click every feed tab that exists and shoot it, when those kinds are in the plan."""
    for sel_key, kind, _slug in FEED_TABS:
        shot = shots.get(kind)
        if not shot:
            continue
        if not _click_feed_tab(page, sel_key, PWTimeout):
            result.setdefault("notes", []).append(f"feed tab {kind} is not on the page; not shot")
            continue
        page.locator(SEL["feed"]).scroll_into_view_if_needed()
        _shoot(page, shot["path"], result, shot["name"], PWTimeout)


def _shoot_chat(page, shots: dict, result: dict, PWTimeout) -> None:
    shot = shots.get("chat")
    if not shot:
        return
    _open_tab(page, "chat")
    page.locator(SEL["chat"]).scroll_into_view_if_needed()
    page.wait_for_selector(SEL["chat_message"], timeout=10_000)
    _shoot(page, shot["path"], result, shot["name"], PWTimeout)


def _shoot_findings_with_explain(page, shots: dict, result: dict, PWTimeout) -> None:
    """Click the first finding's explain control, wait for the Coordinator reply, shoot findings."""
    shot = shots.get("findings")
    if not shot:
        return
    btn = page.locator('[data-testid^="explain-"]').first
    btn.wait_for(timeout=10_000)
    _to_top(btn)
    btn.click()
    page.wait_for_function(
        """() => [...document.querySelectorAll('[data-testid="chat-message"]')]
                 .some((m) => !/^\\s*You:/.test(m.innerText))""",
        timeout=20_000,
    )
    page.locator(SEL["findings"]).scroll_into_view_if_needed()
    _shoot(page, shot["path"], result, shot["name"], PWTimeout)


def launch_browser(playwright):
    """Use a system Chrome when Playwright's bundled browser is missing (this box)."""
    exe = os.environ.get("CHROME") or os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
    if not exe and Path("/usr/bin/google-chrome").is_file():
        exe = "/usr/bin/google-chrome"
    if exe:
        return playwright.chromium.launch(executable_path=exe, args=["--no-sandbox"])
    return playwright.chromium.launch()


def _overview(page, base: str, shot: dict, result: dict, PWTimeout) -> None:
    page.goto(base + "/")
    page.wait_for_selector(SEL["picker"], timeout=15_000)
    # UI refresh: on a phone the tool list is a collapsed dropdown; open it for the overview.
    page.eval_on_selector(SEL["picker"], "d => { if (d.tagName === 'DETAILS') d.open = true; }")
    # The picker lists the catalog rows as "not built" until /api/tools lands; wait for the served list.
    page.wait_for_function(
        """() => {
          const btn = document.querySelector('[data-testid="tool-planner.monthly-update-review"]');
          return btn && btn.getAttribute('data-available') === 'true';
        }""",
        timeout=30_000,
    )
    for tid in ALL_TOOLS:
        btn = page.locator(SEL["tool"].format(id=tid))
        btn.wait_for(timeout=15_000)
        if btn.get_attribute("data-available") == "false" or btn.is_disabled():
            raise PWTimeout(f"{tid} is not served (picker marks it unavailable)")
    body = (page.inner_text(SEL["picker"]) or "").lower()
    if "not served by the engine yet" in body or "not built" in body:
        raise PWTimeout("picker still shows a not-served / not-built tool")
    _shoot(page, shot["path"], result, shot["name"], PWTimeout)


def _crew_run(page, base: str, tool: str, shots: dict, result: dict, PWTimeout) -> None:
    """Request -> route confirm (shot) -> confirm -> waiting sign-off; type in chat-input so the
    Coordinator answers; shot with pinned crew-handover in the graph (and Crew feed tab) -> finish (shot)."""
    page.goto(base + "/")
    page.wait_for_selector(SEL["request_input"], timeout=15_000)
    page.wait_for_function(
        """(id) => { const b = document.querySelector(`[data-testid="tool-${id}"]`);
                     return b && b.getAttribute('data-available') === 'true'; }""",
        arg=tool, timeout=30_000)
    page.fill(SEL["request_input"], CREW_TOOLS[tool])
    # Studio's wrapping textarea: Enter (no Shift) still submits via form.requestSubmit().
    page.locator(SEL["request_input"]).press("Enter")
    page.wait_for_selector(SEL["route_confirm"], timeout=15_000)
    if "Enter submitted the wrapped request box" not in result.setdefault("notes", []):
        result["notes"].append("Enter submitted the wrapped request box")
    page.wait_for_selector(SEL["route_pick"], timeout=5_000)
    page.wait_for_selector(SEL["route_reason"], timeout=5_000)
    pick = page.inner_text(SEL["route_pick"]) or ""
    if not page.locator(SEL["tool"].format(id=tool)).count():
        raise PWTimeout(f"tool {tool} missing from the picker")
    _shoot(page, shots["route"]["path"], result, shots["route"]["name"], PWTimeout)
    result.setdefault("picks", {})[tool] = pick.strip()
    page.click(SEL["route_confirm"])
    page.wait_for_selector(SEL["signoff_option"], timeout=SIGNOFF_TIMEOUT_MS)
    page.wait_for_selector(SEL["signoff_ready"], timeout=5_000)
    page.wait_for_selector(SEL["signoff_shows"], timeout=5_000)
    _assert_crew_handover(page, PWTimeout)
    page.wait_for_selector(SEL["findings"], timeout=10_000)
    # 390 px plan: shoot every feed tab that exists (including Crew) while the run is waiting.
    _shoot_feed_tabs(page, shots, result, PWTimeout)
    # Crew tab shows the handover in the feed; findings and sign-off stay in their own panels.
    if page.locator(SEL["feed_tab_crew"]).count():
        _to_top(page.locator(SEL["feed_tab_crew"]))
        page.click(SEL["feed_tab_crew"])
        page.wait_for_selector(SEL["feed_handover"], timeout=10_000)
    if not page.locator(SEL["signoff_ready"]).count():
        raise PWTimeout("sign-off panel left the waiting state after opening the Crew tab")
    _ask_chat(page, PWTimeout)
    _shoot_chat(page, shots, result, PWTimeout)
    page.locator(SEL["graph"]).scroll_into_view_if_needed()
    _shoot(page, shots["signoff"]["path"], result, shots["signoff"]["name"], PWTimeout)
    _shoot_findings_with_explain(page, shots, result, PWTimeout)
    st = _finish_run(page)
    if st == "failed":
        raise PWTimeout(f"run ended failed after sign-off (run-status={st})")
    page.wait_for_selector(SEL["findings"], timeout=10_000)
    _assert_crew_handover(page, PWTimeout)
    page.locator(SEL["graph"]).scroll_into_view_if_needed()
    _shoot(page, shots["finished"]["path"], result, shots["finished"]["name"], PWTimeout)


def _load_replay():
    import importlib.util
    path = ROOT / "ui" / "fixtures" / "replay_unverified.py"
    spec = importlib.util.spec_from_file_location("gw_replay_unverified", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assert_replay_is_offline():
    """Refuse to start if ReplayLlm would make a live model or network call.

    The fixture constructs ReplayLlm in mode="mock" and returns recorded drafts from
    complete(). A prompt that is not in the recording falls back to Llm._mock
    (litellm.completion(..., mock_response=...)), which is local and uses no key.
    """
    os.environ.pop("OPENROUTER_API_KEY", None)
    os.environ.pop("GW_LIVE", None)
    os.environ["GW_MOCK"] = "1"
    os.environ["GROUNDWORK_LLM_MODE"] = "mock"
    mod = _load_replay()
    drafts = mod.recorded_drafts()
    if not drafts:
        raise RuntimeError("replay_unverified: no recorded drafts found; refusing to start")
    src = (ROOT / "ui" / "fixtures" / "replay_unverified.py").read_text()
    if 'super().__init__(mode="mock"' not in src:
        raise RuntimeError("replay_unverified: ReplayLlm is not constructed in mock mode; refusing to start")
    llm = mod.ReplayLlm(list(drafts))
    if getattr(llm, "mode", None) != "mock":
        raise RuntimeError(f"replay_unverified: ReplayLlm.mode is {llm.mode!r}, not mock; refusing to start")
    names = [n for n, _ in drafts]
    print("replay offline check: ok (mode=mock, no key, no GW_LIVE); recorded prompts:", names)
    return mod, drafts


class ReplayServer:
    """uvicorn in a thread: real engine + ReplayLlm, port 8010 as in the fixture header."""

    def __init__(self, port: int, drafts, replay_mod):
        self.port, self.tmp = port, Path(tempfile.mkdtemp(prefix="gw-replay-shots-"))
        self.drafts, self.mod = drafts, replay_mod
        self.server = self.thread = self.llm = None
        self.cost_log = self.tmp / "cost-log.jsonl"

    def start(self):
        import uvicorn
        from api.app import create_app
        from engine.runner import Engine
        from engine.store import Store
        os.environ["GROUNDWORK_DATA"] = str(self.tmp)
        os.environ["GROUNDWORK_LLM_MODE"] = "mock"
        os.environ["GW_MOCK"] = "1"
        os.environ["GW_MOCK_STEP_MS"] = "0"
        os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ.pop("GW_LIVE", None)
        self.llm = self.mod.ReplayLlm(list(self.drafts), cost_log=self.cost_log)
        engine = Engine(Store(str(self.tmp / "engine.db")), self.llm)
        cfg = uvicorn.Config(create_app(engine), host="127.0.0.1", port=self.port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        t0 = time.time()
        while not self.server.started:
            if time.time() - t0 > 30 or not self.thread.is_alive():
                raise RuntimeError("replay server did not start")
            time.sleep(0.05)

    def check_cost_log(self):
        if not self.cost_log.is_file():
            return
        import json
        live = []
        for line in self.cost_log.read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e.get("mode") == "live":
                live.append(e)
        if live:
            raise RuntimeError(f"replay cost log has {len(live)} live line(s); refusing to keep the shot")

    def stop(self):
        if self.server:
            self.server.should_exit = True
        if self.thread:
            self.thread.join(timeout=15)
        shutil.rmtree(self.tmp, ignore_errors=True)


def replay_port() -> int:
    """Prefer 8010 as documented in ui/fixtures/replay_unverified.py; else a free port."""
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 8010))
            return 8010
    except OSError:
        return free_port()


def _start_change_register(base: str) -> str:
    import json
    import urllib.request
    req = urllib.request.Request(
        base + "/api/runs",
        data=json.dumps({"tool_id": "contracts.change-register"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    rid = body.get("run_id") or body.get("id")
    if not rid:
        raise RuntimeError(f"POST /api/runs returned no run_id: {body!r}")
    return rid


def _department_node_title(page) -> str:
    loc = page.locator('[data-testid="node-department"]')
    if not loc.count():
        return ""
    text = (loc.first.inner_text() or "").strip()
    return text.splitlines()[0].strip() if text else ""


def confirm_narrative_from_recording(base: str, run_id: str, drafts, llm, result: dict) -> None:
    """Show that section 5 (narrative) came from the recording, not the mock fallback."""
    names = [n for n, _ in drafts]
    recorded = next((text for n, text in reversed(list(drafts)) if n == "narrative"), None)
    calls = list(getattr(llm, "calls", []) or [])
    lines = [
        f"recorded_drafts() names: {names}",
        f"narrative in recorded_drafts(): {'narrative' in names}",
        f"ReplayLlm.calls: {calls}",
        f"narrative in ReplayLlm.calls: {'narrative' in calls}",
    ]
    if recorded:
        lines.append(f"recorded narrative starts: {recorded[:80]!r}")
    else:
        lines.append("recorded narrative: MISSING")
    import json
    import urllib.request
    rendered = None
    def _strings(obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, dict):
            for v in obj.values():
                yield from _strings(v)
        elif isinstance(obj, list):
            for v in obj:
                yield from _strings(v)

    with urllib.request.urlopen(base + f"/api/runs/{run_id}", timeout=30) as resp:
        detail = json.load(resp)
    # Compare parsed strings (json.dumps would escape the quotes in the recorded note).
    found_in = None
    for st in (detail.get("steps") or []):
        if not isinstance(st, dict):
            continue
        for s in _strings(st.get("result")):
            if recorded and s == recorded:
                found_in = st.get("step_id") or st.get("id")
                rendered = recorded
                break
        if rendered:
            break
    if rendered:
        lines.append(
            f"GET /api/runs/:id step {found_in!r} note/result equals the recorded narrative text"
        )
    else:
        lines.append("GET /api/runs/:id has no string equal to the recorded narrative text")
    result["narrative_evidence"] = {
        "recorded_names": names,
        "calls": calls,
        "recorded_present": "narrative" in names,
        "called": "narrative" in calls,
        "text_matches_recording": bool(rendered),
    }
    result.setdefault("notes", []).extend(lines)
    for line in lines:
        print("GAP CHECK 2:", line)


def _unverified(page, base: str, shot: dict, result: dict, PWTimeout) -> None:
    """Open /?run_id=<id> on the replay server, wait for the badge, focus the High finding, shoot."""
    rid = _start_change_register(base)
    result["unverified_run_id"] = rid
    page.goto(f"{base}/?run_id={rid}")
    page.wait_for_selector(SEL["unverified_badge"], timeout=SIGNOFF_TIMEOUT_MS)
    page.wait_for_selector(SEL["signoff_ready"], timeout=SIGNOFF_TIMEOUT_MS)
    page.wait_for_selector('[data-testid="node-department"]', timeout=15_000)
    title = _department_node_title(page)
    result["department_node"] = title
    result.setdefault("notes", []).append(f"/?run_id= department node title: {title!r}")
    print(f"GAP CHECK 1: /?run_id= department node title is {title!r} (want 'Contracts')")
    page.wait_for_selector(SEL["unverified_finding_link"], timeout=10_000)
    page.locator(SEL["unverified_finding_link"]).first.click()
    info = page.evaluate(
        """() => {
          const el = document.activeElement;
          return {
            id: el && el.id,
            severity: el && el.getAttribute('data-severity'),
            testid: el && el.getAttribute('data-testid'),
            text: el && (el.innerText || '').slice(0, 300),
          };
        }"""
    )
    sev = (info or {}).get("severity") or ""
    if sev.lower() != "high":
        raise PWTimeout(f"unverified-finding-link did not focus a High finding: {info!r}")
    blob = ((info or {}).get("text") or "") + ((info or {}).get("testid") or "")
    if "figure_check" not in blob.lower() and "figure" not in blob.lower():
        # severity High is required; figure_check usually appears in the finding title or code.
        result.setdefault("notes", []).append(f"focused High finding text has no figure_check mention: {info!r}")
    page.locator(SEL["findings"]).scroll_into_view_if_needed()
    _shoot(page, shot["path"], result, shot["name"], PWTimeout)


class NoKeyFallbackServer:
    """Real engine + Llm(mode='live') with no key and GW_MOCK unset.

    A live call falls back to mock with reason 'no key' (local mock text, no
    network). Used only for the 390 px mock-badge shot. Cost log must have no
    live lines.
    """

    def __init__(self, port: int):
        self.port, self.tmp = port, Path(tempfile.mkdtemp(prefix="gw-nokey-shots-"))
        self.server = self.thread = self.llm = None
        self.cost_log = self.tmp / "cost-log.jsonl"

    def start(self):
        import uvicorn
        from api.app import create_app
        from engine.runner import Engine
        from engine.store import Store
        from models.llm import Llm
        os.environ["GROUNDWORK_DATA"] = str(self.tmp)
        os.environ["GW_MOCK_STEP_MS"] = "0"
        os.environ.pop("OPENROUTER_API_KEY", None)
        os.environ.pop("GW_LIVE", None)
        os.environ.pop("GW_MOCK", None)  # complete() would otherwise force mock with no llm.mode event
        os.environ.pop("GROUNDWORK_LLM_MODE", None)
        self.llm = Llm(mode="live", cost_log=self.cost_log)
        if self.llm.mode != "live":
            raise RuntimeError(f"NoKeyFallbackServer: Llm.mode is {self.llm.mode!r}, not live")
        engine = Engine(Store(str(self.tmp / "engine.db")), self.llm)
        engine.step_delay_ms = 0
        cfg = uvicorn.Config(create_app(engine), host="127.0.0.1", port=self.port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        t0 = time.time()
        while not self.server.started:
            if time.time() - t0 > 30 or not self.thread.is_alive():
                raise RuntimeError("no-key fallback server did not start")
            time.sleep(0.05)

    def check_cost_log(self):
        if not self.cost_log.is_file():
            return
        import json
        live = []
        for line in self.cost_log.read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            if e.get("mode") == "live":
                live.append(e)
        if live:
            raise RuntimeError(f"no-key fallback cost log has {len(live)} live line(s); refusing to keep the shot")

    def stop(self):
        if self.server:
            self.server.should_exit = True
        if self.thread:
            self.thread.join(timeout=15)
        shutil.rmtree(self.tmp, ignore_errors=True)


def _shoot_mock_badge(page, base: str, shot: dict, result: dict, PWTimeout) -> None:
    """Open ?tool=...&run=1&fallback=no-key, wait for the badge, confirm its copy, shoot."""
    tool = shot["tool"]
    page.goto(f"{base}/?tool={tool}&run=1&fallback=no-key")
    page.wait_for_selector(SEL["mock_badge"], timeout=SIGNOFF_TIMEOUT_MS)
    page.wait_for_selector(SEL["signoff_ready"], timeout=SIGNOFF_TIMEOUT_MS)
    badge = page.locator(SEL["mock_badge"]).first
    reason = badge.get_attribute("data-reason") or ""
    text = (badge.inner_text() or "").replace("\n", " ").strip()
    label = badge.get_attribute("aria-label") or ""
    if reason != "no key":
        raise PWTimeout(f"mock-badge data-reason={reason!r}, expected 'no key'")
    if "Synthetic text, not a model" not in text or "no model key set" not in text:
        raise PWTimeout(f"mock-badge text missing expected copy: {text!r}")
    if "Synthetic text, not a model" not in label or "no model key set" not in label:
        raise PWTimeout(f"mock-badge aria-label missing expected copy: {label!r}")
    result.setdefault("notes", []).append(f"mock-badge visible ({text})")
    page.locator(SEL["mock_badge"]).first.scroll_into_view_if_needed()
    _shoot(page, shot["path"], result, shot["name"], PWTimeout)


def take_mock_badge_shot(out_dir: Path, result: dict, width: int = WIDTH) -> None:
    """390 px only: live-to-mock 'no key' badge at ?fallback=no-key. No-op at other widths."""
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    shot = result.pop("_mock_badge", None)
    if shot is None:
        return
    srv = NoKeyFallbackServer(free_port())
    srv.start()
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            ctx = browser.new_context(viewport=viewport_for(width))
            page = ctx.new_page()
            try:
                _shoot_mock_badge(page, f"http://127.0.0.1:{srv.port}", shot, result, PWTimeout)
                srv.check_cost_log()
            except (PWTimeout, TimeoutError, RuntimeError) as e:
                result["failed"].append(
                    ("mock-badge", f"mock-badge shot failed: {str(e).splitlines()[0]}")
                )
                if shot["path"].exists() and shot["name"] not in result["ok"]:
                    shot["path"].unlink()
            browser.close()
    finally:
        srv.stop()


def take_shots(base: str, out_dir: Path, width: int = WIDTH) -> dict:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {"ok": [], "failed": [], "skipped": []}
    plan = planned_shots(out_dir, width=width)
    by_tool: dict[str, dict] = {}
    unverified = None
    mock_badge = None
    for s in plan:
        if s["kind"] == "unverified":
            unverified = s
            continue
        if s["kind"] == "mock-badge":
            mock_badge = s
            continue
        if s["tool"]:
            by_tool.setdefault(s["tool"], {})[s["kind"]] = s
    with sync_playwright() as p:
        browser = launch_browser(p)
        ctx = browser.new_context(viewport=viewport_for(width))
        page = ctx.new_page()
        try:
            _overview(page, base, plan[0], result, PWTimeout)
        except (PWTimeout, TimeoutError) as e:
            result["failed"].append(("overview", f"overview shot failed: {str(e).splitlines()[0]}"))
        for tool, shots in by_tool.items():
            if tool in NOT_SERVED:
                result["skipped"].append((tool, NOT_SERVED[tool]))
                continue
            try:
                _crew_run(page, base, tool, shots, result, PWTimeout)
            except (PWTimeout, TimeoutError) as e:
                result["failed"].append((tool, f"crew shots failed (run-status={_status(page) or '?'}): {str(e).splitlines()[0]}"))
        browser.close()
    result["_unverified"] = unverified
    result["_mock_badge"] = mock_badge
    return result


def take_unverified_shot(out_dir: Path, result: dict, width: int = WIDTH) -> None:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    shot = result.pop("_unverified", None) or next(
        s for s in planned_shots(out_dir, width=width) if s["kind"] == "unverified"
    )
    try:
        mod, drafts = assert_replay_is_offline()
    except Exception as e:
        result["failed"].append(("change-register-unverified", f"replay offline check failed: {e}"))
        return
    srv = ReplayServer(replay_port(), drafts, mod)
    srv.start()
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            ctx = browser.new_context(viewport=viewport_for(width))
            page = ctx.new_page()
            try:
                _unverified(page, f"http://127.0.0.1:{srv.port}", shot, result, PWTimeout)
                rid = result.get("unverified_run_id")
                if rid:
                    confirm_narrative_from_recording(
                        f"http://127.0.0.1:{srv.port}", rid, drafts, srv.llm, result
                    )
                srv.check_cost_log()
            except (PWTimeout, TimeoutError, RuntimeError) as e:
                result["failed"].append(
                    ("change-register-unverified", f"unverified shot failed: {str(e).splitlines()[0]}")
                )
                # drop a half-written PNG so a failed shot is not committed
                if shot["path"].exists() and shot["name"] not in result["ok"]:
                    shot["path"].unlink()
            browser.close()
    finally:
        srv.stop()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="list the planned shots and exit")
    ap.add_argument("--ui-dist", default=None)
    ap.add_argument("--out", default=None, help="output directory (default: docs/shots, or docs/shots/390 when --width 390)")
    ap.add_argument(
        "--width",
        type=int,
        default=WIDTH,
        help="viewport width in px (use 390 for mobile shots under docs/shots/390/)",
    )
    ap.add_argument(
        "--base-url",
        default=None,
        help="shoot an already-running demo (e.g. `sh demo.sh`) instead of starting an in-process server",
    )
    args = ap.parse_args(argv)
    width = args.width
    if args.out is not None:
        out_dir = Path(args.out)
    else:
        out_dir = (DEFAULT_OUT / "390") if width == MOBILE_WIDTH else DEFAULT_OUT
    shots = planned_shots(out_dir, width=width)
    dist = find_dist(args.ui_dist)
    vp = viewport_for(width)
    if args.dry_run:
        print(f"UI build: {dist or 'NOT FOUND'}")
        print(f"base-url: {args.base_url or '(start in-process, same stack as demo.sh: api.app + ui/dist)'}")
        print(f"viewport: {vp['width']}x{vp['height']}; wait target: {SEL['signoff_ready']}; crew flow: {SEL['request_input']} -> {SEL['route_confirm']}")
        print(f"unverified: ui/fixtures/replay_unverified.py on port 8010 (recorded drafts, no model call); selectors {SEL['crew_handover']}, {SEL['chat_input']}, {SEL['chat_send']}")
        for s in shots:
            rel = s["path"].relative_to(ROOT) if s["path"].is_relative_to(ROOT) else s["path"]
            print(f"{rel}  <- {s['tool'] or 'console overview (idle, full page)'} [{s['kind']}]")
        return 0
    if args.base_url:
        res = take_shots(args.base_url.rstrip("/"), out_dir, width=width)
    else:
        if dist is None:
            print("No built UI found at ui/dist (rebuild with scripts/build_ui.sh).", file=sys.stderr)
            return 2
        srv = Server(free_port())
        srv.start()
        try:
            res = take_shots(f"http://127.0.0.1:{srv.port}", out_dir, width=width)
        finally:
            srv.stop()
    take_unverified_shot(out_dir, res, width=width)
    take_mock_badge_shot(out_dir, res, width=width)
    print("saved:", ", ".join(res["ok"]) or "none")
    for tool, why in res.get("skipped") or []:
        print(f"SKIPPED {tool}: {why}")
    for note in res.get("notes") or []:
        print(f"NOTE {note}")
    for tool, why in res["failed"]:
        print(f"NOT SHOT {tool}: {why}")
    return 0 if not res["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
