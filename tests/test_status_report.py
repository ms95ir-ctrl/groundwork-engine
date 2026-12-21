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
    assert by["E2"]["state"] == "missing" and by["E2"]["paths"] == ["SKILL.md"]   # root SKILL.md only (CEO ruling)
    (root / ".cursor/skills/peon/SKILL.md").unlink()
    (root / "SKILL.md").write_text("x")
    assert {e["task"].split()[0]: e for e in sr.evidence_rows(root)}["E2"]["state"] == "exists"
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


# ---- figure verdicts from the md files (the ledger stays 6 fields and carries none) ----------------------------

def md(hits="none", check="clean", figs="none", retried=False, verified=True, date="2026-12-04T23:00:00", tag="",
       live_ok=True, details=True):
    meta = {"tool_id": T1, "mode": "live", "date": date, "tag": tag, "live_ok": live_ok}
    text = f"<!-- live-run: {json.dumps(meta)} -->\n# x\n"
    text += f"- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): {hits}\n"
    text += f"- Figure check: {check}\n- unsupported_figures: {figs}\n"
    if details:
        text += (f"- figure_check_detail (study): verified={str(verified).lower()} unsupported_figures=[] "
                 f"retried={str(retried).lower()}\n")
    return text


def put(root, name, text):
    (root / "docs" / "evidence" / "live" / name).write_text(text)


def test_md_only_clean_run1(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T1, md())])
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "✅ run1"
    assert "1 clean on their latest run" in rep and "0 with a run-1 figure hit" in rep


def test_ledger_figure_fields_are_ignored(tmp_path):
    root = tree(tmp_path, lines=[live(T1, unsupported_figures=[]), live(T1, figure_check="clean")], md=[(T1, "no verdict here")])
    assert row(sr.build_report(root), T1)[1] == "no data"


def test_run1_hit_then_clean_rerun_shows_both(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T1, md(hits="2026, 22", figs="none", retried=True))])
    put(root, f"{T1}.run2.md", md(date="2026-12-04T23:40:00", tag="run2"))
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "❌ run1 (2026, 22, retried) → ✅ run2"
    assert "1 with a run-1 figure hit; 1 clean on their latest run" in rep


def test_hit_both_runs_and_unverified_and_fallback(tmp_path):
    root = tree(tmp_path, lines=[live(T1), live(T2)],
                md=[(T1, md(check="unverified", figs="[6]", verified=False)), (T2, md(live_ok=False))])
    put(root, f"{T1}.run2.md", md(figs="[9]", date="2026-12-04T23:40:00", tag="run2"))
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "❌ run1 (6, unverified) → ❌ run2 (9)"
    assert row(rep, T2)[1] == "❌ run1 (fell back to mock)"
    assert "0 clean on their latest run" in rep


def test_three_runs_show_first_and_latest_by_meta_date(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T1, md(hits="5"))])
    put(root, f"{T1}.run3.md", md(date="2026-12-04T23:50:00", tag="run3"))
    put(root, f"{T1}.run2.md", md(hits="7", date="2026-12-04T23:40:00", tag="run2"))
    assert row(sr.build_report(root), T1)[1] == "❌ run1 (5) → ✅ run3"


def test_no_verdict_and_partial_no_data(tmp_path):
    root = tree(tmp_path, lines=[live(T1), live(T2)], md=[(T1, "plain draft, no verdict lines"), (T2, md(hits="3"))])
    put(root, f"{T2}.run2.md", "plain draft, no verdict lines")
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "no data"
    assert row(rep, T2)[1] == "❌ run1 (3) → no data run2"


VERDICTS = """## Figure-check verdicts
| Tool | Real hits | List-marker hits | Verdict | Action |
| --- | --- | --- | --- | --- |
| dept-a.tool-one | 6 | none | engine: clean | fix |
| dept-b.tool-two | none | 4, 6 | engine: clean | none |

## Run 2
| Tool | Run 1 real hits | Run 1 engine verdict | Run 2 real hits | Run 2 engine verdict |
| --- | --- | --- | --- | --- |
| dept-a.tool-one | 6 (word to digit) | unverified | none ("six" kept) | clean |
"""


