#!/usr/bin/env python3
"""Changelog checks for docs/changelog/.

    python scripts/check_changelog.py                     # format check + today's-file warning
    python scripts/check_changelog.py --today 2026-12-05  # inject the date (tests, dry runs)
    GW_CHANGELOG_STRICT=1 python scripts/check_changelog.py   # the today check exits 1 instead of warning
    python scripts/check_changelog.py --fix [--dry-run] [--dedupe] [FILE ...]   # rewrite nonconforming lines

--fix rewrites `- ...`, `- [seat] ...`, `- HH:MM seat: ...` and untimed `- seat: ...` lines into
`HH:MM <seat>: ...`. A missing time is the Europe/Berlin author time of the commit that added the
line (git blame). The seat comes from the line, else the commit's seat branch (git name-rev
--refs=seat/*), else its subject prefix (SUBJECT_SEAT); the shared git author is never used. It
never drops, merges or reorders away a line: the line count is kept (plus a header if missing);
exact duplicates are reported and only removed with --dedupe; entries are stably sorted by time
only when needed and each moved line is reported. Unresolved lines stay unchanged and are listed,
exit 1 (also on unremoved duplicates). 2026-12-03.md is exempt unless named. Platform runs --fix
before every merge.

Format (always; exit 1 on a problem; tests/test_changelog_format.py runs the same function):
dated files are docs/changelog/YYYY-MM-DD.md (a real date). Files with a suffix such as
-STATUS or -MORNING are reports, not logs, and are skipped. Files listed in PRE_CONVENTION
predate the convention and are exempt from the line checks. Every other dated file starts
with the convention header (title, blank line, a line starting `Convention:`); after it,
every non-blank line is `HH:MM <seat>: ...`, times never go down, and no line repeats.
A header-only file is valid.

Today's file (the sprint window, owner brief 4 Dec): inside 2026-12-04..2026-12-06 the
Europe/Berlin date's file should exist; outside it, at least one dated file must exist.
Only today's file is ever expected: a file for a future day is never required, and none is
created ahead of time (owner request 5 Dec 05:15: the first seat working on a day creates that
day's file). A miss is a warning (exit 0) unless GW_CHANGELOG_STRICT=1 (exit 1). Pytest never depends on
the wall clock: tests inject the date.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TZ = "Europe/Berlin"
WINDOW = (dt.date(2026, 12, 4), dt.date(2026, 12, 6))
CONVENTION_FROM = dt.date(2026, 12, 4)
PRE_CONVENTION = {"2026-12-03.md"}  # multi-seat log before the convention: headings, code blocks, out-of-order times
NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})(-[A-Z][A-Z0-9-]*)?\.md$")
ENTRY = re.compile(r"^([01]\d|2[0-3]):[0-5]\d [A-Za-z][A-Za-z0-9 ._(),/-]*: \S")  # seat may carry a note: "Platform (B1 LIVE, brief rule 7):"


# ---- dates ---------------------------------------------------------------
def _last_sunday(year: int, month: int) -> dt.date:
    d = dt.date(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else dt.date(year, 12, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def _berlin_offset_fallback(now_utc: dt.datetime) -> dt.timedelta:
    """CET/CEST by the EU rule (summer time from the last Sunday of March to the last Sunday of October, 01:00 UTC)."""
    y = now_utc.year
    start = dt.datetime.combine(_last_sunday(y, 3), dt.time(1), dt.timezone.utc)
    end = dt.datetime.combine(_last_sunday(y, 10), dt.time(1), dt.timezone.utc)
    return dt.timedelta(hours=2 if start <= now_utc < end else 1)


def today_berlin(now: dt.datetime | None = None) -> dt.date:
    """Europe/Berlin calendar date for an aware datetime (default: now). Works without tz data."""
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    try:
        from zoneinfo import ZoneInfo
        return now.astimezone(ZoneInfo(TZ)).date()
    except Exception:  # no zoneinfo module or no tz database (ZoneInfoNotFoundError): EU rule by hand
        u = now.astimezone(dt.timezone.utc)
        return (u + _berlin_offset_fallback(u)).date()


# ---- files ---------------------------------------------------------------
def changelog_dir(root: Path) -> Path:
    return root / "docs" / "changelog"


def dated_files(root: Path) -> list[Path]:
    out = []
    for p in sorted(changelog_dir(root).glob("*.md")):
        m = NAME.match(p.name)
        if m and not m.group(2):
            out.append(p)
    return out


def is_header(lines: list[str], day: dt.date) -> bool:
    return (len(lines) >= 3 and lines[0].startswith(f"# Changelog {day.isoformat()}")
            and lines[1] == "" and lines[2].startswith("Convention:"))


def format_problems(root: Path = ROOT) -> list[str]:
    problems = []
    d = changelog_dir(root)
    if not d.is_dir():
        return [f"{d} is missing"]
    for p in sorted(d.glob("*.md")):
        m = NAME.match(p.name)
        if not m:
            problems.append(f"{p.name}: not YYYY-MM-DD.md (or YYYY-MM-DD-SUFFIX.md)")
            continue
        try:
            day = dt.date.fromisoformat(m.group(1))
        except ValueError:
            problems.append(f"{p.name}: {m.group(1)} is not a real date")
            continue
        if m.group(2) or p.name in PRE_CONVENTION:
            continue
        lines = p.read_text(encoding="utf-8").split("\n")
        body_from = 0
        if day >= CONVENTION_FROM:
            if not is_header(lines, day):
                problems.append(f"{p.name}: does not start with the convention header "
                                f"('# Changelog {day}', blank line, 'Convention: ...')")
                continue
            body_from = 3
        seen, last = set(), None
        for n, line in enumerate(lines[body_from:], start=body_from + 1):
            if not line.strip():
                continue
            if not ENTRY.match(line):
                problems.append(f"{p.name}:{n}: not `HH:MM <seat>: ...`: {line[:60]!r}")
                continue
            if last is not None and line[:5] < last:
                problems.append(f"{p.name}:{n}: time {line[:5]} is before the previous {last}")
            last = max(last or line[:5], line[:5])
            if line in seen:
                problems.append(f"{p.name}:{n}: duplicate line")
            seen.add(line)
    return problems


def today_check(root: Path = ROOT, today: dt.date | None = None) -> tuple[bool, str]:
    """Only `today`'s file is required (inside the window); a future day's file is never expected."""
    today = today or today_berlin()
    if WINDOW[0] <= today <= WINDOW[1]:
        p = changelog_dir(root) / f"{today.isoformat()}.md"
        rel = p.relative_to(root) if p.is_relative_to(root) else p
        if p.is_file():
            return True, f"ok: {rel} exists ({TZ} date {today})"
        return False, f"today's changelog missing: {rel} ({TZ} date {today}, inside the sprint window {WINDOW[0]}..{WINDOW[1]})"
    files = dated_files(root)
    if files:
        return True, f"ok: {len(files)} dated changelog file(s); {today} is outside the sprint window, so today's file is not required"
    return False, f"no dated changelog file in docs/changelog/ ({today} is outside the sprint window)"


# ---- --fix -----------------------------------------------------------------
# Seat mapping, in order (documented in SKILL.md and the module docstring):
#   1. the line itself: a `[seat]` bracket, or the `seat:` prefix (for an untimed `- seat: ...` the
#      prefix must be a known seat, KNOWN_SEATS, so ordinary text such as `- note: ...` is not taken
#      for a seat);
#   2. the branch of the commit that added the line: `git name-rev --refs=seat/*` on the blamed commit,
#      read as seat/<seat>/engine;
#   3. the commit subject prefix, SUBJECT_SEAT (`programme: ...`, `ui: ...` -> Studio, ...).
# The commit author is NOT used: every seat commits with the shared "Groundwork Platform" git identity,
# so author -> seat would label every line Platform. A line with no seat from 1-3 stays unchanged.
KNOWN_SEATS = {"platform": "Platform", "studio": "Studio", "programme": "programme", "info-search": "info-search",
               "quantities-cost": "quantities-cost", "change-claims": "change-claims", "procurement": "procurement",
               "site-reporting": "site-reporting", "consultant": "consultant", "integration": "integration", "ceo": "CEO"}
SUBJECT_SEAT = {"platform": "Platform", "integration": "Platform", "ui": "Studio", "studio": "Studio",
                "programme": "programme", "a3": "programme", "departments": "programme", "info-search": "info-search",
                "store": "quantities-cost", "chat": "quantities-cost", "quantities-cost": "quantities-cost",
                "change-claims": "change-claims", "procurement": "procurement", "site-reporting": "site-reporting"}
CONVENTION_LINE = "Convention: one file per calendar day in Europe/Berlin time (`docs/changelog/YYYY-MM-DD.md`; the file is created on the day, never ahead of time). Append-only: every seat adds lines at the end as `HH:MM <seat>: <what>` in Europe/Berlin time and never rewrites earlier lines (log a correction as a new line). The first seat working on a new day creates that day's file; no file is required for a future day. `tests/test_changelog_format.py` checks every dated file's format (date filename, this header, `HH:MM <seat>:` lines, times in order, no duplicates); `scripts/check_changelog.py` also warns when today's file (only today's) is missing during 4-6 Dec (exit 1 with `GW_CHANGELOG_STRICT=1`). Morning and freeze status reports go in separate `<date>-STATUS.md` files (brief 4 Dec, section 4)."
SEAT_TOKEN = r"[A-Za-z][A-Za-z0-9 ._(),/-]*?"
P_TIMED_BRACKET = re.compile(r"^(?:- )?((?:[01]\d|2[0-3]):[0-5]\d) \[(" + SEAT_TOKEN + r")\]:? (.*)$")
P_TIMED_DASH = re.compile(r"^- ((?:[01]\d|2[0-3]):[0-5]\d) (" + SEAT_TOKEN + r"): (.*)$")
P_BRACKET = re.compile(r"^- \[(" + SEAT_TOKEN + r")\]:? (.*)$")
P_SEAT = re.compile(r"^- ([A-Za-z][A-Za-z0-9-]*): (.*)$")
P_BARE = re.compile(r"^- (\S.*)$")


def to_berlin(t: dt.datetime) -> dt.datetime:
    """Europe/Berlin wall time for an aware datetime; EU rule by hand when tz data is missing."""
    try:
        from zoneinfo import ZoneInfo
        return t.astimezone(ZoneInfo(TZ))
    except Exception:
        u = t.astimezone(dt.timezone.utc)
        return (u + _berlin_offset_fallback(u)).replace(tzinfo=None)


def _git(root: Path, *args: str) -> str | None:
    import subprocess
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def blame_line(root: Path, path: Path, lineno: int) -> dict | None:
    """{sha, hhmm, subject} for the commit that added line `lineno` (1-based) of the working file."""
    out = _git(root, "blame", "--porcelain", "-L", f"{lineno},{lineno}", "--", str(path.relative_to(root)))
    if not out:
        return None
    lines = out.split("\n")
    sha = lines[0].split()[0]
    if set(sha) == {"0"}:
        return None  # not committed yet: no author time to take
    info = {"sha": sha}
    for l in lines[1:]:
        if l.startswith("author-time "):
            info["time"] = int(l.split()[1])
        elif l.startswith("summary "):
            info["subject"] = l[len("summary "):]
    if "time" not in info:
        return None
    info["hhmm"] = to_berlin(dt.datetime.fromtimestamp(info["time"], dt.timezone.utc)).strftime("%H:%M")
    return info


def seat_from_commit(root: Path, info: dict | None) -> tuple[str | None, str]:
    if not info:
        return None, "no commit"
    rev = (_git(root, "name-rev", "--name-only", "--refs=seat/*", info["sha"]) or "").strip()
    m = re.match(r"^(?:remotes/[^/]+/)?seat/([^/~^]+)/", rev)
    if m:
        return KNOWN_SEATS.get(m.group(1).lower(), m.group(1)), f"branch {rev}"
    subj = info.get("subject", "")
    m = re.match(r"^([A-Za-z0-9-]+)(?: \([^)]*\))?:", subj)
    if m and m.group(1).lower() in SUBJECT_SEAT:
        return SUBJECT_SEAT[m.group(1).lower()], f"subject prefix {m.group(1)}:"
    return None, "no seat branch or known subject prefix"


def _resolve(root: Path, path: Path, lineno: int, line: str) -> tuple[str | None, str]:
    """(fixed line or None, how). None = leave unchanged and list as unresolved."""
    m = P_TIMED_BRACKET.match(line)
    if m:
        return f"{m.group(1)} {m.group(2)}: {m.group(3)}", "time and [seat] from the line"
    m = P_TIMED_DASH.match(line)
    if m:
        return f"{m.group(1)} {m.group(2)}: {m.group(3)}", "dropped the '- ' bullet"
    m = P_BRACKET.match(line)
    if m:
        info = blame_line(root, path, lineno)
        if not info:
            return None, "untimed, and no committed author time for it"
        return f"{info['hhmm']} {m.group(1)}: {m.group(2)}", f"time from commit {info['sha'][:7]}, [seat] from the line"
    m = P_SEAT.match(line)
    if m and m.group(1).lower() in KNOWN_SEATS:
        info = blame_line(root, path, lineno)
        if not info:
            return None, "untimed, and no committed author time for it"
        return f"{info['hhmm']} {m.group(1)}: {m.group(2)}", f"time from commit {info['sha'][:7]}, seat from the prefix"
    m = P_BARE.match(line)
    if m:
        info = blame_line(root, path, lineno)
        if not info:
            return None, "untimed, and no committed author time for it"
        seat, how = seat_from_commit(root, info)
        if not seat:
            return None, f"no seat ({how})"
        return f"{info['hhmm']} {seat}: {m.group(1)}", f"time from commit {info['sha'][:7]}, seat from {how}"
    return None, "not a bullet or entry line this fixer knows"


def fix_text(root: Path, path: Path, dedupe: bool = False) -> dict:
    """Fixed text plus a report. Never drops, merges or loses a line: every input line is in the output
    (possibly rewritten), entries move only when time order needs it, a header is added if missing, and
    exact duplicates are reported (removed only with dedupe=True)."""
    day = dt.date.fromisoformat(NAME.match(path.name).group(1))
    lines = path.read_text(encoding="utf-8").split("\n")
    trailing = bool(lines) and lines[-1] == ""
    if trailing:
        lines = lines[:-1]
    rep = {"changed": [], "unresolved": [], "duplicates": [], "moved": [], "header_added": False, "removed": []}
    head: list[str] = []
    body_start = 0
    if day >= CONVENTION_FROM and path.name not in PRE_CONVENTION:
        if is_header(lines, day):
            head, body_start = lines[:3], 3
        else:
            head = [f"# Changelog {day.isoformat()} (Europe/Berlin)", "", CONVENTION_LINE, ""]
            rep["header_added"] = True
    body = []  # (orig lineno, text, is_entry)
    for n, line in enumerate(lines[body_start:], start=body_start + 1):
        if not line.strip() or ENTRY.match(line):
            body.append((n, line, bool(line.strip())))
            continue
        fixed, how = _resolve(root, path, n, line)
        if fixed is None or not ENTRY.match(fixed):
            rep["unresolved"].append((n, line, how))
            body.append((n, line, False))
        else:
            rep["changed"].append((n, line, fixed, how))
            body.append((n, fixed, True))
    seen: dict[str, int] = {}
    keep = []
    for item in body:
        n, text, is_entry = item
        if is_entry and text in seen:
            rep["duplicates"].append((n, seen[text], text))
            if dedupe:
                rep["removed"].append((n, text))
                continue
        elif is_entry:
            seen[text] = n
        keep.append(item)
    # Stable time sort only if needed: entries are permuted among their own slots; other lines stay put.
    slots = [i for i, it in enumerate(keep) if it[2]]
    entries = [keep[i] for i in slots]
    times = [e[1][:5] for e in entries]
    if any(b < a for a, b in zip(times, times[1:])):
        ordered = sorted(entries, key=lambda e: e[1][:5])
        for pos, e in enumerate(ordered):
            if entries[pos] is not e:
                rep["moved"].append((e[0], e[1]))
        for slot, e in zip(slots, ordered):
            keep[slot] = e
    out = head + [t for _, t, _ in keep]
    rep["text"] = "\n".join(out) + ("\n" if trailing else "")
    rep["in_lines"], rep["out_lines"] = len(lines), len(out)
    if len(out) != len(lines) + (len(head) if rep["header_added"] else 0) - len(rep["removed"]):
        raise AssertionError("--fix would lose a line")  # hard rule; never written
    return rep


def fix_targets(root: Path, names: list[str]) -> list[Path]:
    if names:
        return [p if p.is_absolute() else changelog_dir(root) / p.name for p in map(Path, names)]
    return [p for p in dated_files(root)
            if p.name not in PRE_CONVENTION and dt.date.fromisoformat(NAME.match(p.name).group(1)) >= CONVENTION_FROM]


def run_fix(root: Path, names: list[str], dry_run: bool, dedupe: bool, out=None) -> int:
    import difflib
    out = out or sys.stdout
    rc = 0
    for path in fix_targets(root, names):
        m = NAME.match(path.name)
        if not path.is_file() or not m or m.group(2):
            print(f"{path.name}: not a dated changelog file, skipped", file=out)
            continue
        rep = fix_text(root, path, dedupe)
        old = path.read_text(encoding="utf-8")
        rel = path.relative_to(root) if path.is_relative_to(root) else path
        if rep["header_added"]:
            print(f"{rel}: convention header added at the top", file=out)
        for n, _a, b, how in rep["changed"]:
            print(f"{rel}:{n}: fixed ({how}): {b[:90]}", file=out)
        for n, text in rep["moved"]:
            print(f"{rel}:{n}: moved for time order: {text[:90]}", file=out)
        for n, first, text in rep["duplicates"]:
            verb = "removed (--dedupe)" if dedupe else "reported, kept (use --dedupe to remove)"
            print(f"{rel}:{n}: exact duplicate of line {first}, {verb}: {text[:70]}", file=out)
        for n, text, why in rep["unresolved"]:
            print(f"{rel}:{n}: UNRESOLVED, left unchanged ({why}): {text[:90]}", file=out)
        if rep["unresolved"] or (rep["duplicates"] and not dedupe):
            rc = 1
        if dry_run:
            out.writelines(difflib.unified_diff(old.splitlines(True), rep["text"].splitlines(True), f"a/{rel}", f"b/{rel}"))
        elif rep["text"] != old:
            path.write_text(rep["text"], encoding="utf-8")
        print(f"{rel}: lines in {rep['in_lines']}, out {rep['out_lines']}{' (dry run, not written)' if dry_run else ''}", file=out)
    return rc



def main(argv=None, env=None) -> int:
    env = os.environ if env is None else env
    ap = argparse.ArgumentParser(description="Changelog format and today's-file check")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD; default: the Europe/Berlin date now")
    ap.add_argument("--fix", action="store_true", help="rewrite nonconforming entry lines into `HH:MM <seat>: ...`")
    ap.add_argument("--dry-run", action="store_true", help="with --fix: print a diff, write nothing")
    ap.add_argument("--dedupe", action="store_true", help="with --fix: remove exact duplicate entry lines (default: report)")
    ap.add_argument("files", nargs="*", help="with --fix: changelog files (default: every dated file from 2026-12-04; "
                                             "the pre-convention 2026-12-03.md only when named)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    if a.fix:
        return run_fix(root, a.files, a.dry_run, a.dedupe)
    rc = 0
    probs = format_problems(root)
    for pr in probs:
        print(f"FORMAT: {pr}", file=sys.stderr)
    if probs:
        rc = 1
    ok, msg = today_check(root, dt.date.fromisoformat(a.today) if a.today else None)
    strict = env.get("GW_CHANGELOG_STRICT") == "1"
    if ok:
        print(msg)
    elif strict:
        print(f"ERROR: {msg}", file=sys.stderr)
        rc = 1
    else:
        print(f"WARNING: {msg} (set GW_CHANGELOG_STRICT=1 to fail)", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
