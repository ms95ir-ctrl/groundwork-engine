#!/usr/bin/env python3
"""Rewrite the auto-generated block of docs/HANDOVER.md (one command, no model calls).

    uv run python scripts/handover_refresh.py                       # runs pytest for the count, offline for comments
    uv run python scripts/handover_refresh.py --skip-pytest --test-count "1533 passed, 1 skipped"   # fast hourly refresh
    uv run python scripts/handover_refresh.py --skip-pytest         # count shown as "not run in this refresh"
    GH_TOKEN=... GW_GITHUB_REPO=<owner>/<repo> uv run python scripts/handover_refresh.py --fetch-comments --skip-pytest
    uv run python scripts/handover_refresh.py --check               # exit 1 if the block in the file is out of date

Only the text between the markers
    <!-- handover:auto:start -->  ...  <!-- handover:auto:end -->
is replaced; everything outside them is left byte for byte. Running it twice gives the same file (the block carries no
timestamp). Exit codes: 0 written / up to date, 1 --check found a stale block, 2 markers missing or malformed or file missing.

Numbers: engine commit from git, spend and phases from docs/evidence/live-runs.jsonl and the phase map through the helpers in
scripts/status_report.py (imported, not copied), tool table from the catalog and the live evidence md files. The test count is
whatever pytest printed (or what you pass with --test-count); nothing is estimated.

Review comments: docs/evidence/review-comments.json holds one item per review point (commit, summary, status fixed |
unfixed | unknown, evidence). `--fetch-comments` asks GitHub (`gh api`, token only from the environment, never printed; the repo
slug comes from GW_GITHUB_REPO or `git remote get-url origin`, never from this file) for the
comments on the commits of branch engine that have any, adds new ones as `unknown` (body read, not triaged) and keeps the status
and evidence a person set. Offline or without a token the block says "not fetched" and shows the cached file as it is.
"""
from __future__ import annotations

import argparse
import os
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import status_report as sr  # noqa: E402

START = "<!-- handover:auto:start -->"
END = "<!-- handover:auto:end -->"
REPO_PLACEHOLDER = "<owner>/groundwork-engine"  # what the generated block shows; the real slug is never written to a file
CAP_USD = 10.0
HANDOVER = Path("docs/HANDOVER.md")
COMMENTS = Path("docs/evidence/review-comments.json")
STATUSES = ("fixed", "unfixed", "unknown")


class MarkerError(ValueError):
    pass


# ---- block replace ------------------------------------------------------------------------------------------------

def replace_block(text: str, block: str) -> str:
    """Swap the text between the markers for `block`; raise MarkerError unless there is exactly one well-ordered pair."""
    if text.count(START) != 1 or text.count(END) != 1:
        raise MarkerError(f"expected exactly one {START} and one {END} (found {text.count(START)} and {text.count(END)})")
    a, b = text.index(START), text.index(END)
    if b < a:
        raise MarkerError(f"{END} comes before {START}")
    return text[: a + len(START)] + "\n" + block.strip("\n") + "\n" + text[b:]


# ---- inputs -------------------------------------------------------------------------------------------------------

def _git(root: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def git_facts(root: Path) -> dict:
    return {"branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD"),
            "head": _git(root, "rev-parse", "--short", "HEAD"),
            "engine": _git(root, "rev-parse", "--short", "refs/heads/engine"),
            "subject": _git(root, "log", "-1", "--format=%s", "HEAD")}


def run_pytest(root: Path) -> str:
    """Run the whole suite and return pytest's last summary line (e.g. '1533 passed, 1 skipped in 61.2s')."""
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=root,
                           capture_output=True, text=True, timeout=1800)
    except (OSError, subprocess.SubprocessError):
        return "pytest could not be run"
    lines = [l for l in (r.stdout + r.stderr).splitlines() if re.search(r"\b(passed|failed|error)", l)]
    return lines[-1].strip("= ").strip() if lines else f"pytest printed no summary (exit {r.returncode})"


def load_comments(root: Path) -> dict:
    p = root / COMMENTS
    if not p.is_file():
        return {"fetched": None, "items": []}
    try:
        d = json.loads(p.read_text())
    except ValueError:
        return {"fetched": None, "items": [], "broken": True}
    d.pop("repo", None)  # the slug is never stored in the cache
    d.setdefault("fetched", None)
    d.setdefault("items", [])
    return d


