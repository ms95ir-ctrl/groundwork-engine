"""Catalog lookups used by Engine.list_tools (/api/tools) and, for the vocabulary, scripts/derive_status.py.

Status: `status:` in catalog/<dept>/<tool>.yaml, parsed once per process. The vocabulary is
  live    a mode=live evidence line (docs/evidence/live-runs.jsonl and/or a local cost log) exists for this tool_id
  engine  tool code is discovered and a demo-mode (mock model) run reaches a terminal state or a human gate
  calc    only calc.py exists, or the demo run fails
  spec    only the spec exists
tests/test_derived_status.py keeps the YAML value equal to the derived one; the request path never derives.

Starred: the catalog is the single source. Canonical YAML key is `starred` (same name as the API field
and Tool.starred). If a file also has `star`, `starred` wins when both are present; otherwise `star` is
honoured. Tools with neither key (or no catalog file) keep the class attribute. When a catalog value
disagrees with the class attribute, the catalog wins.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
VOCABULARY = ("live", "engine", "calc", "spec")


@lru_cache(maxsize=None)
def _load(catalog_dir: str) -> dict[str, str]:
    out = {}
    for f in sorted(Path(catalog_dir).glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        if d.get("id") and d.get("status") in VOCABULARY:
            out[d["id"]] = d["status"]
    return out


def catalog_status(catalog_dir: Path | str = ROOT / "catalog") -> dict[str, str]:
    """{tool_id: status} from the catalog YAMLs; ids with no YAML or a value outside the vocabulary are absent."""
    return dict(_load(str(catalog_dir)))


@lru_cache(maxsize=None)
def _load_starred(catalog_dir: str) -> dict[str, bool]:
    out = {}
    for f in sorted(Path(catalog_dir).glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text()) or {}
        tid = d.get("id")
        if not tid:
            continue
        if "starred" in d:
            out[tid] = bool(d["starred"])
        elif "star" in d:
            out[tid] = bool(d["star"])
    return out


def catalog_starred(catalog_dir: Path | str = ROOT / "catalog") -> dict[str, bool]:
    """{tool_id: starred} from the catalog YAMLs. Canonical key is `starred`; `star` is a synonym if `starred` is absent.

    Ids with no YAML, or with neither key, are absent (list_tools falls back to the class attribute).
    """
    return dict(_load_starred(str(catalog_dir)))
