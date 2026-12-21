"""Awkward-but-realistic Hazel Yard update: an activity deleted, one added, an id renamed and a WBS moved.

Through the tool path in mock mode. The tool must not crash; figures are taken from the code result.

Documented behaviour (not changed here): compare() uses only the current logic file. Progress rows for the
old id A002 and the deleted id A003 are not applied to the forecast; they are reported in check_inputs.missing_ids.
only_in_one_file stays []. A WBS move is visible only as the current WBS on A002A (1.2 Drainage). Last month's
forecast is therefore pessimistic (A002A treated as not started), so the finish appears to move earlier this month.
"""
import json
from pathlib import Path

from engine.registry import discover, prompt_loader_for
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm

HERE = Path(__file__).parent
FIX = HERE / "fixtures" / "awkward"
TID = "planner.monthly-update-review"


def load_input():
    return {
        "activities_csv": (FIX / "activities.csv").read_text(),
        "rev03_progress_csv": (FIX / "rev03.csv").read_text(),
        "rev04_progress_csv": (FIX / "rev04.csv").read_text(),
        "dates": json.loads((FIX / "dates.json").read_text()),
        "logic_mode": "retained",
        "float_threshold": 0,
        "example_dates": True,
        "project": "Hazel Yard (fictional)",
    }


def run(tmp_path):
    llm = Llm(mode="mock", cost_log=tmp_path / "c.jsonl", prompt_loader=prompt_loader_for(HERE))
    eng = Engine(Store(tmp_path / "e.db"), llm, {k: v for k, v in discover().items() if k == TID})
    rid = eng.start(TID, load_input())
    assert eng.execute(rid)["status"] == "waiting"
    d = eng.detail(rid)
    assert d["signoffs"][-1]["step_id"] == "signoff"
    calc = next(s for s in d["steps"] if s["step_id"] == "calculate")["result"]
    chk = next(s for s in d["steps"] if s["step_id"] == "check")["result"]
    return d, calc, chk


def test_hazel_yard_rename_delete_add_through_the_tool_does_not_crash(tmp_path):
    d, calc, chk = run(tmp_path)

    assert calc["only_in_one_file"] == []
    assert calc["newly_critical"] == [] and calc["dropped_critical"] == []
    assert {k: (v["forecast_finish"], v["slip_vs_baseline_cal"], v["slip_vs_baseline_wd"], v["margin_to_key_date_cal"])
            for k, v in calc["files"].items()} == {
        "rev02": ("2026-03-25", 0, 0, 36),
        "rev03": ("2026-04-01", 7, 5, 29),   # old A002 progress was ignored, so last month looks late
        "rev04": ("2026-03-26", 1, 1, 35),
    }
    assert calc["rev04_vs_rev03"] == {"cal": -6, "wd": -4}
    assert calc["key_milestone"] == "MS1" and calc["key_date"] == "2026-04-30"

    rows = {r["id"]: r for r in calc["activities"]}
    assert list(rows) == ["A001", "A002A", "A004", "MS1"]
    assert rows["A002A"]["wbs"] == "1.2 Drainage"          # current WBS after the move; the old 1.1 Works is not in the file
    assert rows["A002A"]["status_now"] == "cp"
    assert (rows["A002A"]["earlier_ef"], rows["A002A"]["this_ef"], rows["A002A"]["slip_cal"], rows["A002A"]["slip_wd"]) == (
        "2026-03-25", "2026-03-18", -7, -5)
    assert rows["A004"]["status_now"] == "ip"
    assert (rows["A004"]["earlier_ef"], rows["A004"]["this_ef"], rows["A004"]["slip_cal"]) == ("2026-04-01", "2026-03-26", -6)
    assert "A002" not in rows and "A003" not in rows         # deleted / old id never enter the comparison table

    assert calc["slip_by_wbs"] == []
    assert calc["main_wbs_for_new_slip"] is None
    assert [p["id"] for p in calc["driving_path"]] == ["A004", "MS1"]
    assert calc["largest_on_path"]["id"] == "A004" and calc["largest_on_path"]["slip_cal"] == -6
    assert calc["largest_on_path"]["remaining_wd_now"] == 4

    e3, e4 = calc["earned_schedule"]["rev03"], calc["earned_schedule"]["rev04"]
    assert (e3["elapsed_wd"], e3["planned_pct"], e3["earned_pct"], e3["es_wd"], e3["spi_t"], e3["sv_t_wd"]) == (
        10, "55.6", "27.8", 5.0, 0.5, -5.0)
    assert (e4["elapsed_wd"], e4["planned_pct"], e4["earned_pct"], e4["es_wd"], e4["spi_t"], e4["sv_t_wd"]) == (
        15, "83.3", "77.8", 14.0, 0.93, -1.0)

    assert {c["id"]: (c["status"], c["value"]) for c in calc["rule_checks"]} == {
        "finish_movement": ("pass", -4), "duration_grew": ("pass", 0),
        "not_started_late": ("pass", 0), "missed_tasks": ("pass", 0.0)}

    assert chk["missing_ids"] == [
        "rev03: progress row A002 is not in the logic file",
        "rev03: progress row A003 is not in the logic file",
    ]
    assert chk["actuals_after_data_date"] == []
    assert chk["out_of_sequence"] == {"rev03": [], "rev04": []}
    assert not [f for f in d["findings"] if f["title"].startswith("Rule failed")]
    # last month's ignored progress is a high input-check finding, not a crash
    assert any(f["title"] == "Input check" and "A002 is not in the logic file" in f["detail"] for f in d["findings"])
    assert any(f["title"] == "Input check" and "A003 is not in the logic file" in f["detail"] for f in d["findings"])
