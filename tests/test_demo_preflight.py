"""demo.sh must say what is missing (uv, node/npm) instead of failing with a raw 'command not found'."""
import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SH = "/bin/sh"
BASICS = ("env", "mktemp", "cat", "dirname", "sh", "rm", "mkdir", "uname")


def _bin(tmp_path, extra=None):
    """A PATH dir holding only basic tools (no uv, node, npm), plus optional shims name -> script text."""
    b = tmp_path / "bin"
    b.mkdir()
    for n in BASICS:
        p = shutil.which(n)
        if p:
            (b / n).symlink_to(p)
    for name, text in (extra or {}).items():
        f = b / name
        f.write_text(text)
        f.chmod(f.stat().st_mode | stat.S_IXUSR)
    return b


def _run(cmd, cwd, path):
    env = {"PATH": str(path), "HOME": str(cwd), "LANG": "C.UTF-8"}
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=60)


def _clean(out):
    assert "command not found" not in out and "not found:" not in out.replace("not found, so", "")
    assert "Traceback" not in out and "No such file" not in out


def test_demo_without_uv_prints_clear_message_and_exits_127(tmp_path):
    b = _bin(tmp_path)
    assert shutil.which("uv", path=str(b)) is None
    r = _run([SH, str(ROOT / "demo.sh")], tmp_path, b)
    out = r.stdout + r.stderr
    assert r.returncode == 127
    assert "'uv' is not installed" in out
    assert "https://astral.sh/uv/install.sh" in out and "README.md" in out
    _clean(out)


def _mini_repo(tmp_path, with_dist=False):
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "ui").mkdir()
    (repo / "ui" / "package.json").write_text("{}")
    if with_dist:
        (repo / "ui" / "dist").mkdir()
    shutil.copy(ROOT / "demo.sh", repo / "demo.sh")
    shutil.copy(ROOT / "scripts" / "build_ui.sh", repo / "scripts" / "build_ui.sh")
    return repo


def test_demo_without_npm_falls_back_to_api_only_with_clear_message(tmp_path):
    repo = _mini_repo(tmp_path)
    b = _bin(tmp_path, {"uv": "#!/bin/sh\nexit 0\n"})  # fake uv: demo.py and uvicorn both "succeed"
    assert shutil.which("npm", path=str(b)) is None
    r = _run([SH, "demo.sh"], repo, b)
    out = r.stdout + r.stderr
    assert r.returncode == 0
    assert "node/npm not found" in out and "ui/dist cannot be built" in out
    assert "README.md" in out and "serving the API only" in out
    assert "UI: ui/dist not built; API only" in out
    _clean(out)


def test_demo_without_npm_but_with_prebuilt_dist_is_silent_about_npm(tmp_path):
    repo = _mini_repo(tmp_path, with_dist=True)
    b = _bin(tmp_path, {"uv": "#!/bin/sh\nexit 0\n"})
    r = _run([SH, "demo.sh"], repo, b)
    out = r.stdout + r.stderr
    assert r.returncode == 0 and "npm" not in out and "UI: serving ui/dist" in out
