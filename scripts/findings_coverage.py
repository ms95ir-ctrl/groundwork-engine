#!/usr/bin/env python3
"""Findings coverage report: which checks each spec requires, and which each tool's code implements.

Run:  .venv/bin/python scripts/findings_coverage.py        (writes docs/reviews/findings-coverage.md)

EXTRACTION HEURISTIC (required items, per specs/<dept>/<tool>.md)
  1. Find the step table rows (lines starting with '|') whose first cell starts with 'Check'
     (the 'Check | Title | Result' header of a metrics table is skipped).
     Parenthetical asides are removed before splitting (they contain commas).
     Take the LAST cell (the Output column).
  2. From the 'Calculate in code' row take only the clauses that contain the word 'flag'.
  3. Split the text into items on ';', on sentence ends ('. ') and on ', ' / ' and ' / ' or '
     inside a clause; strip lead-ins ('A check log:', 'Flags:', 'Code flags', 'A check that').
  4. Drop meta items: those about what the agent/model/code does NOT do ('may not', 'does not',
     'must not', 'is forbidden', 'agent drafts', 'agent may', 'model does not'), and items shorter than 3 keywords.
  5. Keywords of an item = lower-case words of 4+ letters, minus a stop list, cut to a 5-letter stem.
  Required count = number of remaining items.

IMPLEMENTATION CHECK (tools/<dept>/<tool>/, 'whatever is present')
  Corpus A (emitted findings): all string literals inside Finding(...) calls in tool.py, plus the
  `findings:` rules of catalog/<dept>/<tool>.yaml.
  Corpus B (computed checks): identifiers and string literals in calc.py (function names, dict keys, flags).
  An item counts as implemented if >= 60% of its keyword stems occur in Corpus A, or >= 75% in Corpus B.
  A tool with no tool.py/calc.py counts 0 implemented.

KNOWN WEAKNESSES: keyword overlap, not understanding. False hits when a tool's words are generic
(e.g. 'quote', 'date'); false misses when the tool uses different words for the same check
(e.g. 'replay'); items that are really one sentence can be split in two. Numbers are a screening
aid for review, not a verdict.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/reviews/findings-coverage.md"
STOP = set("""that with from this have been will code agent check check each every versus source when then than
into also only must does not none their there which where what were they them other rows row items item
both same such these those over under after before about against between while without within data
result results output input inputs more most less some made make makes using used uses given gives
shown show shows still held kept keep list lists marked mark label labelled labeled stated state""".split())
META = ("may not", "does not", "do not", "must not", "is forbidden", "agent drafts", "agent may", "model does not",
        "not decide", "not pick", "not approve", "not adjust", "not change", "not waive", "not invent", "not substitute")
LEAD = re.compile(r"^(a check log|flags|code flags|a check that|a check|a confirmation that|identities that must hold|"
                  r"code marks|code|the agent|and|or)\s*[:,]?\s*", re.I)


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def clauses(text):
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\([^()]*\)", " ", text)          # drop parenthetical asides (they contain commas)
    for part in re.split(r";|\.\s+|\.$", text):
        for sub in re.split(r",\s+|\s+and\s+|\s+or\s+", part):
            sub = LEAD.sub("", sub.strip())
            if sub:
                yield sub


def stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def required_items(spec: Path):
    items = []
    for line in spec.read_text().splitlines():
        if not line.startswith("|"):
            continue
        c = cells(line)
        if len(c) < 4:
            continue
        first = c[0].lower()
        out = c[-1]
        if re.match(r"^\d*\.?\s*check\b", first) and "title" not in c[1].lower():
            src = out
        elif "calculate in code" in first:
            src = ". ".join(s for s in re.split(r"(?<=[^\d])[,;]\s+", out) if "flag" in s.lower())
        else:
            continue
        for cl in clauses(src):
            if any(m in cl.lower() for m in META):
                continue
            if len(stems(cl)) < 3:
                continue
            items.append(cl.strip(" .:"))
    seen, out = set(), []
    for i in items:
        if i.lower() not in seen:
            seen.add(i.lower()); out.append(i)
    return out


def finding_strings(py: Path):
    """String literals inside Finding(...) calls of a tool.py."""
    if not py.exists():
        return ""
    tree = ast.parse(py.read_text())
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "Finding":
            for sub in ast.walk(n):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    out.append(sub.value)
                elif isinstance(sub, ast.JoinedStr):
                    out += [v.value for v in sub.values if isinstance(v, ast.Constant)]
    return " ".join(out)


def calc_corpus(py: Path):
    if not py.exists():
        return ""
    text = py.read_text()
    idents = re.findall(r"[A-Za-z_][A-Za-z_0-9]*", text)
    words = " ".join(w.replace("_", " ") for w in idents)
    return words + " " + " ".join(re.findall(r'"([^"\n]{3,})"', text))


def yaml_rules(y: Path):
    if not y.exists():
        return ""
    d = yaml.safe_load(y.read_text()) or {}
    return " ".join(str(f.get("rule", "")) + " " + str(f.get("severity", "")) for f in d.get("findings", []) if isinstance(f, dict))


def main():
    specs = sorted(ROOT.glob("specs/*/*.md"))
    rows, details = [], []
    for sp in specs:
        dept, tool = sp.parent.name, sp.stem
        items = required_items(sp)
        tdir = ROOT / "tools" / dept / tool
        has = (tdir / "tool.py").exists() or (tdir / "calc.py").exists()
        A = stems(finding_strings(tdir / "tool.py") + " " + yaml_rules(ROOT / "catalog" / dept / f"{tool}.yaml")) if has else set()
        B = stems(calc_corpus(tdir / "calc.py")) if has else set()
        impl, miss = [], []
        for it in items:
            k = stems(it)
            ok = has and k and (len(k & A) / len(k) >= 0.6 or len(k & B) / len(k) >= 0.75)
            (impl if ok else miss).append(it)
        rows.append((dept, tool, len(items), len(impl), has, miss))
        details.append((dept, tool, impl))
    L = ["# Findings coverage",
         "",
         "> GENERATED FILE. Do not edit by hand. Regenerate with: `.venv/bin/python scripts/findings_coverage.py`",
         "",
         f"Specs found: {len(specs)} (expected 18). Tools with code: {sum(1 for r in rows if r[4])}.",
         "",
         "Heuristic (details in the script docstring): required items = the clauses of each spec's `Check` step output "
         "(plus the 'flag' clauses of `Calculate in code`), minus meta clauses about what the agent/model may not do. "
         "An item counts as implemented when >= 60% of its keyword stems appear in the strings of the tool's `Finding(...)` calls "
         "or catalog `findings:` rules, or >= 75% in identifiers/strings of `calc.py`. A tool without code counts 0. "
         "Keyword matching can give false hits and misses; use it as a review aid.",
         "",
         "| Dept | Tool | Required | Implemented | Missing items |",
         "|---|---|---:|---:|---|"]
    for dept, tool, n, i, has, miss in rows:
        m = "; ".join(x.replace("|", "/") for x in miss) if miss else "none"
        if not has:
            m = "(no code yet) " + m
        L.append(f"| {dept} | {tool} | {n} | {i} | {m} |")
    tot = sum(r[2] for r in rows); ti = sum(r[3] for r in rows)
    L += ["", f"Total required {tot}, implemented {ti}.", ""]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L))
    print(f"specs found: {len(specs)}; wrote {OUT.relative_to(ROOT)}; required {tot}, implemented {ti}")


if __name__ == "__main__":
    sys.exit(main())
