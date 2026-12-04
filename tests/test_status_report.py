"""scripts/status_report.py on tmp fixture trees, plus one run on the real repo (18 tools)."""
import json
import re
from pathlib import Path

import pytest

from scripts import status_report as sr

REAL = Path(__file__).resolve().parent.parent
T1, T2 = "dept-a.tool-one", "dept-b.tool-two"


def tree(tmp_path, tools=(T1, T2), lines=(), md=(), extra_log=None):
    for t in tools:
        d, n = t.split(".")
        (tmp_path / "catalog" / d).mkdir(parents=True, exist_ok=True)
        (tmp_path / "catalog" / d / f"{n}.yaml").write_text(f"id: {t}\nname: x\n")
    ev = tmp_path / "docs" / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    if lines is not None:
        (ev / "live-runs.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + ("\n" if lines else ""))
    for t, text in md:
        (ev / "live").mkdir(exist_ok=True)
        (ev / "live" / f"{t}.md").write_text(text)
    return tmp_path


def live(t, usd=0.001, ts="2026-12-05T10:00:00", tokens=100, **kw):
    return {"tool_id": t, "mode": "live", "model": "m", "tokens": tokens, "usd": usd, "ts": ts, **kw}


def row(report, tid):
    m = re.search(rf"^\| `{re.escape(tid)}` \| (.*?) \| (.*?) \| (.*?) \|$", report, re.M)
    assert m, tid
    return m.groups()


def test_missing_jsonl_all_crosses_zero_total_no_crash(tmp_path):
    root = tree(tmp_path, lines=None)
    rep = sr.build_report(root, "2026-12-05")
    assert "**0.000000** over 0 live call(s)" in rep
    for t in (T1, T2):
        live_c, fig, cost = row(rep, t)
        assert live_c.startswith("❌") and fig == "no data" and cost == "0.000000"
    assert sr.main(["--root", str(root), "--date", "2026-12-05"]) == 0


def test_empty_jsonl_same(tmp_path):
    rep = sr.build_report(tree(tmp_path, lines=[]))
    assert "0 live call(s)" in rep and row(rep, T1)[0].startswith("❌")


def test_live_line_plus_md_gives_tick_but_figure_needs_evidence(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T1, "draft text")])
    rep = sr.build_report(root)
    assert row(rep, T1) == ("✅", "no data", "0.001000")
    assert row(rep, T2)[0] == "❌ missing: live line, md"


def test_live_line_without_md_or_md_without_line_is_cross(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T2, "draft")])
    rep = sr.build_report(root)
    assert row(rep, T1)[0] == "❌ missing: md"
    assert row(rep, T2)[0] == "❌ missing: live line"


def test_mock_only_line_is_cross(tmp_path):
    mock = {**live(T1), "mode": "mock"}
    root = tree(tmp_path, lines=[mock], md=[(T1, "draft\nunsupported_figures: []\n")])
    live_c, fig, cost = row(sr.build_report(root), T1)
    assert live_c == "❌ missing: live line" and cost == "0.000000"
    assert fig == "no data"  # a verdict without a live run is not evidence


def test_figure_clean_from_md_and_from_jsonl(tmp_path):
    root = tree(tmp_path, lines=[live(T1), live(T2, unsupported_figures=[])],
                md=[(T1, "Unsupported figures: none\n"), (T2, "x")])
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "✅" and row(rep, T2)[1] == "✅"


def test_figure_guard_verdict_format(tmp_path):
    ok = {"verified": True, "unsupported_figures": [], "retried": True}
    bad = {"verified": False, "unsupported_figures": ["12", "2026-06-01"], "retried": True}
    root = tree(tmp_path, lines=[live(T1, figure_checks=[ok, ok]), live(T2, figure_checks=[ok, bad])],
                md=[(T1, "x"), (T2, "x")])
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "✅"
    assert row(rep, T2)[1] == "❌ unsupported: 12, 2026-06-01"


def test_unsupported_figures_present_is_cross_and_conflict_is_cross(tmp_path):
    root = tree(tmp_path, lines=[live(T1), live(T2, unsupported_figures=[])],
                md=[(T1, "unsupported_figures: [\"42\"]\n"), (T2, "Figure check: unverified\n")])
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "❌ unsupported: 42"
    assert row(rep, T2)[1].startswith("❌")  # jsonl says clean, md says unverified: not clean