def test_figure_verdicts_table_counts_run1_hits_and_ignores_list_markers(tmp_path):
    root = tree(tmp_path, lines=[live(T1), live(T2)], md=[(T1, md()), (T2, md())])  # the drafts' own lines say clean
    put(root, "figure-verdicts.md", VERDICTS)
    rep = sr.build_report(root)
    assert row(rep, T1)[1] == "❌ run1 (6)"          # table real hit counts even though the md says clean
    assert row(rep, T2)[1] == "✅ run1"              # list-marker hits 4, 6 are not figures


def test_figure_verdicts_run2_column(tmp_path):
    root = tree(tmp_path, lines=[live(T1)], md=[(T1, md(hits="6"))])
    put(root, f"{T1}.run2.md", md(date="2026-12-04T23:40:00", tag="run2"))
    put(root, "figure-verdicts.md", VERDICTS)
    assert row(sr.build_report(root), T1)[1] == "❌ run1 (6) → ✅ run2"
    assert sr.parse_verdicts_table(VERDICTS)["dept-a.tool-one"] == {1: ["6"], 2: []}


def test_verdicts_table_alone_gives_run1_but_needs_live_evidence(tmp_path):
    root = tree(tmp_path, lines=[], md=[])
    put(root, "figure-verdicts.md", VERDICTS) if (root / "docs/evidence/live").exists() else None
    (root / "docs/evidence/live").mkdir(parents=True, exist_ok=True)
    put(root, "figure-verdicts.md", VERDICTS)
    rep = sr.build_report(root)
    assert row(rep, T2)[1] == "no data"                  # clean verdict, no live run: no evidence
    assert row(rep, T1)[1] == "❌ run1 (6)"              # a hit is shown even without the live line


def test_real_formats_from_live_all_parse(tmp_path):
    real = ("<!-- live-run: {\"date\": \"2026-12-04T23:09:37\", \"live_ok\": true, \"mode\": \"live\"} -->\n"
            "- unsupported figures (lib.common.unsupported_figures, draft vs the data the model was given): 6\n"
            "- Figure check: unverified\n- unsupported_figures: [6]\n"
            "- figure_check_detail (normalise): verified=false unsupported_figures=[\"6\"] retried=true\n")
    v = sr.md_verdict(real)
    assert v["hits"] == ["6", "unverified", "retried"]


# ---- phase ---------------------------------------------------------------------------------------------------

def test_phase_not_recorded_prints_one_line(tmp_path):
    rep = sr.build_report(tree(tmp_path, lines=[live(T1)]))
    assert "Phase is not recorded" in rep and "| Phase |" not in rep


def test_phase_table_when_lines_carry_phase(tmp_path):
    lines = [live(T1, 0.25, ts="a", phase="B1"), live(T2, 0.5, ts="b", phase="B1"), live(T1, 1.0, ts="c", phase="B2"),
             live(T2, 2.0, ts="d")]
    rep = sr.build_report(tree(tmp_path, lines=lines))
    assert "| B1 | 2 | 0.750000 |" in rep and "| B2 | 1 | 1.000000 |" in rep and "| (no phase) | 1 | 2.000000 |" in rep
    assert "Phase is not recorded" not in rep


def test_phase_from_second_log_file(tmp_path):
    root = tree(tmp_path, lines=[live(T1, 0.25, ts="a")])
    log = tmp_path / "c.jsonl"
    log.write_text(json.dumps(live(T1, 0.25, ts="a", phase="A1")) + "\n")
    rep = sr.build_report(root, cost_log=log)
    assert "| A1 | 1 | 0.250000 |" in rep and "over 1 live call(s)" in rep


# ---- phase map (docs/evidence/live/phase-ledger.jsonl) and morning STATUS ------------------------------------

