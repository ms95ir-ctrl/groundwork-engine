"""Print the departments x tools table from catalog/<dept>/<tool>.yaml (the README embeds this output).

    .venv/bin/python scripts/gen_tools_table.py

Columns come straight from each YAML (demo person names in signoff_by are dropped) (id, name, department, signoff_by, status, and star/starred for the flagship mark).
The last line names any spec in specs/<dept>/<tool>.md that has no catalog YAML (none today).
"""
from __future__ import annotations
import re

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load() -> list[dict]:
    rows = []
    for f in sorted((ROOT / "catalog").glob("*/*.yaml")):
        d = yaml.safe_load(f.read_text())
        rows.append({"id": d["id"], "name": d["name"], "department": d["department"],
                     "signoff_by": re.sub(r"\s*\(demo:[^)]*\)", "", " ".join(str(d["signoff_by"]).split())), "status": d["status"],
                     "star": bool(d.get("star", d.get("starred", False)))})
    return sorted(rows, key=lambda r: (r["department"], r["id"]))


def specs_without_yaml() -> list[str]:
    have = {f"{f.parent.name}/{f.stem}" for f in (ROOT / "catalog").glob("*/*.yaml")}
    return sorted(f"{f.parent.name}/{f.stem}" for f in (ROOT / "specs").glob("*/*.md")
                  if f"{f.parent.name}/{f.stem}" not in have)


def render() -> str:
    rows = load()
    esc = lambda s: str(s).replace("|", "\\|")
    out = ["| Department | Tool id | Name | Signed off by | Status |", "|---|---|---|---|---|"]
    for r in rows:
        name = esc(r["name"]) + (" ★" if r["star"] else "")
        out.append(f"| {r['department']} | `{r['id']}` | {name} | {esc(r['signoff_by'])} | {r['status']} |")
    depts = {r["department"] for r in rows}
    out.append("")
    out.append(f"{len(rows)} tools in {len(depts)} departments (★ = the department's flagship in its catalog entry).")
    missing = specs_without_yaml()
    out.append("Specs without a catalog YAML: " + (", ".join(missing) if missing else "none") + ".")
    return "\n".join(out)


if __name__ == "__main__":
    print(render())
