"""scripts/live_all.py in mock mode only (no model call, no key read, nothing written to docs/evidence).

The "live" path is exercised with an injected fake completion (models.llm.Llm accepts one), so the ledger format, item tags,
unsupported-figure recording and the per-run cap are tested without a provider.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import live_all as L  # noqa: E402

REAL_LEDGER = ROOT / "docs" / "evidence" / "live-runs.jsonl"
TOOL = "buyer.quote-levelling"


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    for k in ("GW_LIVE", "GW_MOCK", "OPENROUTER_API_KEY"):
        monkeypatch.delenv(k, raising=False)


def _real_state():
    return (REAL_LEDGER.read_bytes(), (ROOT / "docs" / "evidence" / "live").exists())


def _ledger(path: Path, *lines: dict) -> Path:
    path.write_text("".join(json.dumps(l) + "\n" for l in lines))
    return path


def _line(usd, item=None, tool="x.y"):
    d = {"tool_id": tool, "mode": "live", "model": "openrouter/openai/gpt-4o-mini", "tokens": 10, "usd": usd,
         "ts": "2026-12-04T21:00:00"}
    if item:
        d["item"] = item
    return d


def _fake(text="Draft quoting only given figures."):
    def completion(model, messages, **kw):
        assert "api_key" not in kw  # no key is passed in tests
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
                               usage=SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150))
    return completion


# ---- cap stops ---------------------------------------------------------------
def test_b_cap_stops_before_any_run(tmp_path, capsys):
    led = _ledger(tmp_path / "synthetic.jsonl", _line(1.0, "B1"), _line(1.01, "B1"))  # B subtotal 2.01 > 2.0
    out = tmp_path / "out"
    rc = L.main(["--mock", "--out", str(out), "--ledger", str(led)])
    err = capsys.readouterr().err
    assert rc == L.EXIT_CAP and "B cap" in err and "STOP" in err
    drafts = [f.name for f in (out / "live").glob("*.md") if f.name != "README.md"] if (out / "live").exists() else []
    assert drafts == []                                                                # no draft, so no run
    assert not (out / "cost-log.jsonl").exists()                                       # no model call logged either
    assert len(led.read_text().splitlines()) == 2                                      # ledger untouched


def test_b_cap_default_is_2_and_total_cap_10_and_flags_override():
    assert (L.B_CAP, L.TOTAL_CAP) == (2.0, 10.0)
    # the estimate counts: 1.96 + 0.05 > 2.0 stops, 1.90 + 0.05 fits
    assert "B cap" in L.check_caps(0, 1.96, 0.05, 2.0, 10.0)
    assert L.check_caps(0, 1.90, 0.05, 2.0, 10.0) is None
    assert "total cap" in L.check_caps(9.97, 0, 0.05, 2.0, 10.0)
    assert "night cap" in L.check_caps(0, 0, 0.05, 2.0, 10.0, engine_left=0.01)


def test_total_cap_counts_the_whole_file_including_untagged_lines(tmp_path, capsys):
    led = _ledger(tmp_path / "s.jsonl", _line(9.99))          # untagged (like the existing live line): total only
    assert L.spend(L.read_ledger(led)) == (9.99, 0.0)
    rc = L.main(["--mock", "--out", str(tmp_path / "o"), "--ledger", str(led)])
    assert rc == L.EXIT_CAP and "total cap" in capsys.readouterr().err


def test_caps_are_flags(tmp_path, capsys):
    led = _ledger(tmp_path / "s.jsonl", _line(0.5, "B1"))
    rc = L.main(["--mock", "--out", str(tmp_path / "o"), "--ledger", str(led), "--b-cap", "0.4", "--only", TOOL])
    assert rc == L.EXIT_CAP
    rc = L.main(["--mock", "--out", str(tmp_path / "o2"), "--ledger", str(led), "--b-cap", "0.6", "--only", TOOL])
    assert rc == L.EXIT_OK


def test_a_bad_ledger_line_is_refused(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{not json}\n")
    with pytest.raises(SystemExit):
        L.read_ledger(bad)


# ---- mock writes only to a temp / --out dir -----------------------------------------
def test_mock_run_writes_to_out_only_and_never_the_real_evidence(tmp_path):
    before = _real_state()
    out = tmp_path / "out"
    assert L.main(["--mock", "--out", str(out), "--only", TOOL]) == L.EXIT_OK
    assert (out / "live" / f"{TOOL}.md").is_file() and (out / "live-runs.jsonl").is_file()
    assert _real_state() == before


def test_mock_without_out_uses_a_temp_dir_outside_the_repo(capsys):
    before = _real_state()
    assert L.main(["--mock", "--only", TOOL]) == L.EXIT_OK
    shown = [l for l in capsys.readouterr().out.splitlines() if l.startswith("evidence dir:")][0]
    d = Path(shown.split(": ", 1)[1])
    assert str(ROOT) not in str(d) and (d / f"{TOOL}.md").is_file()
    assert _real_state() == before


def test_dry_run_lists_all_18_and_the_current_total_and_writes_nothing(tmp_path, capsys):
    before = _real_state()
    assert L.main(["--dry-run", "--force"]) == L.EXIT_OK   # --force: real live drafts now exist, which a plain dry run SKIPs
    out = capsys.readouterr().out
    assert out.count("  RUN  ") == 18
    total, _ = L.spend(L.read_ledger(REAL_LEDGER))
    assert f"total USD {total:.6f}" in out and "B subtotal" in out and "model: " in out
    assert _real_state() == before


# ---- README table, jsonl format ---------------------------------------------------------
def test_readme_has_18_rows_one_per_catalog_tool(tmp_path):
    from tests.demo_run import catalog_ids
    out = tmp_path / "o"
    assert L.main(["--mock", "--out", str(out)]) == L.EXIT_OK
    rows = [l for l in (out / "live" / "README.md").read_text().splitlines() if l.startswith("| `")]
    assert len(rows) == 18
    assert [r.split("`")[1] for r in rows] == catalog_ids()
    assert all("none" in r for r in rows)           # mock drafts quote their data only; the check is wired, not vacuous
    assert len(list((out / "live").glob("*.md"))) == 19  # 18 drafts + README


def test_ledger_lines_match_the_existing_format(tmp_path):
    existing = L.read_ledger(REAL_LEDGER)
    assert existing and all(list(e)[:6] == list(L.LEDGER_KEYS) for e in existing)
    out = tmp_path / "o"
    assert L.main(["--mock", "--out", str(out), "--only", TOOL]) == L.EXIT_OK
    new = L.read_ledger(out / "live-runs.jsonl")
    assert new
    for e in new:
        assert list(e)[:6] == list(L.LEDGER_KEYS)
        assert set(e) == set(L.LEDGER_KEYS)   # exactly the 6 tracked fields (platform's test pins them)
        for k in L.LEDGER_KEYS:
            assert type(e[k]) is type(existing[0][k]) or (k == "usd" and isinstance(e[k], float)), k


def test_live_path_with_a_fake_provider_logs_cost_item_and_unsupported_figures(tmp_path):
    log = tmp_path / "cost-log.jsonl"
    r = L.run_one(TOOL, mode="live", model="openrouter/openai/gpt-4o-mini", cost_log=log, allow_usd=1.0, item="B1",
                  completion=_fake("The adjusted total is 999.99 EUR."), cost_fn=lambda resp: 0.0005)
    assert r["status"] == "done" and r["live_ok"] and not r["error"]
    assert r["cost_usd"] == pytest.approx(0.0005 * len(r["drafts"])) and len(r["drafts"]) >= 2
    assert "999.99" in r["unsupported"]                       # invented figure recorded (B2)
    assert [list(l)[:6] for l in r["ledger_lines"]] == [list(L.LEDGER_KEYS)] * len(r["ledger_lines"])
    assert all(set(l) == set(L.LEDGER_KEYS) for l in r["ledger_lines"])
    assert r["item"] == "B1" and r["run_id"] and {l["mode"] for l in r["ledger_lines"]} == {"live"}
    md = L.draft_md(r)
    assert "999.99" in md.split("\n", 1)[0]                   # meta comment carries the figures
    assert L.META_RE.search(md.split("\n", 1)[0])


def test_per_run_allowance_stops_a_run_from_overshooting(tmp_path):
    log = tmp_path / "c.jsonl"
    r = L.run_one(TOOL, mode="live", model="m", cost_log=log, allow_usd=0.0009, item="B1",
                  completion=_fake(), cost_fn=lambda resp: 0.0005)
    assert r["cost_usd"] <= 0.0015 and r["fell_back"] and not r["live_ok"]   # mock fallback after the cap, not live


def test_rerun_tag_keeps_both_runs(tmp_path):
    out = tmp_path / "o"
    assert L.main(["--mock", "--out", str(out), "--only", TOOL]) == L.EXIT_OK
    assert L.main(["--mock", "--out", str(out), "--only", TOOL, "--rerun-tag", "run2"]) == L.EXIT_OK
    live = out / "live"
    assert (live / f"{TOOL}.md").is_file() and (live / f"{TOOL}.run2.md").is_file()
    assert {L.read_meta(live / n)["item"] for n in (f"{TOOL}.md", f"{TOOL}.run2.md")} == {"B1", "B2"}
    assert all(set(e) == set(L.LEDGER_KEYS) for e in L.read_ledger(out / "live-runs.jsonl"))
    row = [l for l in (live / "README.md").read_text().splitlines() if l.startswith(f"| `{TOOL}`")][0]
    assert "run2:" in row and L.read_meta(live / f"{TOOL}.run2.md")["tag"] == "run2"


# ---- live refusal, model choice ------------------------------------------------------------
def test_live_refused_without_gw_live_or_key_and_never_echoes_a_key(monkeypatch, capsys):
    assert "GW_LIVE=1" in L.preconditions({})
    assert "OPENROUTER_API_KEY" in L.preconditions({"GW_LIVE": "1"})
    assert "GW_MOCK" in L.preconditions({"GW_LIVE": "1", "GW_MOCK": "1", "OPENROUTER_API_KEY": "x"})
    assert L.preconditions({"GW_LIVE": "1", "OPENROUTER_API_KEY": "SECRET-VALUE"}) is None
    assert L.main(["--only", TOOL]) == L.EXIT_REFUSED           # no GW_LIVE (autouse fixture): refused before any call
    monkeypatch.setenv("GW_LIVE", "1")
    assert L.main(["--only", TOOL]) == L.EXIT_REFUSED           # GW_LIVE but no key: refused
    assert "SECRET" not in capsys.readouterr().err


def test_model_choice_by_price_else_default():
    cfg = {"default": "a/dear", "fallback": "b/cheap", "departments": {"x": "a/dear"}}
    m, why = L.choose_model(cfg, lambda mid: {"a/dear": 3.0, "b/cheap": 1.0}.get(mid))
    assert m == "b/cheap" and "cheapest" in why
    m, why = L.choose_model(cfg, lambda mid: None)
    assert m == "a/dear" and "no price data" in why and "a/dear" not in why.split("for ")[0]
    m, _ = L.choose_model({**cfg, "prices": {"a/dear": {"input": 1, "output": 1}, "b/cheap": {"input": 0, "output": 1}}})
    assert m == "b/cheap"


def test_repo_default_model_is_used_because_the_repo_has_no_openrouter_prices():
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "models.yaml").read_text())
    m, why = L.choose_model(cfg, None)
    assert m == cfg["default"] and "no price data" in why


# ---- 6-field ledger, B subtotal from drafts, engine prompt path -----------------------------
def test_b_subtotal_is_read_from_draft_meta_when_the_ledger_has_no_item(tmp_path):
    live = tmp_path / "live"
    live.mkdir()
    r = {"tool_id": TOOL, "run_id": "r1", "mode": "live", "model": "m", "status": "done", "error": "",
         "cost_usd": 1.25, "date": "d", "unsupported": [], "live_ok": True, "item": "B1", "drafts": [], "choices": []}
    (live / f"{TOOL}.md").write_text(L.draft_md(r))
    led = _ledger(tmp_path / "l.jsonl", _line(1.25))          # 6 fields only: spend() alone cannot see B
    assert L.spend(L.read_ledger(led)) == (1.25, 0.0)
    assert L.b_spent(L.read_ledger(led), live) == (1.25, 1.25)


def test_failed_call_lines_stay_out_of_the_tracked_ledger(tmp_path):
    def boom(model, messages, **kw):
        raise RuntimeError("provider said something with details")
    r = L.run_one(TOOL, mode="live", model="m", cost_log=tmp_path / "c.jsonl", allow_usd=1.0, item="B1",
                  completion=boom, cost_fn=lambda resp: 0.0)
    assert r["status"] == "failed" and not r["live_ok"] and r["ledger_lines"] == []


def test_run_one_sends_the_tools_prompt_through_the_engine_path(tmp_path):
    seen = []
    def completion(model, messages, **kw):
        seen.append(messages[-1]["content"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))],
                               usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2))
    L.run_one(TOOL, mode="live", model="m", cost_log=tmp_path / "c.jsonl", allow_usd=1.0, item="B1",
              completion=completion, cost_fn=lambda resp: 0.0)
    assert seen and not any(m.startswith("Task: ") for m in seen)


def test_draft_md_carries_the_engine_figure_verdict_in_the_lines_status_report_reads(tmp_path):
    chk = [{"step": "study", "verified": True, "unsupported_figures": [], "retried": False}]
    r = L.run_one(TOOL, mode="live", model="m", cost_log=tmp_path / "c.jsonl", allow_usd=1.0, item="B1",
                  completion=_fake(), cost_fn=lambda resp: 0.0001)
    assert r["checks"] and all(c["verified"] for c in r["checks"])
    md = L.draft_md(r)
    assert "Figure check: clean" in md and "unsupported_figures: none" in md
    assert "verified=true unsupported_figures=[] retried=false" in md
    bad = L.figure_check_lines([{"step": "s", "verified": False, "unsupported_figures": ["913"], "retried": True}])
    assert "- Figure check: unverified" in bad and "- unsupported_figures: [913]" in bad
    assert L.figure_check_lines(chk)[0] == "- Figure check: clean"
    empty = L.figure_check_lines([])
    assert "not recorded" in empty[0]          # never 'clean' without a verdict
    assert empty[1] == "- unsupported_figures: none"  # checker requires the marker even when no step ran


def test_other_processes_lines_in_a_shared_cost_log_are_not_this_runs_spend(tmp_path, monkeypatch):
    log = tmp_path / "c.jsonl"
    monkeypatch.setenv("GW_PHASE", "B1")
    inner = _fake()

    def completion(model, messages, **kw):
        with log.open("a") as f:   # another seat's live call lands in the same log mid-run
            f.write(json.dumps({"tool_id": "coordinator", "mode": "live", "model": "m", "tokens": 9, "usd": 0.0001,
                                "ts": "2026-12-04T23:00:00", "phase": "A1"}) + "\n")
            f.write(json.dumps({"tool_id": TOOL, "mode": "live", "model": "m", "tokens": 9, "usd": 0.0001,
                                "ts": "2026-12-04T23:00:01", "phase": "A2"}) + "\n")
        return inner(model, messages, **kw)
    r = L.run_one(TOOL, mode="live", model="m", cost_log=log, allow_usd=1.0, item="B1",
                  completion=completion, cost_fn=lambda resp: 0.0005)
    assert r["cost_usd"] == pytest.approx(0.0005 * len(r["drafts"]))
    assert {l["tool_id"] for l in r["ledger_lines"]} == {TOOL} and len(r["ledger_lines"]) == len(r["drafts"])