def resolve_repo(root: Path, env=None) -> str | None:
    """`owner/name` of the GitHub repo: GW_GITHUB_REPO if set, else parsed from `git remote get-url origin`, else None."""
    env = os.environ if env is None else env
    slug = (env.get("GW_GITHUB_REPO") or "").strip().strip("/")
    if not slug:
        url = _git(root, "remote", "get-url", "origin") or ""
        m = re.search(r"github\.com[:/]+([^/\s]+/[^/\s]+?)(?:\.git)?/?$", url)
        slug = m.group(1) if m else ""
    return slug if re.fullmatch(r"[\w.-]+/[\w.-]+", slug) else None


def comments_api(sha: str, repo: str) -> str:
    """Exact gh api path commit comments are posted to: repos/<owner>/<repo>/commits/<sha>/comments."""
    return f"repos/{repo}/commits/{sha}/comments"


def _token_in_env() -> bool:
    """True when GH_TOKEN (or GITHUB_TOKEN, which gh also reads) is set. Never returns or logs the value."""
    return bool(os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"))


def _gh(args: list[str]):
    """Run `gh api <path>` with the caller's environment (GH_TOKEN from env). Never prints stdout, stderr, or the token."""
    if not _token_in_env():
        raise RuntimeError("GH_TOKEN not set in the environment")
    r = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"gh api failed (exit {r.returncode})")  # stderr is never echoed
    return json.loads(r.stdout or "null")


def fetch_comments(root: Path, gh=_gh, now: dt.datetime | None = None, repo: str | None = None) -> tuple[bool, str]:
    """Read commit comments from GitHub into the cache file. Returns (ok, one-line note). Never raises, never prints a token.

    Comments are read with `gh api repos/<owner>/<repo>/commits/<sha>/comments` (GH_TOKEN from the environment; repo from
    `repo`, GW_GITHUB_REPO or the origin remote). New comments are appended as status `unknown`; a status and evidence a
    person already set are left alone. The repo slug is not written to the cache or the document.
    """
    cache = load_comments(root)
    repo = repo or resolve_repo(root)
    if not repo:
        return False, "not fetched (RuntimeError: repo unknown; set GW_GITHUB_REPO=<owner>/<repo> or add an origin remote)"
    try:
        commits = gh([f"repos/{repo}/commits?sha=engine&per_page=100"])
        seen = {str(i.get("id")) for i in cache["items"] if i.get("id") is not None}
        for c in commits or []:
            if not (c.get("commit") or {}).get("comment_count"):
                continue
            full = c["sha"]
            sha = full[:7]
            for cm in gh([comments_api(full, repo)]) or []:
                cid = cm.get("id")
                if str(cid) in seen:
                    continue
                first = next((l.strip() for l in (cm.get("body") or "").splitlines() if l.strip()), "")
                cache["items"].append({"commit": sha, "id": cid, "author": (cm.get("user") or {}).get("login"),
                                       "summary": first[:200], "status": "unknown", "evidence": "new, not triaged"})
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError) as e:
        return False, f"not fetched ({type(e).__name__}: {e if isinstance(e, RuntimeError) else 'error'})"
    now = now or dt.datetime.now(dt.timezone(dt.timedelta(hours=1)))
    cache["fetched"] = now.strftime("%Y-%m-%d %H:%M") + " Europe/Berlin"
    (root / COMMENTS).write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n")
    return True, f"fetched {cache['fetched']}"


# ---- render -------------------------------------------------------------------------------------------------------

def _cell(s) -> str:
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")


