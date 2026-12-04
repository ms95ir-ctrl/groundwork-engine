"""The committed docs/tools.md is generated from catalog YAML and lists every tool."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_SPEC = importlib.util.spec_from_file_location("tool_docs", ROOT / "scripts" / "tool_docs.py")
tool_docs = importlib.util.module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(tool_docs)

EXPECTED_TOOL_COUNT = 18


def test_every_catalog_tool_appears_and_count_is_18():
    loaded = tool_docs.load_tools(ROOT)
    assert len(loaded) == EXPECTED_TOOL_COUNT
    text = tool_docs.generate(ROOT)
    assert text == tool_docs.generate(ROOT)  # deterministic
    ids = []
    for path, data in loaded:
        ident = data.get("id")
        assert ident, f"catalog YAML has no id: {path}"
        ids.append(ident)
        assert ident in text, f"{ident} missing from generated docs"
        name = data.get("name")
        if name:
            assert name in text, f"name {name!r} missing from generated docs"
    assert len(set(ids)) == EXPECTED_TOOL_COUNT
    assert f"{EXPECTED_TOOL_COUNT} tools in " in text


def test_committed_docs_tools_md_matches_generator():
    generated = tool_docs.generate(ROOT)
    committed = (ROOT / "docs" / "tools.md").read_text(encoding="utf-8")
    assert committed == generated