def _write_phase_map(root, rows):
    d = root / "docs" / "evidence" / "live"
    d.mkdir(parents=True, exist_ok=True)
    (d / "phase-ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def test_phase_table_from_phase_map_without_cost_log(tmp_path):
    root = tree(tmp_path, lines=[live(T1, 0.25, ts="2026-12-05T10:00:00"),
                                 live(T2, 0.5, ts="2026-12-05T10:00:05")])
    _write_phase_map(root, [
        {"ts": "2026-12-05T10:00:00", "tool_id": T1, "tokens": 100, "usd": 0.25, "phase": "B1"},
        {"ts": "2026-12-05T10:00:05", "tool_id": T2, "tokens": 100, "usd": 0.5, "phase": "A1"},
    ])
    rep = sr.build_report(root)
    assert "| B1 | 1 | 0.250000 |" in rep and "| A1 | 1 | 0.500000 |" in rep
    assert "Phase is not recorded" not in rep


def test_phase_map_wins_over_cost_log_for_the_same_call(tmp_path):
    root = tree(tmp_path, lines=[live(T1, 0.25, ts="a")])
    log = tmp_path / "c.jsonl"
    log.write_text(json.dumps(live(T1, 0.25, ts="a", phase="A1")) + "\n")
    _write_phase_map(root, [{"ts": "a", "tool_id": T1, "tokens": 100, "usd": 0.25, "phase": "B2"}])
    rep = sr.build_report(root, cost_log=log)
    assert "| B2 | 1 | 0.250000 |" in rep
    assert "| A1 |" not in rep


def test_status_sections_in_required_order(tmp_path):
    text = sr.build_status(tree(tmp_path, lines=[live(T1)]), "2026-12-05")
    assert text.startswith("# STATUS, 2026-12-05 (Europe/Berlin)")
    assert text.index("## Decisions needed") < text.index("## Done and verified") < text.index("## Not done")


def test_status_reports_06_changelog_absent(tmp_path):
    text = sr.build_status(tree(tmp_path), "2026-12-05")
    done = text.split("## Done and verified", 1)[1].split("## Not done", 1)[0]
    decisions = text.split("## Done and verified", 1)[0]
    assert "`docs/changelog/2026-12-06.md` is absent" in done
    assert "2026-12-06 changelog file" not in decisions


def test_status_reports_06_changelog_present_as_open(tmp_path):
    root = tree(tmp_path)
    (root / "docs" / "changelog").mkdir(parents=True)
    (root / "docs" / "changelog" / "2026-12-06.md").write_text("# Changelog 2026-12-06 (Europe/Berlin)\n")
    text = sr.build_status(root, "2026-12-05")
    decisions = text.split("## Done and verified", 1)[0]
    not_done = text.split("## Not done", 1)[1]
    assert "2026-12-06 changelog file" in decisions
    assert "`docs/changelog/2026-12-06.md` is still present (0 `HH:MM` log line(s))" in not_done
    assert "`docs/changelog/2026-12-06.md` is absent" not in text


def test_status_figure_guard_open_when_sources_include_earlier(tmp_path):
    root = tree(tmp_path)
    (root / "engine").mkdir()
    (root / "engine" / "figure_guard.py").write_text(
        "def _sources(ctx, given: list) -> list:\n    earlier = []\n    return [*given, *earlier, ctx.input]\n"
    )
    text = sr.build_status(root, "2026-12-05")
    assert "Figure guard sources" in text.split("## Done and verified", 1)[0]
    assert "still includes earlier step results and `ctx.input`" in text.split("## Not done", 1)[1]


def test_status_figure_guard_closed_when_sources_are_given_only(tmp_path):
    root = tree(tmp_path)
    (root / "engine").mkdir()
    (root / "engine" / "figure_guard.py").write_text("def _sources(ctx, given):\n    return list(given)\n")
    text = sr.build_status(root, "2026-12-05")
    decisions = text.split("## Done and verified", 1)[0]
    done = text.split("## Done and verified", 1)[1].split("## Not done", 1)[0]
    assert "Figure guard sources" not in decisions
    assert "checks drafts only against the step's `given`" in done


def test_status_flag_writes_status_heading(tmp_path, capsys):
    root = tree(tmp_path)
    out = tmp_path / "2026-12-05-STATUS.md"
    assert sr.main(["--root", str(root), "--date", "2026-12-05", "--status", "--out", str(out)]) == 0
    text = out.read_text()
    assert text.startswith("# STATUS, 2026-12-05 (Europe/Berlin)")
    assert capsys.readouterr().out == text


def test_real_repo_phase_table_from_map_sums_to_total():
    rep = sr.build_report(REAL, "2026-12-05")
    assert "Phase is not recorded" not in rep
    assert "| Phase | Live calls | USD |" in rep
    rows = re.findall(r"^\| (?!Phase|---)(.+?) \| (\d+) \| ([0-9.]+) \|$", rep, re.M)
    assert rows, rep
    usd = sum(float(u) for _, _, u in rows)
    m = re.search(r"\*\*([0-9.]+)\*\* over (\d+) live call\(s\)", rep)
    total, live_n = float(m.group(1)), int(m.group(2))
    calls = sum(int(n) for _, n, _ in rows)
    assert calls == live_n
    assert abs(usd - total) < 1.5e-6  # 6 dp per phase can be 1 ulp off the rounded total
    assert any(name.strip() == "B1" for name, _, _ in rows)
    assert any(name.strip() == "B2" for name, _, _ in rows)


# ---- figure-guard sources: behavioural probe (not docstring words) -------------------------------------------

def test_figure_guard_sources_open_when_behaviour_is_monkeypatched(monkeypatch, tmp_path):
    """Old behaviour (monkeypatched): 120 only in an earlier result / ctx.input is accepted as sourced."""
    def old_sources(ctx, given):
        return [*list(given), ctx.input]
    monkeypatch.setattr(sr, "_load_sources_fn", lambda root: old_sources)
    open_, path = sr.figure_guard_sources_open(tmp_path)
    assert open_ is True and path == "behaviour"
    root = tree(tmp_path / "status")
    text = sr.build_status(root, "2026-12-05")
    assert "Figure guard sources" in text.split("## Done and verified", 1)[0]
    assert "still includes earlier step results and `ctx.input`" in text.split("## Not done", 1)[1]
    assert "behavioural probe" in text


def test_figure_guard_sources_closed_on_current_tree():
    """Current engine (given-only _sources): closed, even though the docstring still names ctx.input."""
    open_, path = sr.figure_guard_sources_open(REAL)
    assert open_ is False and path == "behaviour"
    text = sr.build_status(REAL, "2026-12-05")
    decisions = text.split("## Done and verified", 1)[0]
    done = text.split("## Done and verified", 1)[1].split("## Not done", 1)[0]
    not_done = text.split("## Not done", 1)[1].split("## Per tool", 1)[0]
    assert "Figure guard sources" not in decisions
    assert "C1 figure-guard sources" not in not_done
    assert "checks drafts only against the step's `given`" in done
    assert "behavioural probe" in done
    assert "C1:" in done or "C1 (" in done or "`engine/figure_guard.py`" in done


def test_figure_guard_sources_ignores_docstring_mentions_of_ctx_input(tmp_path):
    """The closed form's docstring still says 'ctx.input' and 'earlier' (they no longer count). Must not flip open."""
    root = tree(tmp_path)
    (root / "engine").mkdir()
    (root / "engine" / "figure_guard.py").write_text(
        "def _sources(ctx, given: list) -> list:\n"
        "    \"\"\"The ONLY allowed sources: the data this step handed to ctx.llm. Earlier step results, earlier drafts and\\n"
        "    ctx.input do not count unless the tool passed that figure into this step's data.\"\"\"\n"
        "    return list(given)\n"
    )
    open_, path = sr.figure_guard_sources_open(root)
    assert open_ is False and path == "behaviour"
    text = sr.build_status(root, "2026-12-05")
    assert "Figure guard sources" not in text.split("## Done and verified", 1)[0]
    assert "checks drafts only against the step's `given`" in text


def test_figure_guard_sources_falls_back_to_test_presence_when_import_fails(tmp_path):
    root = tree(tmp_path)
    (root / "engine").mkdir()
    (root / "engine" / "figure_guard.py").write_text("this is not valid python {")
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests" / "test_step_figure_wiring.py").write_text("# wiring tests for given-only figure guard\n")
    open_, path = sr.figure_guard_sources_open(root)
    assert open_ is False and path == "test-presence"
    text = sr.build_status(root, "2026-12-05")
    assert "checks drafts only against the step's `given`" in text.split("## Done and verified", 1)[1]
    assert "regression test" in text


def test_status_not_done_lists_every_cross_tool_and_keeps_nothing_open_when_none(tmp_path):
    """Every tool whose live or figure cell has ❌ is listed under Not done; the 'nothing open' line is only used when there are none."""
    # Two ❌ tools: T1 has a figure hit; T2 is missing its live line (md only).
    root = tree(tmp_path, lines=[live(T1)],
                md=[(T1, md(hits="6", check="unverified", figs="[6]", verified=False)), (T2, md())])
    not_done = sr.build_status(root, "2026-12-05").split("## Not done", 1)[1].split("## Per tool", 1)[0]
    assert "Nothing in the file-backed checks is open at generation time." not in not_done
    assert f"`{T1}`" in not_done and f"`{T2}`" in not_done
    assert "❌ run1 (6, unverified)" in not_done
    assert "❌ missing: live line" in not_done

    # None: both tools have a live run and a clean figure check, and A1-E2 evidence paths exist.
    clean = tree(tmp_path / "clean", lines=[live(T1), live(T2)], md=[(T1, md()), (T2, md())])
    for d in ("docs/evidence/crew", "config/departments", "docs/shots", "tests", "engine", "docs/changelog"):
        (clean / d).mkdir(parents=True, exist_ok=True)
    (clean / "docs/evidence/crew/a.md").write_text("x")
    (clean / "config/departments/a.yaml").write_text("x")
    (clean / "docs/shots/a.png").write_text("x")
    (clean / "tests/test_figure_guard_tools.py").write_text("# x\n")
    (clean / "engine/figure_guard.py").write_text("def _sources(ctx, given):\n    return list(given)\n")
    (clean / "docs/evidence/fresh-clone.md").write_text("x")
    (clean / "README.md").write_text("x")
    (clean / "docs/changelog/2026-12-04.md").write_text("x")
    (clean / "docs/changelog/2026-12-05.md").write_text("x")
    (clean / "SKILL.md").write_text("x")
    not_done = sr.build_status(clean, "2026-12-05").split("## Not done", 1)[1].split("## Per tool", 1)[0]
    assert "Nothing in the file-backed checks is open at generation time." in not_done
    assert f"`{T1}`" not in not_done and f"`{T2}`" not in not_done


def test_status_not_done_uses_latest_run_not_an_earlier_hit(tmp_path):
    """An earlier ❌ superseded by a later clean run is not under Not done; a tool whose latest run is ❌ is listed.

    Fallback counts when it is the latest run.
    """
    root = tree(tmp_path, lines=[live(T1), live(T2)],
                md=[(T1, md(hits="6", check="unverified", figs="[6]", verified=False)), (T2, md())])
    put(root, f"{T1}.fallback1.md", md(date="2026-12-05T05:56:00", tag="fallback1"))  # later, clean
    put(root, f"{T2}.fallback1.md", md(hits="100", figs="[100]", retried=True, date="2026-12-05T05:56:05", tag="fallback1"))
    not_done = sr.build_status(root, "2026-12-05").split("## Not done", 1)[1].split("## Per tool", 1)[0]
    assert f"`{T1}`" not in not_done
    assert f"`{T2}`" in not_done
    assert "fallback1" in not_done
    assert "Nothing in the file-backed checks is open at generation time." not in not_done
    # helpers: latest overall is the fallback file
    live_dir = root / "docs" / "evidence" / "live"
    r1 = sr.runs_for(live_dir, T1, {})
    r2 = sr.runs_for(live_dir, T2, {})
    assert sr.latest_verdict(r1)["label"] == "fallback1" and not sr.latest_verdict(r1)["hits"]
    assert sr.latest_verdict(r2)["label"] == "fallback1" and "100" in sr.latest_verdict(r2)["hits"]
    assert sr.latest_primary_verdict(r1)["label"] == "run1"
    assert sr.latest_fallback_verdict(r2)["label"] == "fallback1"
