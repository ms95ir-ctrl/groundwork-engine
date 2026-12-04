"""Demo-mode run of every catalogued tool through the real engine runner (no API key).

For each catalog/<dept>/<tool>.yaml: start the tool with empty input (fixtures are the
tool's own concern), run until the first human gate, then answer with the FIRST sign-off
option at every subsequent gate, until a terminal status.

A tool whose code is not merged or not importable is skipped, not failed.

Runner used (engine/runner.py, engine/contract.py):
  Engine(Store(...), Llm(mode="mock", cost_log=...))
  eng.start(tool_id) -> run_id
  eng.execute(run_id)  # runs to the next SignOff or the end
  eng.resume(run_id, first_option)  # outcomes come from SignOff.outcomes / DEFAULT_OUTCOMES,
                                   # never from the option name alone
Terminal statuses accepted: done, ended, rejected.
A 'failed' status is a test failure (the tool raised). 'rerun' is capped to avoid a loop.

The engine does not define a catalog YAML schema; the parse test requires the keys the brief
(section 3 item 5 / engine.md) names: id, name, department, signoff_by, inputs, outputs, steps, status, spec.
"""
from __future__ import annotations

import pathlib

import pytest
import yaml

from engine.contract import Tool
from engine.registry import discover
from engine.runner import Engine, RunError
from engine.store import Store
from models.llm import Llm

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOGS = sorted(ROOT.glob("catalog/*/*.yaml"))
TERMINAL = {"done", "ended", "rejected"}
# Brief section 3 / engine.md: no formal schema lives in the engine; these are the named fields.
REQUIRED_KEYS = ("id", "name", "department", "signoff_by", "inputs", "outputs", "steps", "status", "spec")
MAX_GATES = 20

# Filled by the parametrized test so the report can list tools that ended on the first option.
ENDED_EARLY: dict[str, str] = {}


def _catalogs():
    if not CATALOGS:
        pytest.fail("no catalog/<dept>/<tool>.yaml files found")
    return CATALOGS


def _yaml(path: pathlib.Path) -> dict:
    return yaml.safe_load(path.read_text()) or {}


@pytest.fixture
def discovered():
    try:
        return discover()
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"engine.registry.discover() raised: {e}")


@pytest.mark.parametrize("catalog", _catalogs(), ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_catalog_yaml_parses(catalog):
    data = yaml.safe_load(catalog.read_text())
    assert isinstance(data, dict) and data, f"{catalog} is not a non-empty mapping"
    missing = [k for k in REQUIRED_KEYS if k not in data]
    assert not missing, f"{catalog} missing required keys: {missing}"
    assert isinstance(data["id"], str) and data["id"]
    assert isinstance(data["steps"], list) and data["steps"]


@pytest.mark.parametrize("catalog", _catalogs(), ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_tool_runs_to_terminal_in_mock_mode(catalog, discovered, tmp_path):
    data = _yaml(catalog)
    tool_id = data.get("id")
    if not tool_id:
        pytest.skip(f"{catalog.relative_to(ROOT)} has no id; cannot start a run")
    tool_py = ROOT / "tools" / catalog.parent.name / catalog.stem / "tool.py"
    if not tool_py.exists():
        pytest.skip(f"no {tool_py.relative_to(ROOT)} (code not merged yet)")
    if tool_id not in discovered:
        # file exists but discover() did not load a Tool with this id
        pytest.skip(f"{tool_id} is not importable / not in engine.registry.discover() "
                    f"(discover currently has: {sorted(discovered)})")
    cls = discovered[tool_id]
    if not issubclass(cls, Tool):
        pytest.skip(f"{tool_id} loaded but is not a Tool subclass")

    llm = Llm(mode="mock", cost_log=tmp_path / "cost.jsonl")
    eng = Engine(Store(tmp_path / "engine.db"), llm)
    try:
        rid = eng.start(tool_id, {})
        run = eng.execute(rid)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{tool_id} raised before the first gate: {type(e).__name__}: {e}")

    choices: list[tuple[str, str]] = []
    gates = 0
    while run["status"] == "waiting":
        gates += 1
        if gates > MAX_GATES:
            pytest.fail(f"{tool_id} still waiting after {MAX_GATES} sign-off answers (possible rerun loop). "
                        f"choices so far: {choices}")
        detail = eng.detail(rid)
        so = next((s for s in detail["signoffs"] if s.get("answer") is None), None)
        if so is None:
            pytest.fail(f"{tool_id} status is waiting but no unanswered sign-off is stored")
        options = so["options"]
        if not options:
            pytest.fail(f"{tool_id} sign-off {so['step_id']} has no options")
        first = options[0]
        outcome = (so.get("outcomes") or {}).get(first, "continue")
        choices.append((so["step_id"], first))
        try:
            run = eng.resume(rid, first)
        except (RunError, Exception) as e:  # noqa: BLE001
            pytest.fail(f"{tool_id} raised on resume({first!r}) at {so['step_id']}: {type(e).__name__}: {e}")

    if run["status"] == "failed":
        last = eng.detail(rid)["steps"][-1] if eng.detail(rid)["steps"] else {}
        pytest.fail(f"{tool_id} ended in failed; last step={last.get('step_id')} result={last.get('result')}")

    assert run["status"] in TERMINAL, (
        f"{tool_id} ended in non-terminal status {run['status']!r}; choices={choices}")
    assert llm.total_cost() == 0.0, f"{tool_id} cost was {llm.total_cost()}, expected 0"

    if run["status"] in {"ended", "rejected"} or (len(choices) == 1 and run["status"] in TERMINAL):
        # ended/rejected, or a single-gate run that finished because the first option stopped it
        # (also records single-gate tools that continued and then finished with no further gates,
        #  only when the first option's outcome was not continue — see outcome captured above).
        last_step, last_opt = choices[-1] if choices else ("?", "?")
        # Record only when the first option of the first gate (or the stopping option) ended the run.
        if run["status"] in {"ended", "rejected"}:
            ENDED_EARLY[tool_id] = f"{run['status']} at {last_step} with first option {last_opt!r}"
        elif len(choices) == 1:
            # one gate and done: first option continued, then no later human step — not "ended early"
            pass
