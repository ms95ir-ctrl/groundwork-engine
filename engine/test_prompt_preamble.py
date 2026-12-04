"""prompt_loader_for prepends the prompts.md preamble (rules above the first '## ') to every section (B2 finding 1)."""
from engine.registry import ROOT, prompt_loader_for
from models.llm import CURRENT_TOOL, Llm, mock_text


def test_preamble_is_prepended_to_each_section(tmp_path):
    (tmp_path / "prompts.md").write_text("# Prompts: x.y\n\nHARD RULES here.\n\n## a\nDo A.\n\n## b\nDo B.\n")
    load = prompt_loader_for(tmp_path)
    assert load("a") == "HARD RULES here.\n\nDo A." and load("b") == "HARD RULES here.\n\nDo B."
    assert "# Prompts" not in load("a") and load("missing") is None


def test_no_preamble_keeps_the_section_only(tmp_path):
    (tmp_path / "prompts.md").write_text("## a\nDo A.\n")
    assert prompt_loader_for(tmp_path)("a") == "Do A."


def test_real_tool_preamble_reaches_the_llm_call_and_mock_text_is_unchanged(tmp_path):
    seen = []

    def comp(**kw):
        seen.append(kw["messages"][-1]["content"])
        from types import SimpleNamespace
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=kw["mock_response"]))], usage=None)
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", completion=comp)
    tok = CURRENT_TOOL.set("contracts.change-register")
    try:
        out = llm.complete("normalise", {"a": 1})
    finally:
        CURRENT_TOOL.reset(tok)
    assert out == mock_text("normalise", {"a": 1})
    assert "Hard rules for every prompt in this file" in seen[0] and "Quantities and units exactly as written" in seen[0]
    assert (ROOT / "tools" / "contracts" / "change-register" / "prompts.md").is_file()
