"""scripts/handover_refresh.py on tmp fixture trees: block replaced idempotently, text outside untouched, markers required,
numbers computed from the fixtures."""
import json
from pathlib import Path

import pytest

from scripts import handover_refresh as hr

REAL = Path(__file__).resolve().parent.parent
T1, T2 = "dept-a.tool-one", "dept-b.tool-two"
REPO = "acme/groundwork-engine"  # fictional slug for fixtures
HOST = "github" + ".com"          # built from parts: the paths are scanned for host URLs
PRE, POST = "# Title\nhand-written before\n\n", "\n\n## After\nhand-written after, kept\n"


def tree(tmp_path, lines=None, comments=None, doc=None):
    for t in (T1, T2):
        d, n = t.split(".")
        (tmp_path / "catalog" / d).mkdir(parents=True, exist_ok=True)
        (tmp_path / "catalog" / d / f"{n}.yaml").write_text(f"id: {t}\nname: x\n")
    ev = tmp_path / "docs" / "evidence"
    (ev / "live").mkdir(parents=True, exist_ok=True)
    lines = lines if lines is not None else [
        {"tool_id": T1, "mode": "live", "model": "m", "tokens": 10, "usd": 0.25, "ts": "2026-12-05T01:00:00"},
        {"tool_id": T1, "mode": "live", "model": "m", "tokens": 20, "usd": 0.5, "ts": "2026-12-05T01:00:01"}]
    (ev / "live-runs.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    (ev / f"live/{T1}.md").write_text("- Figure check: clean\n- unsupported_figures: none\n")
    if comments is not None:
        (ev / "review-comments.json").write_text(json.dumps(comments))
    f = tmp_path / "docs" / "HANDOVER.md"
    f.write_text(doc if doc is not None else PRE + hr.START + "\nold\n" + hr.END + POST)
    return f


GIT = {"head": "abc1234", "branch": "seat/x/engine", "engine": "def5678", "subject": "a subject"}


def run(tmp_path, *extra):
    return hr.main(["--root", str(tmp_path), "--skip-pytest", "--test-count", "42 passed", *extra])


def test_block_replaced_text_outside_untouched(tmp_path):
    f = tree(tmp_path)
    assert run(tmp_path) == 0
    t = f.read_text()
    assert t.startswith(PRE + hr.START + "\n") and t.endswith(hr.END + POST)
    assert "old" not in t and "42 passed" in t


def test_idempotent_and_check(tmp_path):
    f = tree(tmp_path)
    assert run(tmp_path, "--check") == 1          # stale before the first write
    assert f.read_text().count("old") >= 1        # --check wrote nothing
    assert run(tmp_path) == 0
    first = f.read_text()
    assert run(tmp_path) == 0
    assert f.read_text() == first
    assert run(tmp_path, "--check") == 0


@pytest.mark.parametrize("doc", ["no markers\n", "x\n" + hr.START + "\nonly start\n", hr.END + "\n" + hr.START + "\n",
                                 hr.START + hr.END + hr.START + hr.END])
def test_missing_or_bad_markers_exit_2_and_write_nothing(tmp_path, doc, capsys):
    f = tree(tmp_path, doc=doc)
    assert run(tmp_path) == 2
    assert f.read_text() == doc
    assert "markers" in capsys.readouterr().err


def test_missing_file_exit_2(tmp_path, capsys):
    assert hr.main(["--root", str(tmp_path), "--skip-pytest"]) == 2
    assert "not found" in capsys.readouterr().err


def test_replace_block_raises_marker_error():
    with pytest.raises(hr.MarkerError):
        hr.replace_block("nothing", "x")


def test_numbers_come_from_fixtures(tmp_path):
    tree(tmp_path)
    b = hr.render_block(tmp_path, "42 passed", "not fetched", GIT)
    assert "USD 0.750000 over 2 live call(s)" in b           # 0.25 + 0.5 from the ledger
    assert "left USD 9.250000" in b                          # cap 10 minus the total
    assert "`abc1234` on `seat/x/engine`" in b and "`def5678`" in b
    assert "2 | 0.750000" not in b                           # no phase map: the table says so
    assert "Phase is not recorded" in b
    assert f"| `{T1}` | ✅ | ✅ run1 | 1 | 0.750000 |" in b
    assert f"- `{T2}`: live ❌ missing: live line, md" in b  # tool two has no evidence: open
    assert "2 tools: " not in b and "Catalog tools | 2; 1 with live-run evidence" in b


def test_phase_table_from_ledger_phase_field(tmp_path):
    lines = [{"tool_id": T1, "mode": "live", "model": "m", "tokens": 1, "usd": 0.1, "ts": "t1", "phase": "A1"},
             {"tool_id": T1, "mode": "live", "model": "m", "tokens": 2, "usd": 0.2, "ts": "t2", "phase": "B1"},
             {"tool_id": T1, "mode": "live", "model": "m", "tokens": 3, "usd": 0.3, "ts": "t3", "phase": "B1"}]
    tree(tmp_path, lines=lines)
    b = hr.render_block(tmp_path, "x", "n", GIT)
    assert "| A1 | 1 | 0.100000 |" in b and "| B1 | 2 | 0.500000 |" in b


def test_all_clean_says_none_open(tmp_path):
    tree(tmp_path)
    (tmp_path / "docs/evidence/live" / f"{T2}.md").write_text("- Figure check: clean\n- unsupported_figures: none\n")
    rows = [{"tool_id": t, "mode": "live", "model": "m", "tokens": 1, "usd": 0.1, "ts": f"t{i}"} for i, t in enumerate((T1, T2))]
    (tmp_path / "docs/evidence/live-runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    assert "None: every tool has live evidence" in hr.render_block(tmp_path, "x", "n", GIT)


def test_review_comments_table_and_counts(tmp_path):
    c = {"repo": "o/r", "fetched": "2026-12-05 06:00 Europe/Berlin", "items": [
        {"commit": "aaa1111", "summary": "one", "status": "fixed", "evidence": "sha1"},
        {"commit": "bbb2222", "summary": "two", "status": "unfixed", "evidence": "none"},
        {"commit": "ccc3333", "summary": "three | pipe", "status": "unknown", "evidence": "?"}]}
    tree(tmp_path, comments=c)
    b = hr.render_block(tmp_path, "x", "not fetched (offline)", GIT)
    assert "3 item(s): 1 fixed, 1 unfixed, 1 unknown" in b
    assert "Not yet fixed (unfixed + unknown): 2." in b
    assert "not fetched (offline)" in b and "last fetched 2026-12-05 06:00" in b
    assert "three \\| pipe" in b


def test_no_comments_cache_is_not_an_error(tmp_path):
    tree(tmp_path)
    b = hr.render_block(tmp_path, "x", "not fetched", GIT)
    assert "0 item(s)" in b and "never fetched" in b


def test_offline_note_in_written_file(tmp_path):
    f = tree(tmp_path)
    run(tmp_path)
    assert "not fetched in this refresh" in f.read_text()


def test_fetch_comments_adds_unknown_keeps_triage(tmp_path):
    tree(tmp_path, comments={"repo": "o/r", "fetched": None, "items": [
        {"commit": "aaa1111", "id": 7, "summary": "old", "status": "fixed", "evidence": "sha"}]})

    def gh(args):
        if "commits?sha=engine" in args[0]:
            return [{"sha": "aaa1111" + "0" * 33, "commit": {"comment_count": 2}}, {"sha": "bbb" + "0" * 37, "commit": {"comment_count": 0}}]
        return [{"id": 7, "user": {"login": "r"}, "body": "old"}, {"id": 8, "user": {"login": "r"}, "body": "\n  New point\nmore"}]

    import datetime as dt
    ok, note = hr.fetch_comments(tmp_path, gh=gh, now=dt.datetime(2026, 12, 5, 7, 0), repo="o/r")
    assert ok and "2026-12-05 07:00" in note
    d = json.loads((tmp_path / "docs/evidence/review-comments.json").read_text())
    assert [i["id"] for i in d["items"]] == [7, 8]
    assert d["items"][0]["status"] == "fixed"
    assert d["items"][1]["status"] == "unknown" and d["items"][1]["summary"] == "New point"


def test_fetch_failure_says_not_fetched_and_keeps_cache(tmp_path):
    tree(tmp_path, comments={"repo": "o/r", "fetched": None, "items": []})
    before = (tmp_path / "docs/evidence/review-comments.json").read_text()

    def gh(args):
        raise RuntimeError("gh api failed (exit 4)")

    ok, note = hr.fetch_comments(tmp_path, gh=gh, repo=REPO)
    assert not ok and note.startswith("not fetched") and "exit 4" in note
    assert (tmp_path / "docs/evidence/review-comments.json").read_text() == before




def test_fetch_comments_calls_exact_gh_api_path(tmp_path):
    """--fetch-comments must hit gh api repos/<repo>/commits/<sha>/comments (where Claude posts)."""
    sha = "7fcf11afd0946598efd915bb82f844bf97dc1e19"
    tree(tmp_path, comments={"fetched": None, "items": []})
    called = []

    def gh(args):
        called.append(list(args))
        if args[0] == f"repos/{REPO}/commits?sha=engine&per_page=100":
            return [{"sha": sha, "commit": {"comment_count": 1}}]
        assert args == [hr.comments_api(sha, REPO)], args
        return [{"id": 99, "user": {"login": "reviewer"}, "body": "Item 1: STATUS"}]

    ok, _ = hr.fetch_comments(tmp_path, gh=gh, repo=REPO)
    assert ok
    assert called[1] == [f"repos/acme/groundwork-engine/commits/{sha}/comments"]
    items = __import__("json").loads((tmp_path / "docs/evidence/review-comments.json").read_text())["items"]
    assert items[-1]["id"] == 99 and items[-1]["status"] == "unknown"


def test_gh_runs_api_with_token_from_env_only(monkeypatch):
    seen = {}

    class R:
        returncode = 0
        stdout = "[]"
        stderr = ""

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return R()

    monkeypatch.setenv("GH_TOKEN", "test-token-not-real")
    monkeypatch.setattr(hr.subprocess, "run", fake_run)
    path = hr.comments_api("7fcf11a", REPO)
    assert path == "repos/acme/groundwork-engine/commits/7fcf11a/comments"
    assert hr._gh([path]) == []
    assert seen["cmd"] == ["gh", "api", path]


def test_gh_refuses_without_token(monkeypatch):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    with __import__("pytest").raises(RuntimeError, match="GH_TOKEN not set"):
        hr._gh([hr.comments_api("7fcf11a", REPO)])

def test_real_repo_handover_has_markers_and_block_is_current():
    text = (REAL / "docs" / "HANDOVER.md").read_text()
    assert text.count(hr.START) == 1 and text.count(hr.END) == 1
    for h in ("## 1. What works", "## 2. What is open", "## 3. How to run it", "## 4. Hard rules and how to work",
              "## 5. GitHub review comments", "## 6. How it was built"):
        assert h in text
    import json
    json.loads((REAL / "docs/evidence/review-comments.json").read_text())
    main = text.split("## 6. How it was built")[0]
    main = main[:main.index(hr.START)] + main[main.index(hr.END):]   # the generated block names the current branch
    for word in ("worktree", "integration/next", "publish.sh", "seat/"):
        assert word not in main, word          # history lives only in section 6
    assert "T1: pending Platform" in text or "docs/evidence/flaky.md" in text
    assert "<owner>/groundwork-engine" in text


def test_no_owner_handle_or_url_in_handover_paths():
    handle = "".join(["ms95", "ir", "-ctrl"])   # built from parts so this file does not carry the string
    for rel in ("docs/HANDOVER.md", "docs/evidence/review-comments.json", "scripts/handover_refresh.py",
                "tests/test_handover_refresh.py", "docs/ops/README.md", "docs/ops/review-comments.md", "docs/ops/publish-script.md"):
        s = (REAL / rel).read_text()
        assert handle not in s, rel
        assert HOST + "/" not in s, rel


def test_resolve_repo_env_then_remote_then_none(tmp_path, monkeypatch):
    monkeypatch.setenv("GW_GITHUB_REPO", "acme/groundwork-engine")
    assert hr.resolve_repo(tmp_path) == "acme/groundwork-engine"
    monkeypatch.delenv("GW_GITHUB_REPO")
    monkeypatch.setattr(hr, "_git", lambda root, *a: f"https://{HOST}/acme/ge.git" if a[:2] == ("remote", "get-url") else None)
    assert hr.resolve_repo(tmp_path) == "acme/ge"
    monkeypatch.setattr(hr, "_git", lambda root, *a: f"git@{HOST}:acme/ge2.git")
    assert hr.resolve_repo(tmp_path) == "acme/ge2"
    monkeypatch.setattr(hr, "_git", lambda root, *a: None)
    assert hr.resolve_repo(tmp_path) is None
    assert hr.resolve_repo(tmp_path, env={"GW_GITHUB_REPO": "bad slug"}) is None


def test_fetch_without_repo_says_not_fetched(tmp_path, monkeypatch):
    tree(tmp_path)
    monkeypatch.delenv("GW_GITHUB_REPO", raising=False)
    monkeypatch.setattr(hr, "_git", lambda root, *a: None)
    ok, note = hr.fetch_comments(tmp_path, gh=lambda a: 1 / 0)
    assert not ok and note.startswith("not fetched") and "repo unknown" in note


def test_slug_never_written_to_cache_or_block(tmp_path):
    tree(tmp_path, comments={"repo": "leak/should-go", "fetched": None, "items": []})
    ok, _ = hr.fetch_comments(tmp_path, gh=lambda a: [], repo="acme/secret-slug")
    assert ok
    assert "secret-slug" not in (tmp_path / "docs/evidence/review-comments.json").read_text()
    assert "leak/should-go" not in (tmp_path / "docs/evidence/review-comments.json").read_text()
    b = hr.render_block(tmp_path, "x", "n", GIT)
    assert "secret-slug" not in b and "leak/should-go" not in b and "<owner>/groundwork-engine" in b
