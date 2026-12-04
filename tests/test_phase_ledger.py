"""scripts/phase_ledger.py maps each tracked ledger line to its cost-log phase, keeping known phases."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import phase_ledger as pl  # noqa: E402


def test_build_maps_by_key_and_keeps_known(tmp_path):
    led = tmp_path / "docs/evidence/live-runs.jsonl"
    led.parent.mkdir(parents=True)
    a = {"tool_id": "x.y", "mode": "live", "model": "m", "tokens": 5, "usd": 0.001, "ts": "T1"}
    b = {**a, "ts": "T2"}
    c = {**a, "ts": "T3"}
    led.write_text("".join(json.dumps(e) + "\n" for e in (a, b, c)))
    log = tmp_path / "c.jsonl"
    log.write_text(json.dumps({**a, "phase": "B1"}) + "\n" + json.dumps(b) + "\n")
    assert pl.main(["--root", str(tmp_path), "--cost-log", str(log)]) == 0
    got = [e["phase"] for e in map(json.loads, (tmp_path / pl.MAP).read_text().splitlines())]
    assert got == ["B1", "untagged", "unknown"]
    assert pl.main(["--root", str(tmp_path), "--cost-log", str(tmp_path / "none.jsonl")]) == 0   # no logs: kept
    assert [e["phase"] for e in map(json.loads, (tmp_path / pl.MAP).read_text().splitlines())] == got
    assert pl.is_b("B2") and not pl.is_b("A1") and not pl.is_b(None)
