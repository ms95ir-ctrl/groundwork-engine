"""Every catalog YAML's `status` equals what scripts/derive_status.py derives from evidence."""
import json
from pathlib import Path

import pytest
import yaml

from scripts import derive_status

ROWS = derive_status.derive()
ALLOWED_LIVE_FIELDS = {"tool_id", "mode", "model", "tokens", "usd", "ts"}


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["id"])
def test_status_matches_evidence(row):
    assert yaml.safe_load(row["file"].read_text())["status"] == row["status"], \
        f"{row['file']}: run scripts/derive_status.py --write ({row['evidence']})"


def test_vocabulary_and_count():
    assert {r["status"] for r in ROWS} <= set(derive_status.VOCABULARY)
    assert len(ROWS) == len(list((derive_status.ROOT / "catalog").glob("*/*.yaml")))


def test_live_ids_only_mode_live_and_catalog_tool(tmp_path):
    p = tmp_path / "log.jsonl"
    catalog = {"planner.programme-quality-check", "buyer.quote-levelling"}
    lines = [
        {"tool_id": "planner.programme-quality-check", "mode": "live"},
        {"tool_id": "planner.programme-quality-check", "mode": "mock"},
        {"tool_id": "not.a.tool", "mode": "live"},
        {"tool_id": "coordinator", "mode": "live"},             # crew routing calls never make a tool live
        {"tool_id": "buyer.quote-levelling", "mode": "LIVE"},
        {"mode": "live"},
        {"tool_id": "buyer.quote-levelling", "mode": "engine"},
    ]
    text = "\n".join(json.dumps(x) for x in lines) + "\n{not json\n"
    p.write_text(text)
    assert derive_status.live_ids_from([p], catalog) == {"planner.programme-quality-check"}


def test_no_evidence_means_not_live(tmp_path):
    catalog = {"planner.programme-quality-check"}
    assert derive_status.live_ids_from([], catalog) == set()
    assert derive_status.live_ids_from([tmp_path / "missing.jsonl"], catalog) == set()
    p = tmp_path / "empty.jsonl"
    p.write_text("")
    assert derive_status.live_ids_from([p], catalog) == set()


def test_tracked_live_runs_shape_and_counts():
    p = derive_status.TRACKED_LIVE_RUNS
    assert p.is_file(), "docs/evidence/live-runs.jsonl must be tracked evidence"
    catalog = derive_status.catalog_tool_ids()
    n = 0
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        assert set(d) == ALLOWED_LIVE_FIELDS, f"unexpected fields: {sorted(set(d) - ALLOWED_LIVE_FIELDS)}"
        assert d["mode"] == "live"
        # a catalogued tool, or the crew's routing calls (A1), which happen before any tool is chosen
        assert d["tool_id"] in catalog or d["tool_id"] == "coordinator", d["tool_id"]
        assert isinstance(d["tokens"], int)
        assert isinstance(d["usd"], (int, float))
        n += 1
    assert n >= 1
    ids = derive_status.live_ids_from([p], catalog)
    assert "planner.programme-quality-check" in ids
    # a tool is live only with an evidence line
    assert derive_status.live_ids_from([p], catalog) <= catalog
