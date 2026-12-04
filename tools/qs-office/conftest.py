"""Shared fixtures: run qs-office tools through the real engine run loop with the LiteLLM mock (demo mode)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402


@pytest.fixture
def make_engine(tmp_path):
    def make():
        return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "cost.jsonl"))
    return make


@pytest.fixture
def run_tool(make_engine):
    """run_tool(tool_id, answer=None, input_=None) -> (engine, run_id, detail). Stops at sign-off when answer is None."""
    def go(tool_id, answer=None, input_=None):
        eng = make_engine()
        rid = eng.start(tool_id, input_ or {})
        eng.execute(rid)
        if answer is not None:
            eng.resume(rid, answer)
        return eng, rid, eng.detail(rid)
    return go


@pytest.fixture
def step_result():
    return lambda detail, step_id: next(s["result"] for s in detail["steps"] if s["step_id"] == step_id)
