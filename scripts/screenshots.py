#!/usr/bin/env python3
"""Headless screenshots of Studio's war room (README material). Mock mode only, synthetic data, no key.

    python scripts/screenshots.py --dry-run          # list the planned shots, start nothing
    python scripts/screenshots.py                    # serve like `sh demo.sh`, save PNGs
    python scripts/screenshots.py --ui-dist PATH     # unused for serving (api.app mounts ui/dist);
                                                     # still accepted so a missing ui/dist is reported
    python scripts/screenshots.py --base-url URL     # shoot an already-running demo instead

Server: the same stack as `sh demo.sh` — uvicorn api.app:app (which mounts ui/dist), mock LLM,
GW_MOCK=1, GW_MOCK_STEP_MS=0, no OPENROUTER_API_KEY / GW_LIVE, a fresh GROUNDWORK_DATA / temp DB
(an old DB crashes minutes-action-tracker). Nothing in api/ or ui/ is edited. Binds 127.0.0.1
on ${PORT:-a free port} and stops cleanly at the end.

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
SIGNOFF_TIMEOUT_MS = 90_000
TERMINAL = {"finished", "failed", "done", "ended", "rejected"}
# At least three starred tools, including daily-site-report: waiting sign-off + finished with findings.
FINISH_TOOLS = [
    "meeting-room.minutes-action-tracker",
    "qs-office.monthly-valuation-check",
    "site-gate.daily-site-report",
]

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
}

# All catalogued tools are served on this tree. Leave empty unless a tool is absent again.
NOT_SERVED: dict[str, str] = {}


def planned_shots(out_dir: Path) -> list[dict]:
    """Overview, then for each FINISH_TOOLS tool a waiting sign-off shot and a finished shot."""
    shots = [{"name": "overview", "tool": None, "kind": "overview", "path": out_dir / "overview.png"}]
    for t in FINISH_TOOLS:
        short = t.split(".", 1)[1]
        shots.append({"name": short, "tool": t, "kind": "signoff", "path": out_dir / f"{short}.png"})
        shots.append({"name": f"{short}-finished", "tool": t, "kind": "finished", "path": out_dir / f"{short}-finished.png"})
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


def take_shots(base: str, out_dir: Path) -> dict:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {"ok": [], "failed": [], "skipped": []}
    pending_finished = {s["tool"]: s for s in planned_shots(out_dir) if s["kind"] == "finished"}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT})
        page = ctx.new_page()
        for shot in planned_shots(out_dir):
            tool, kind = shot["tool"], shot["kind"]
            if kind == "finished":
                continue  # taken immediately after the matching waiting shot
            if tool in NOT_SERVED:
                result["skipped"].append((tool, NOT_SERVED[tool]))
                continue
            try:
                if kind == "overview":
                    page.goto(base + "/")
                    page.wait_for_selector(SEL["picker"], timeout=15_000)
                    # The picker renders the 18 catalog rows immediately as "not built" until /api/tools lands.
                    page.wait_for_function(
                        """() => {
                          const btn = document.querySelector('[data-testid="tool-planner.monthly-update-review"]');
                          return btn && btn.getAttribute('data-available') === 'true';
                        }""",
                        timeout=30_000,
                    )
                    # All 18 catalogued tools must be served; none marked unavailable.
                    for dept, slug in (
                        ("planner", "monthly-update-review"),
                        ("planner", "programme-quality-check"),
                        ("planner", "three-week-look-ahead"),
                        ("meeting-room", "decision-trail"),
                        ("meeting-room", "handover-pack"),
                        ("meeting-room", "minutes-action-tracker"),
                        ("qs-office", "monthly-valuation-check"),
                        ("qs-office", "budget-against-forecast"),
                        ("qs-office", "quantity-reconciliation"),
                        ("buyer", "quote-levelling"),
                        ("buyer", "procurement-schedule"),
                        ("buyer", "po-invoice-matching"),
                        ("contracts", "change-register"),
                        ("contracts", "notice-deadline-tracking"),
                        ("contracts", "delay-claim-build-up"),
                        ("site-gate", "daily-site-report"),
                        ("site-gate", "weekly-progress-report"),
                        ("site-gate", "labour-and-plant-records"),
                    ):
                        btn = page.locator(SEL["tool"].format(id=f"{dept}.{slug}"))
                        btn.wait_for(timeout=15_000)
                        if btn.get_attribute("data-available") == "false" or btn.is_disabled():
                            raise PWTimeout(f"{dept}.{slug} is not served (picker marks it unavailable)")
                    body = page.inner_text(SEL["picker"]) or ""
                    if "not served by the engine yet" in body.lower() or "not built" in body.lower():
                        raise PWTimeout("picker still shows a not-served / not-built tool")
                    page.screenshot(path=str(shot["path"]), full_page=True)
                    _dump_text(shot["path"], page)
                    result["ok"].append(shot["name"])
                    continue
                page.goto(f"{base}/?tool={tool}&run=1")
                page.wait_for_selector(SEL["picker"], timeout=15_000)
                btn = page.locator(SEL["tool"].format(id=tool))
                btn.wait_for(timeout=15_000)
                if btn.get_attribute("data-available") == "false" or btn.is_disabled():
                    result["skipped"].append((tool, "not served by the engine yet (tool disabled in the picker)"))
                    continue
                page.wait_for_selector(SEL["signoff_option"], timeout=SIGNOFF_TIMEOUT_MS)
                page.wait_for_selector(SEL["signoff_ready"], timeout=5_000)
                page.wait_for_selector(SEL["signoff_shows"], timeout=5_000)
                page.screenshot(path=str(shot["path"]), full_page=True)
                _dump_text(shot["path"], page)
                result["ok"].append(shot["name"])
                fin = pending_finished.get(tool)
                if fin:
                    st = _finish_run(page)
                    if st == "failed":
                        raise PWTimeout(f"run ended failed after sign-off (run-status={st})")
                    page.wait_for_selector(SEL["findings"], timeout=10_000)
                    page.locator(SEL["findings"]).scroll_into_view_if_needed()
                    page.screenshot(path=str(fin["path"]), full_page=True)
                    _dump_text(fin["path"], page)
                    result["ok"].append(fin["name"])
            except (PWTimeout, TimeoutError) as e:
                result["failed"].append((tool or "overview", f"{kind} shot failed (run-status={_status(page) or '?'}): {str(e).splitlines()[0]}"))
        browser.close()
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="list the planned shots and exit")
    ap.add_argument("--ui-dist", default=None)
    ap.add_argument("--out", default=str(ROOT / "docs" / "shots"))
    ap.add_argument(
        "--base-url",
        default=None,
        help="shoot an already-running demo (e.g. `sh demo.sh`) instead of starting an in-process server",
    )
    args = ap.parse_args(argv)
    out_dir = Path(args.out)
    shots = planned_shots(out_dir)
    dist = find_dist(args.ui_dist)
    if args.dry_run:
        print(f"UI build: {dist or 'NOT FOUND'}")
        print(f"base-url: {args.base_url or '(start in-process, same stack as demo.sh: api.app + ui/dist)'}")
        print(f"viewport: {WIDTH} wide; wait target: {SEL['signoff_ready']}")
        for s in shots:
            rel = s["path"].relative_to(ROOT) if s["path"].is_relative_to(ROOT) else s["path"]
            print(f"{rel}  <- {s['tool'] or 'console overview (idle, full page)'} [{s['kind']}]")
        return 0
    if args.base_url:
        res = take_shots(args.base_url.rstrip("/"), out_dir)
    else:
        if dist is None:
            print("No built UI found at ui/dist (rebuild with scripts/build_ui.sh).", file=sys.stderr)
            return 2
        srv = Server(free_port())
        srv.start()
        try:
            res = take_shots(f"http://127.0.0.1:{srv.port}", out_dir)
        finally:
            srv.stop()
    print("saved:", ", ".join(res["ok"]) or "none")
    for tool, why in res.get("skipped") or []:
        print(f"SKIPPED {tool}: {why}")
    for tool, why in res["failed"]:
        print(f"NOT SHOT {tool}: {why}")
    return 0 if not res["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
