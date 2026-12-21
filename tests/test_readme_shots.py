"""Every docs/shots (or ui/docs/shots) path referenced in root README.md and SKILL.md exists in the tree."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = (ROOT / "README.md", ROOT / "SKILL.md")
# Explicit docs/shots/... file or directory mentions (with or without a trailing slash).
EXPLICIT = re.compile(r"(?<![\w/])(?:ui/)?docs/shots(?:/[\w.-]+)*")
# Backticked or markdown-embedded image filenames, with or without a docs/shots/ prefix.
IMAGE = re.compile(
    r"(?:`|!\[[^\]]*\]\()((?:(?:ui/)?docs/shots/)?[\w./-]+\.(?:png|jpe?g|gif|webp|svg))"
)


def test_docs_shots_paths_referenced_in_readme_and_skill_exist():
    missing: list[str] = []
    seen: list[str] = []
    for doc in DOCS:
        text = doc.read_text()
        for m in EXPLICIT.finditer(text):
            rel = m.group(0).rstrip("/")
            seen.append(rel)
            if not (ROOT / rel).exists():
                missing.append(f"{doc.name}: {rel}")
        for m in IMAGE.finditer(text):
            rel = m.group(1)
            if rel.startswith(("docs/shots/", "ui/docs/shots/")):
                path = ROOT / rel
            else:
                name = Path(rel).name
                desktop = ROOT / "docs" / "shots" / name
                mobile = ROOT / "docs" / "shots" / "390" / name
                seen.append(rel)
                if desktop.is_file() or mobile.is_file():
                    continue
                path = desktop
            seen.append(rel)
            if not path.exists():
                missing.append(f"{doc.name}: {rel}")
    assert not missing, "missing shot path(s): " + "; ".join(missing)
    assert any(s.endswith("docs/shots") or "docs/shots/" in s for s in seen)
