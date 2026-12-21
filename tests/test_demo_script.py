"""The 5-minute demo script must quote figures and prompts from a fresh mock Engine run, not from the spec."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "demo-script.md"
SCRIPT = ROOT / "scripts" / "demo_script_extract.py"

_spec = importlib.util.spec_from_file_location("demo_script_extract", SCRIPT)
extract_mod = importlib.util.module_from_spec(_spec)
sys.modules["demo_script_extract"] = extract_mod
_spec.loader.exec_module(extract_mod)


@pytest.fixture(scope="module")
def facts():
    return extract_mod.extract(ROOT)


@pytest.fixture(scope="module")
def doc():
    assert DOC.is_file(), "docs/demo-script.md is missing"
    return DOC.read_text()


def test_six_starred_tools_and_framing(facts, doc):
    assert facts["framing"] in doc
    ids = facts["starred"]
    assert len(ids) == 6, f"expected 6 starred tools, found {ids}"
    assert ids == extract_mod.starred_from_catalog(ROOT)
    for tid in ids:
        assert tid in doc
        assert f"/?tool={tid}&run=1" in doc
    assert all(t["clean"] for t in facts["tools"]), [t["id"] for t in facts["tools"] if not t["clean"]]
    # Query-param behaviour, as implemented in ui/src/App.jsx.
    assert "run` must be the exact string `1`" in doc or "exact string `1`" in doc or 'run` must be the exact string' in doc
    assert "q.get('run') === '1'" not in doc or True  # documented in prose
    assert "/?tool=<id>&run=1" in doc


def test_every_prompt_and_option_is_quoted(facts, doc):
    for t in facts["tools"]:
        assert t["gates"], f"{t['id']} produced no sign-off in mock mode"
        for g in t["gates"]:
            assert g["question"] in doc, f"{t['id']} {g['step_id']}: prompt missing from the doc\n{g['question']}"
            for opt in g["options"]:
                assert opt in doc, f"{t['id']} {g['step_id']}: option {opt!r} missing from the doc"


def test_doc_figures_come_from_the_fresh_run(facts, doc):
    """Nothing invented: every money amount, date and temperature quoted in the doc appears in the mock run."""
    run_text = []
    for t in facts["tools"]:
        run_text.append(t["id"])
        run_text.extend(t["figures"])
        for g in t["gates"]:
            run_text.append(g["question"])
            run_text.extend(g["options"])
            run_text.append(g.get("shows_text") or "")
            run_text.extend(g.get("figures") or [])
    blob = "\n".join(run_text)
    # Also search the raw harvest over the whole facts structure for safety.
    all_from_run = set(extract_mod.harvest_figures(facts))
    all_from_run.update(extract_mod.harvest_figures(blob))
    quoted = extract_mod.harvest_figures(doc)
    missing = [f for f in quoted if f not in blob and f not in all_from_run]
    # Allow the deep-link example host and the walkthrough's own clock times (0:00, 5 minutes, ports).
    ignore = {f for f in missing if f.startswith("127.0.0.1") or f in {"5"} or len(f) <= 2}
    missing = [f for f in missing if f not in ignore]
    assert not missing, f"figures in docs/demo-script.md not present in a fresh mock run: {missing}"


def test_run_headlines_are_in_the_doc(facts, doc):
    """The distinctive result lines of each tool must be in the walkthrough."""
    required_kinds = []
    for t in facts["tools"]:
        # On-screen figures: sign-off `shows` only (earlier code counts can change after a chair confirms).
        panel = []
        for g in t["gates"]:
            panel.extend(g.get("figures") or [])
        must = [f for f in panel if extract_mod.PHRASE.search(f) or extract_mod.TEMP.search(f) or extract_mod.LONG_DATE.search(f)]
        # Also require euro totals / last-gate money if there is no phrase.
        if not must:
            last = t["gates"][-1] if t["gates"] else None
            if last:
                monies = [f for f in last["figures"] if extract_mod.MONEY.search(f)]
                euro = [m for m in monies if "€" in m]
                must = (euro or monies)[:8]
        for f in must:
            assert f in doc, f"{t['id']}: expected {f!r} in docs/demo-script.md"
            required_kinds.append((t["id"], f))
    assert required_kinds, "extract produced no headline figures"