def render_block(root: Path, test_line: str, comments_note: str, git: dict | None = None) -> str:
    git = git if git is not None else git_facts(root)
    evidence = sr.read_jsonl(root / "docs" / "evidence" / "live-runs.jsonl")
    rows = sr.tool_rows(root, evidence, [])
    calls = sr.live_calls(evidence, [])
    total = round(sum(sr._usd(c) for c in calls), 6)
    phases = sr.phase_costs(evidence, [], root)
    live_n = sum(1 for r in rows if r["is_live"])
    hit1 = sum(1 for r in rows if r["run1"] == "hit")
    clean = sum(1 for r in rows if r["latest"] == "clean")
    open_rows = [r for r in rows if r["latest"] != "clean" or not r["is_live"]]
    cm = load_comments(root)
    items = cm["items"]
    unfixed = [i for i in items if i.get("status") != "fixed"]

    L = ["_Generated by `scripts/handover_refresh.py`; do not edit by hand. Refresh with the command at the top of this file._", "",
         "### Snapshot", "",
         "| Item | Value |", "|---|---|",
         f"| This tree | `{git.get('head') or 'unknown'}` on `{git.get('branch') or 'unknown'}`: {_cell(git.get('subject'))} |",
         f"| `refs/heads/engine` | `{git.get('engine') or 'unknown'}` |",
         f"| Tests | {_cell(test_line)} |",
         f"| Catalog tools | {len(rows)}; {live_n} with live-run evidence; {hit1} with a run-1 figure hit; {clean} clean on their latest run |",
         f"| Model spend | USD {total:.6f} over {len(calls)} live call(s) (cap USD {CAP_USD:.2f}, left USD {CAP_USD - total:.6f}) |",
         ""]
    L += ["### Spend by phase", ""]
    if phases is None:
        L += ["Phase is not recorded (no phase map and no `phase` field), so there is no table.", ""]
    else:
        L += ["| Phase | Live calls | USD |", "|---|---|---|"] + [f"| {_cell(k)} | {n} | {u:.6f} |" for k, (n, u) in phases.items()] + [""]
    L += ["### Tool status (18 catalog tools)", "",
          "| Tool id | Live run | Figure check (run 1 → latest) | Runs | Cost USD |", "|---|---|---|---|---|"]
    L += [f"| `{r['id']}` | {_cell(r['live'])} | {_cell(r['figure'])} | {r['runs']} | {r['cost']:.6f} |" for r in rows]
    L += ["", "### Open tools (❌ or no data on the latest run)", ""]
    if open_rows:
        L += [f"- `{r['id']}`: live {r['live']}; figure check {r['figure']}" for r in open_rows]
    else:
        L += ["None: every tool has live evidence and is clean on its latest run."]
    L += ["", "### Review comments", "",
          f"GitHub commit comments ({REPO_PLACEHOLDER}): {comments_note}. Cache `docs/evidence/review-comments.json`"
          f"{', last fetched ' + cm['fetched'] if cm.get('fetched') else ', never fetched by a script'}.", ""]
    if cm.get("broken"):
        L += ["The cache file is not valid JSON; fix it.", ""]
    L += [f"{len(items)} item(s): {sum(1 for i in items if i.get('status') == 'fixed')} fixed, "
          f"{sum(1 for i in items if i.get('status') == 'unfixed')} unfixed, "
          f"{sum(1 for i in items if i.get('status') not in ('fixed', 'unfixed'))} unknown (body not read or not triaged).", ""]
    if items:
        L += ["| Commit | Item | Status | Evidence |", "|---|---|---|---|"]
        L += [f"| `{_cell(i.get('commit'))}` | {_cell(i.get('summary'))} | {_cell(i.get('status'))} | {_cell(i.get('evidence'))} |"
              for i in items]
        L += ["", f"Not yet fixed (unfixed + unknown): {len(unfixed)}."]
    return "\n".join(L) + "\n"


# ---- main ---------------------------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Rewrite the auto block of docs/HANDOVER.md")
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--file", type=Path, default=None, help="default: <root>/docs/HANDOVER.md")
    p.add_argument("--skip-pytest", action="store_true", help="do not run pytest")
    p.add_argument("--test-count", default=None, help='pytest summary to show, e.g. "1533 passed, 1 skipped" (implies no run)')
    p.add_argument("--fetch-comments", action="store_true", help="read GitHub commit comments with gh (token from env only)")
    p.add_argument("--check", action="store_true", help="do not write; exit 1 if the block is stale")
    a = p.parse_args(argv)
    root = a.root.resolve()
    path = a.file or root / HANDOVER
    if not path.is_file():
        print(f"handover_refresh: {path} not found", file=sys.stderr)
        return 2
    text = path.read_text()
    if text.count(START) != 1 or text.count(END) != 1 or text.index(END) < text.index(START):
        print(f"handover_refresh: markers {START} / {END} missing or malformed in {path}; nothing written", file=sys.stderr)
        return 2
    if a.test_count:
        test_line = f"{a.test_count} (provided by the person refreshing, not run here)"
    elif a.skip_pytest:
        test_line = "not run in this refresh (pass --test-count to show a count)"
    else:
        test_line = run_pytest(root) + " (`uv run pytest -q`, run by this refresh)"
    if a.fetch_comments:
        _, note = fetch_comments(root)
    else:
        note = "not fetched in this refresh (run with --fetch-comments, GH_TOKEN and GW_GITHUB_REPO in the environment)"
    new = replace_block(text, render_block(root, test_line, note))
    if a.check:
        print("up to date" if new == text else "STALE: run scripts/handover_refresh.py")
        return 0 if new == text else 1
    if new != text:
        path.write_text(new)
    print(f"handover_refresh: {'wrote' if new != text else 'no change in'} {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
