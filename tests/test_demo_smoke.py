"""Wraps scripts/demo_smoke.sh: demo.sh on a free 127.0.0.1 port, no keys, health + tools + run + SSE gate, clean stop."""
import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _can_bind() -> bool:
    try:
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.close()
        return True
    except OSError:
        return False


@pytest.mark.skipif(not _can_bind(), reason="cannot bind a port on 127.0.0.1 in this environment")
@pytest.mark.skipif(not (shutil.which("uv") and shutil.which("curl") and shutil.which("setsid") and shutil.which("pkill")),
                    reason="needs uv, curl, setsid and pkill on PATH")
def test_demo_smoke_script():
    env = {k: v for k, v in os.environ.items() if k not in ("OPENROUTER_API_KEY", "GW_LIVE")}
    p = subprocess.run(["sh", "scripts/demo_smoke.sh"], cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    out = p.stdout + p.stderr
    assert p.returncode == 0, out
    assert "SMOKE OK" in out and "orphan processes: 0" in out and "free: yes" in out
    assert "event=signoff.requested" in out
    head = (ROOT / "var" / "demo-head.txt").read_text().splitlines()
    assert 0 < len(head) <= 20 and any("mode=mock" in l for l in head)