def test_latest_live_line_decides_for_jsonl_verdict(tmp_path):
    lines = [live(T1, ts="2026-12-05T09:00:00", unsupported_figures=[]),
             live(T1, ts="2026-12-05T11:00:00", unsupported_figures=["7"])]
    rep = sr.build_report(tree(tmp_path, lines=lines, md=[(T1, "x")]))
    assert row(rep, T1)[1] == "❌ unsupported: 7"
    lines.append(live(T1, ts="2026-12-05T12:00:00"))  # newest run records nothing: older verdict must not carry over
    rep = sr.build_report(tree(tmp_path / "b", lines=lines, md=[(T1, "x")]))
    assert row(rep, T1)[1] == "no data"


def test_usd_sums_per_tool_and_total_without_dedupe_inside_one_file(tmp_path):
    lines = [live(T1, 0.25, ts="a"), live(T1, 0.25, ts="a"), live(T2, 0.5, ts="b"),
             {**live(T2, 9.0, ts="c"), "mode": "mock"}]
    rep = sr.build_report(tree(tmp_path, lines=lines))
    assert row(rep, T1)[2] == "0.500000" and row(rep, T2)[2] == "0.500000"
    assert "**1.000000** over 3 live call(s)" in rep


def test_dedupe_against_second_log_uses_larger_count(tmp_path):
    root = tree(tmp_path, lines=[live(T1, 0.25, ts="a"), live(T1, 0.25, ts="a"), live(T2, 0.5, ts="b")])
    log = tmp_path / "cost.jsonl"
    log.write_text("\n".join(json.dumps(x) for x in [live(T1, 0.25, ts="a"), live(T2, 0.5, ts="b"),
                                                      live(T2, 1.0, ts="z")]) + "\n")
    rep = sr.build_report(root, cost_log=log)
    assert row(rep, T1)[2] == "0.500000"          # 2 in the evidence file, 1 in the log: max, not 3
    assert row(rep, T2)[2] == "1.500000"          # b counted once, z added
    assert "**2.000000** over 4 live call(s)" in rep


def test_bad_json_lines_are_skipped(tmp_path):
    root = tree(tmp_path, lines=[live(T1)])
    p = root / "docs/evidence/live-runs.jsonl"
    p.write_text("not json\n" + p.read_text() + "[1,2]\n")
    assert row(sr.build_report(root), T1)[2] == "0.001000"


def test_evidence_check_exists_missing_counts(tmp_path):
    root = tree(tmp_path)
    (root / "docs/evidence/crew").mkdir()
    (root / "docs/evidence/crew/a.md").write_text("x")
    (root / "config/departments").mkdir(parents=True)  # empty dir does not count
    (root / "docs/evidence/fresh-clone.md").write_text("x")
    (root / "docs/shots").mkdir(parents=True)
    (root / "docs/shots/a.png").write_text("x")
    (root / ".cursor/skills/peon").mkdir(parents=True)
    (root / ".cursor/skills/peon/SKILL.md").write_text("x")
    by = {e["task"].split()[0]: e for e in sr.evidence_rows(root)}
    assert by["A1"]["state"] == "exists" and by["A1"]["found"] == 1
    assert by["A3"]["state"] == "missing" and (by["A3"]["found"], by["A3"]["total"]) == (1, 2)
    assert by["D1"]["state"] == "exists"
    assert by["D3"]["state"] == "exists" and by["D3"]["found"] == 1   # alternatives: one is enough
    assert by["E2"]["state"] == "exists" and by["E2"]["found"] == 1
    assert by["B1"]["state"] == "missing"
    rep = sr.build_report(root)
    assert "done" not in rep.lower().replace("no judgement of done", "").replace("not whether the work is done", "")


def test_out_and_date_options(tmp_path, capsys):
    root = tree(tmp_path)
    out = tmp_path / "o" / "r.md"
    assert sr.main(["--root", str(root), "--date", "2026-12-06", "--out", str(out)]) == 0
    text = out.read_text()
    assert text.startswith("# STATUS report data, 2026-12-06") and capsys.readouterr().out == text


def test_real_repo_lists_exactly_18_tools():
    rep = sr.build_report(REAL, "2026-12-04")
    ids = re.findall(r"^\| `([a-z-]+\.[a-z-]+)` \|", rep, re.M)
    assert len(ids) == 18 and len(set(ids)) == 18
    assert ids == sr.tool_ids(REAL)
