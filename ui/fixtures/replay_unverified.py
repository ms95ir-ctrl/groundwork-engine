"""Replay the recorded B1 live drafts of contracts.change-register through the REAL engine, with no model call.

Run 90fc275869dd (docs/evidence/live/contracts.change-register.md) stayed unverified: the live model wrote the
number word 'six' as the digit 6. This server swaps only the model: a ReplayLlm hands back the recorded drafts
(gather, normalise, normalise = the retry, study, narrative), in order, from that evidence file. Everything else is
the real engine: runner, figure_guard, findings, SSE, sign-off, API routes. No key, no network, no cost.

Usage (from the repo root):  uv run python ui/fixtures/replay_unverified.py --port 8010 [--data /tmp/gw-replay]
Then start the run from the UI (/?tool=contracts.change-register&run=1) or POST /api/runs {"tool_id": "contracts.change-register"}.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from api.app import create_app  # noqa: E402
from engine.runner import Engine  # noqa: E402
from engine.store import Store  # noqa: E402
from models.llm import Llm  # noqa: E402

EVIDENCE = ROOT / "docs/evidence/live/contracts.change-register.md"


_HEAD = re.compile(r"^## \d+\. prompt `([\w-]+)`", re.M)
# Any code fence of 3+ backticks with an optional language. The file uses a 4-backtick ````text fence around a
# ```json draft (sections 1-4) and a plain 3-backtick ```text fence (section 5, narrative); the closing fence must
# be the same length as the opening one, so a draft's own inner ```json fence stays part of the draft.
_FENCE = re.compile(r"^(`{3,})[\w-]*[ \t]*\n(.*?)\n\1[ \t]*$", re.S | re.M)


def recorded_drafts(path: Path = EVIDENCE) -> list[tuple[str, str]]:
    """[(prompt_name, draft_text)] in call order: for each '## N. prompt `name`' section, the first code fence."""
    text = path.read_text()
    heads = list(_HEAD.finditer(text))
    out = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        f = _FENCE.search(text, h.end(), end)
        if f:
            out.append((h.group(1), f.group(2)))
        else:
            print(f"WARNING: no fenced draft under prompt `{h.group(1)}` in {path.name}; it will use synthetic placeholder wording")
    if not out:
        raise SystemExit(f"no recorded drafts found in {path}")
    return out


class ReplayLlm(Llm):
    """Mock-mode Llm whose answers are the recorded live drafts. Never calls a model."""

    def __init__(self, drafts: list[tuple[str, str]], **kw):
        super().__init__(mode="mock", **kw)
        self._all = list(drafts)
        self._drafts = list(drafts)
        self.calls: list[str] = []

    def complete(self, prompt_name, data, department="", system=None):
        self.calls.append(prompt_name)
        for i, (name, draft) in enumerate(self._drafts):
            if name == prompt_name:
                self._drafts.pop(i)
                if not self._drafts:  # one full pass done: the next run replays the recording again
                    self._drafts = list(self._all)
                return draft
        # Anything not recorded falls back to the engine's mock wording. That is synthetic placeholder wording, not a recording.
        print(f"replay: no recorded draft left for `{prompt_name}`; using synthetic placeholder wording", flush=True)
        return super().complete(prompt_name, data, department, system)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--data", default=None, help="data dir (default: a fresh temp dir)")
    a = ap.parse_args()
    data = Path(a.data or tempfile.mkdtemp(prefix="gw-replay-"))
    data.mkdir(parents=True, exist_ok=True)
    drafts = recorded_drafts()
    print("replaying", [n for n, _ in drafts], "from", EVIDENCE.relative_to(ROOT), "| data", data)
    engine = Engine(Store(str(data / "engine.db")), ReplayLlm(drafts, cost_log=data / "cost-log.jsonl"))
    import uvicorn
    uvicorn.run(create_app(engine), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
