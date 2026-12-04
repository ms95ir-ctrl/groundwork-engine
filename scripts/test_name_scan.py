"""scripts/name_scan.sh against a temp git repo and a temp patterns file with a fake token.

The token is built at run time, so this file never contains it as one string.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "name_scan.sh"
TOKEN = "zzq" + "-fake-" + "name-" + "7731"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def _run(args, cwd, env_extra=None):
    env = {k: v for k, v in os.environ.items() if k != "GW_NAME_PATTERNS"}
    env.update(env_extra or {})
    return subprocess.run(["sh", str(SCRIPT), *args], cwd=cwd, env=env, capture_output=True, text=True)


def _repo(tmp_path, text):
    r = tmp_path / "repo"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True)
    (r / "a.md").write_text(text)
    subprocess.run(["git", "add", "a.md"], cwd=r, check=True)
    return r


def _patterns(tmp_path):
    p = tmp_path / "patterns.txt"
    p.write_text(TOKEN.upper() + "\n")
    return p


def test_no_pattern_file_skips(tmp_path):
    r = _repo(tmp_path, "nothing\n")
    out = _run([], r)
    assert out.returncode == 0 and out.stdout == "no pattern file given, skipped\n"


def test_hit_exits_1_and_prints_it(tmp_path):
    r = _repo(tmp_path, f"line one\nmet {TOKEN} on site\n")
    out = _run([str(_patterns(tmp_path))], r)
    assert out.returncode == 1 and f"a.md:2:met {TOKEN} on site" in out.stdout


def test_clean_exits_0_via_env(tmp_path):
    r = _repo(tmp_path, "Kronenbach Culvert only\n")
    out = _run([], r, {"GW_NAME_PATTERNS": str(_patterns(tmp_path))})
    assert out.returncode == 0 and TOKEN not in out.stdout


def test_real_tree_is_clean_for_the_fake_token(tmp_path):
    out = _run([str(_patterns(tmp_path))], SCRIPT.parent.parent)
    assert out.returncode == 0, out.stdout + out.stderr


def test_missing_pattern_file_is_a_usage_error(tmp_path):
    r = _repo(tmp_path, "x\n")
    assert _run([str(tmp_path / "nope.txt")], r).returncode == 2
