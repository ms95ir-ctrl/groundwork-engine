#!/usr/bin/env python3
"""Raw parts of the morning report. Every section is a real command run at this moment.

Prints markdown to stdout. Values are never invented or tidied: a failed command's
stderr and exit code are pasted, and the script continues. Timeouts apply per section.

Usage:  .venv/bin/python scripts/morning_raw.py
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COST_LOG = ROOT / "var" / "cost-log.jsonl"
STATUS_TABLE = ROOT / "scripts" / "status_table.py"
DEFAULT_TIMEOUT = 60


def run(cmd: str, timeout: float = DEFAULT_TIMEOUT, cwd: Path | None = None,
        env: dict | None = None, shell: bool = True) -> dict:
    """Run a command; return {cmd, exit, stdout, stderr, timed_out} with raw text (no tidy)."""
    try:
        p = subprocess.run(cmd, shell=shell, cwd=str(cwd or ROOT),
                           capture_output=True, text=True, timeout=timeout,
                           env=env or os.environ.copy())
        return {"cmd": cmd, "exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr,
                "timed_out": False}
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode() if isinstance(e.stderr, bytes) else (e.stderr or "")
        return {"cmd": cmd, "exit": None, "stdout": out, "stderr": (err + f"\n[timed out after {timeout}s]").lstrip(),
                "timed_out": True}


def fence(body: str) -> str:
    text = body if body.endswith("\n") or body == "" else body + "\n"
    # Use a fence longer than any run of backticks in the body so the block stays intact.
    n = 3
    while ("`" * n) in text:
        n += 1
    tick = "`" * n
    return f"{tick}\n{text}{tick}\n"


def format_result(r: dict) -> str:
    parts = []
    if r.get("stdout"):
        parts.append(r["stdout"])
    if r.get("stderr"):
        parts.append(r["stderr"] if not parts else ("stderr:\n" + r["stderr"]))
    if r["exit"] not in (0, None) or r.get("timed_out") or not r.get("stdout"):
        extra = f"exit code: {r['exit']}"
        if r.get("timed_out"):
            extra += " (timed out)"
        if extra not in "".join(parts):
            parts.append(extra + "\n")
    return "".join(parts) if parts else f"exit code: {r['exit']}\n"


def section(heading_cmd: str, body: str) -> str:
    return f"## `{heading_cmd}`\n\n{fence(body)}\n"


def git_log(timeout: float = 30) -> str:
    cmd = "git log refs/heads/engine --oneline -- | head -60"
    return section(cmd, format_result(run(cmd, timeout=timeout)))


def pytest_tail(timeout: float = 180) -> str:
    pytest = ROOT / ".venv" / "bin" / "pytest"
    exe = str(pytest) if pytest.exists() else "pytest"
    cmd = f"{exe} -o addopts=\"\" -q 2>&1 | tail -25"
    return section('pytest -q 2>&1 | tail -25', format_result(run(cmd, timeout=timeout)))


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _port_free(port: int) -> bool:
    s = socket.socket()
    try:
        return s.connect_ex(("127.0.0.1", port)) != 0
    finally:
        s.close()


def demo_startup_head(timeout: float = 90, wait_after_term: float = 10) -> str:
    """Start demo.sh on a free port, capture the first 20 lines, TERM the process group, confirm the port is free.

    TERM only (Platform 283060e: SSE ends on client disconnect). No KILL.
    """
    heading = "demo.sh on a free PORT (first 20 lines of startup, then process-group TERM)"
    if not (ROOT / "demo.sh").exists():
        return section(heading, "demo.sh does not exist\n")
    port = _free_port()
    env = {k: v for k, v in os.environ.items() if k not in ("OPENROUTER_API_KEY", "GW_LIVE")}
    env["PORT"] = str(port)
    env["PYTHONUNBUFFERED"] = "1"
    out_path = Path(tempfile.mkdtemp(prefix="gw-morning-demo-")) / "demo-out.txt"
    pgid = None
    notes = []
    head = ""
    try:
        # New session only (no setsid binary): setsid would fork if we are already a session
        # leader, the parent would exit 0, and the server would be left in another group.
        out_f = open(out_path, "w")
        proc = subprocess.Popen(["sh", "./demo.sh"], cwd=str(ROOT), env=env,
                                stdout=out_f, stderr=subprocess.STDOUT,
                                start_new_session=True)
        pgid = os.getpgid(proc.pid)
        deadline = time.time() + timeout
        while time.time() < deadline:
            out_f.flush()
            lines = out_path.read_text(errors="replace").splitlines()
            if lines:
                head = "\n".join(lines[:20])
            if len(lines) >= 20:
                break
            if proc.poll() is not None:
                notes.append(f"demo.sh exited early with code {proc.returncode}")
                break
            time.sleep(0.1)
        else:
            notes.append(f"timed out after {timeout}s waiting for 20 lines")
            lines = out_path.read_text(errors="replace").splitlines() if out_path.exists() else []
            head = "\n".join(lines[:20])
    finally:
        if pgid is not None:
            try:
                os.killpg(pgid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=wait_after_term)
            except subprocess.TimeoutExpired:
                notes.append(f"process group {pgid} still running after TERM ({wait_after_term}s); no KILL sent")
            except NameError:
                pass
        time.sleep(0.2)
        notes.append(f"port {port} free: {'yes' if _port_free(port) else 'no'}")
        if out_path.exists():
            # keep a copy the caller can inspect; this is not the gitignored var/demo-head.txt
            pass
        try:
            shutil.rmtree(out_path.parent, ignore_errors=True)
        except OSError:
            pass
    body = (head + ("\n" if head and not head.endswith("\n") else ""))
    if notes:
        body += ("\n" if body and not body.endswith("\n") else "") + "\n".join(notes) + "\n"
    return section(heading, body or "(no output)\n")


def gh_open_pr_count(timeout: float = 30) -> str:
    """Run gh separately from wc so a failed gh cannot look like '0' open PRs."""
    heading = "gh pr list --state open --limit 100 | wc -l"
    gh_cmd = "gh pr list --state open --limit 100"
    r = run(gh_cmd, timeout=timeout)
    if r["timed_out"] or r["exit"] not in (0,):
        body = "gh exit code: {exit}{to}\n".format(exit=r["exit"], to=" (timed out)" if r["timed_out"] else "")
        if r["stdout"]:
            body += "stdout:\n" + r["stdout"]
        if r["stderr"]:
            body += r["stderr"] if r["stderr"].endswith("\n") else r["stderr"] + "\n"
        # Deliberately no wc of a failed listing.
        return section(heading, body)
    listed = r["stdout"]
    # wc -l counts newline-terminated lines, matching the pipeline in the brief
    count = subprocess.run(["wc", "-l"], input=listed, capture_output=True, text=True).stdout
    body = count if count.endswith("\n") else count + "\n"
    return section(heading, body)


def status_table(timeout: float = 30) -> str:
    heading = "scripts/status_table.py"
    if not STATUS_TABLE.exists():
        return section(heading, "scripts/status_table.py does not exist\n")
    r = run(f"{sys.executable} {STATUS_TABLE}", timeout=timeout)
    return section(heading, format_result(r))


def usd(entry: dict) -> float:
    """models/llm.py writes `usd`; earlier lines used `cost_usd`. Same fallback as Llm.total_cost."""
    return float(entry.get("usd", entry.get("cost_usd", 0.0)) or 0.0)


def cost_total(path: Path | None = None) -> str:
    path = Path(path) if path is not None else COST_LOG
    heading = "var/cost-log.jsonl (line count; USD live and mock)"
    lines_out = [f"path: {path}"]
    if not path.exists():
        lines_out.append("0 lines")
        lines_out.append("file missing; the demo writes to a temp cost log, which does not count")
        return section(heading, "\n".join(lines_out) + "\n")
    raw = path.read_text().splitlines()
    live = mock = 0.0
    other = 0.0
    parsed = 0
    errors = []
    for i, line in enumerate(raw, 1):
        if not line.strip():
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError as ex:
            errors.append(f"line {i}: {ex}")
            continue
        parsed += 1
        mode = e.get("mode")
        if mode == "live":
            live += usd(e)
        elif mode == "mock":
            mock += usd(e)
        else:
            other += usd(e)
    lines_out.append(f"{len(raw)} lines")
    lines_out.append(f"USD live: {live}")
    lines_out.append(f"USD mock: {mock}")
    if other:
        lines_out.append(f"USD other/unspecified mode: {other}")
    if errors:
        lines_out.append("parse errors:")
        lines_out.extend(errors)
    return section(heading, "\n".join(lines_out) + "\n")


def report() -> str:
    parts = [
        "# Morning report: raw output",
        "",
        "Generated by `scripts/morning_raw.py`. Each section is the output of the command in the heading, run now.",
        "",
        git_log(),
        pytest_tail(),
        demo_startup_head(),
        gh_open_pr_count(),
        status_table(),
        cost_total(),
    ]
    return "\n".join(parts).rstrip() + "\n"


def main() -> int:
    sys.stdout.write(report())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
