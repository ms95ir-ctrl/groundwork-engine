"""scripts/check_live_evidence.py on synthetic fixtures (never the real ledger, which changes with each live run)."""
import importlib.util
import json

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("check_live_evidence", ROOT / "scripts/check_live_evidence.py")
cle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cle)

TOOLS = ["alpha.one", "alpha.two", "beta.three"]


def _fixture(root: Path, lines: list[dict], drafts: dict[str, str]):
    for t in TOOLS:
        d, s = t.split(".")
        (root / "catalog" / d).mkdir(parents=True, exist_ok=True)
        (root / "catalog" / d / f"{s}.yaml").write_text(f"id: {t}\nname: x\n")
    ev = root / "docs/evidence/live"
    ev.mkdir(parents=True)
    (root / "docs/evidence/live-runs.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lines))
    (ev / "README.md").write_text("# index, no verdict here\n")
    for t, body in drafts.items():
        (ev / f"{t}.md").write_text(body)


def _line(t, usd, **kw):
    return {"tool_id": t, "mode": "live", "model": "m", "tokens": 10, "usd": usd, "ts": "2026-12-04T23:00:00", **kw}


def _run(root, capsys, total):
    rc = cle.main(["--root", str(root), "--expect-usd", str(total), "--tools", "3"])
    return rc, capsys.readouterr().out


def test_passing_evidence(tmp_path, capsys):
    lines = [_line("alpha.one", 0.1), _line("alpha.two", 0.2), _line("beta.three", 0.3), _line("coordinator", 0.4)]
    drafts = {"alpha.one": "- unsupported_figures: none\n", "alpha.two": "x\n- unsupported_figures: [6]\n",
              "beta.three": "- unsupported_figures: none\n"}
    _fixture(tmp_path, lines, drafts)
    rc, out = _run(tmp_path, capsys, 1.0)
    assert rc == 0, out
    assert out.count("PASS  ") == 5 and "0 FAIL" in out
    assert "not in catalog: ['coordinator'] (coordinator: lines [4]" in out
    assert "with findings: ['alpha.two=[6]']" in out


def test_failing_evidence_names_every_gap(tmp_path, capsys):
    lines = [_line("alpha.one", 0.1), _line("alpha.two", 2.5),                       # over the cap
             {"tool_id": "alpha.one", "mode": "live", "usd": 0.1},                   # missing model, tokens, ts
             _line("beta.three", 0.2, mode="mock")]                                  # beta.three has no LIVE line
    drafts = {"alpha.one": "- unsupported_figures: none\n", "alpha.two": "no verdict\n"}   # beta.three draft missing
    _fixture(tmp_path, lines, drafts)
    rc, out = _run(tmp_path, capsys, 9.9)
    assert rc == 1
    assert "FAIL  1 coverage" in out and "without a live ledger line: ['beta.three']" in out
    assert "without docs/evidence/live/<id>.md: ['beta.three']" in out
    assert "FAIL  2 total usd + fields" in out and "line 3 (alpha.one): missing ['model', 'tokens', 'ts']" in out
    assert "sum(all)=2.9000000000000004 sum(live)=2.7" in out or "sum(all)=2.9 sum(live)=2.7" in out
    assert "FAIL  3 live usd <= cap" in out and "line 2 (alpha.two): usd 2.5" in out
    assert "FAIL  4 figure verdict" in out and "lacking: ['alpha.two.md']" in out
    assert "FAIL  5 distinct live tool ids" in out


def test_total_tolerance_and_rounding_note(tmp_path, capsys):
    lines = [_line("alpha.one", 0.0253779), _line("alpha.two", 0.0), _line("beta.three", 0.0)]
    drafts = {t: "- unsupported_figures: none\n" for t in TOOLS}
    _fixture(tmp_path, lines, drafts)
    rc, out = _run(tmp_path, capsys, 0.025378)
    assert rc == 1 and "FAIL  2" in out and "rounded to 6 dp matches" in out
    assert cle.main(["--root", str(tmp_path), "--expect-usd", "0.0253779", "--tools", "3"]) == 0


def test_b_coverage_counts_only_b_phase_lines_and_notes_are_not_drafts(tmp_path, capsys):
    lines = [_line("alpha.one", 0.1), _line("alpha.two", 0.2), _line("beta.three", 0.3, ts="2026-12-04T23:00:09")]
    drafts = {t: "- unsupported_figures: none\n" for t in TOOLS}
    _fixture(tmp_path, lines, drafts)
    (tmp_path / "docs/evidence/live/figure-verdicts.md").write_text("hand-kept table, no marker\n")
    rc, out = _run(tmp_path, capsys, 0.6)
    assert rc == 0 and "counted lines: all live lines (no phase map)" in out    # no map: unchanged behaviour
    pm = [{"ts": l["ts"], "tool_id": l["tool_id"], "tokens": l["tokens"], "usd": l["usd"],
           "phase": "A2" if l["tool_id"] == "beta.three" else "B1"} for l in lines]
    (tmp_path / "docs/evidence/live/phase-ledger.jsonl").write_text("".join(json.dumps(p) + "\n" for p in pm))
    rc, out = _run(tmp_path, capsys, 0.6)
    assert rc == 1 and "FAIL  1 coverage" in out and "without a live ledger line: ['beta.three']" in out
    assert "B-phase live lines only (2 of 3)" in out and "lacking: none" in out


# ---- optional expected total (no fixed figure) ------------------------------------------------

def _ok_fixture(tmp_path):
    lines = [_line("alpha.one", 0.1), _line("alpha.two", 0.2), _line("beta.three", 0.0003)]
    drafts = {t: "- unsupported_figures: none\n" for t in TOOLS}
    _fixture(tmp_path, lines, drafts)
    return lines


def _phase_map(tmp_path, lines, phase="B1", drop=0, bump=None):
    rows = [{"ts": l["ts"], "tool_id": l["tool_id"], "tokens": l["tokens"], "usd": l["usd"], "phase": phase} for l in lines]
    rows = rows[:len(rows) - drop] if drop else rows
    if bump is not None:
        rows[0]["usd"] = bump
    (tmp_path / "docs/evidence/live/phase-ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_without_expected_total_the_exact_sum_is_reported(tmp_path, capsys):
    _ok_fixture(tmp_path)
    rc = cle.main(["--root", str(tmp_path), "--tools", "3"])
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "PASS  2 total usd + fields" in out and "ledger sum exact=0.3003" in out and "no expected total given" in out
    assert "no phase map" in out


def test_without_expected_total_the_phase_map_must_agree(tmp_path, capsys):
    lines = _ok_fixture(tmp_path)
    _phase_map(tmp_path, lines)
    rc = cle.main(["--root", str(tmp_path), "--tools", "3"])
    out = capsys.readouterr().out
    assert rc == 0 and "agrees with the ledger" in out and "by phase: B1 0.3003" in out


@pytest.mark.parametrize("kw", [{"drop": 1}, {"bump": 0.5}])
def test_phase_map_that_disagrees_fails(tmp_path, capsys, kw):
    lines = _ok_fixture(tmp_path)
    _phase_map(tmp_path, lines, **kw)
    rc = cle.main(["--root", str(tmp_path), "--tools", "3"])
    out = capsys.readouterr().out
    assert rc == 1 and "FAIL  2 total usd + fields" in out and "DISAGREES" in out


def test_expected_total_flag_and_its_old_alias(tmp_path, capsys):
    _ok_fixture(tmp_path)
    assert cle.main(["--root", str(tmp_path), "--tools", "3", "--expected-total", "0.3003"]) == 0
    assert cle.main(["--root", str(tmp_path), "--tools", "3", "--expected-total", "0.3004"]) == 1
    assert cle.main(["--root", str(tmp_path), "--tools", "3", "--expect-usd", "0.3003"]) == 0
    assert "expected=0.3004" in capsys.readouterr().out
