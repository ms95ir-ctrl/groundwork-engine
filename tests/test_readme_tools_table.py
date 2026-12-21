"""The tools table in README.md is exactly what scripts/gen_tools_table.py prints."""
import re
from pathlib import Path

from scripts import gen_tools_table

ROOT = Path(__file__).resolve().parent.parent


def test_readme_table_matches_generator():
    text = (ROOT / "README.md").read_text()
    m = re.search(r"<!-- tools-table:start -->\n(.*?)\n<!-- tools-table:end -->", text, re.S)
    assert m, "marker comments missing in README.md"
    assert m.group(1).strip() == gen_tools_table.render().strip(), \
        "README tools table is stale: run .venv/bin/python scripts/gen_tools_table.py and paste between the markers"


def test_credit_line_exact():
    assert "\nEngine architecture based on Peon by Salto7.\n" in (ROOT / "README.md").read_text()


def test_generator_counts_every_catalog_file():
    assert len(gen_tools_table.load()) == len(list((ROOT / "catalog").glob("*/*.yaml")))
