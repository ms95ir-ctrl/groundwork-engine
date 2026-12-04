"""Reproduces spec 02's synthetic demo numbers exactly (PR #68, specs/planner/programme-quality-check.md)."""
import importlib.util
import pathlib
import re

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("planner_qc_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(calc)

SPEC = next(p for p in HERE.parents if (p / "specs" / "planner").exists()) / "specs/planner/programme-quality-check.md"
SPEC_TEXT = SPEC.read_text(encoding="utf-8")
RES = calc.run_fixture()
BY = {c["id"]: c for c in RES["checks"]}


def test_headline_numbers():
    assert RES["recomputed_finish"] == "2026-07-29"
    assert RES["margin_calendar_days"] == -61
    assert RES["longest_path"] == ["A001", "A002", "A003", "A004", "A005", "A009", "A010", "A011", "MS12"]
    assert (RES["failed"], RES["tested"]) == (9, 10)
    assert RES["headline"] == "9 of 10 checks failed. Recommend: return."


def test_spec_states_same_headline():
    assert "Recomputed early finish: **2026-07-29**" in SPEC_TEXT
    assert "**-61 calendar days**" in SPEC_TEXT
    assert "Checks failed: **9 / 10**" in SPEC_TEXT


def test_metric_table_matches_spec():
    rows = re.findall(r"^\| (\w+) \| ([^|]+) \| ([\d.]+) \| ([^|]*) \| (\d+) \| (pass|fail) \|$", SPEC_TEXT, re.M)
    assert len(rows) == 10
    for cid, title, val, unit, limit, status in rows:
        c = BY[cid]
        assert c["title"] == title.strip()
        assert f"{c['value']:g}" == val, cid
        assert c["unit"] == unit.strip()
        assert f"{c['limit']:g}" == limit
        assert c["status"] == status, cid


def test_finding_texts_match_spec():
    found = re.findall(r"^- \*\*\[(PASS|FAIL)\] (\w+):\*\* (.+)$", SPEC_TEXT, re.M)
    assert len(found) == 10
    for status, cid, text in found:
        if cid == "critical_path_test":
            assert BY[cid]["text"] == text
            continue
        assert BY[cid]["status"] == status.lower()
        assert BY[cid]["text"] == text, cid


def test_float_values():
    f = RES["float"]
    assert (f["A001"], f["A006"], f["A008"], f["A010"], f["MS12"]) == (-42, -20, -19, -43, -43)
    assert (f["A013"], f["A014"], f["A015"]) == (54, 104, 88)


def test_critical_path_test_pinned_by_mso():
    c = RES["critical_path_test"]
    assert (c["activity"], c["delay"], c["moved"], c["new_finish"], c["ok"]) == ("A001", 10, 0, "2026-07-29", False)


def test_draft_comment_list_matches_spec():
    got = [(d["n"], d["check"], ", ".join(d["ids"])) for d in RES["draft_comments"]]
    assert got == [(1, "logic_missing", "A014, A015"), (2, "open_ends", "A014, A015"),
                   (3, "leads", "A005→A007"), (4, "lags", "A004→A006"),
                   (5, "hard_constraints", "A010, MS12"), (6, "high_float", "A013, A014, A015"),
                   (7, "negative_float", "A001, A002, A003, A004, A005, A006, A008, A009, A010, A011, MS12"),
                   (8, "high_duration", "A005"), (9, "critical_path_test", "A001")]


def test_calendar_is_monday_to_friday():
    from datetime import date
    cpm = calc.cpm
    c = cpm.make_calendar([0, 8, 8, 8, 8, 8, 0], cpm.pd("2026-01-01"), 400)
    assert c.date(c.cnt(cpm.pd("2026-03-06") + 1)) == cpm.pd("2026-03-09")  # Fri + 1 wd = Mon
    assert c.next(cpm.pd("2026-03-07")) == c.next(cpm.pd("2026-03-09"))
    assert "b7b48700b469b243ad09eba49f927ceabbd1e85e" in cpm.__doc__ and "lib/cpm.py" in str(cpm.__file__).replace("\\", "/")


def test_output_keeps_disclaimers():
    assert "not verified against P6" in RES["disclaimer"]
    assert "paid DCMA manual was not bought" in RES["threshold_note"]
    assert "researched summary" in RES["threshold_note"]


def test_catalog_yaml_parses_and_matches_tool():
    import yaml
    d = yaml.safe_load((HERE.parents[2] / "catalog/planner/programme-quality-check.yaml").read_text())
    assert d["id"] == "planner.programme-quality-check" and d["department"] == "planner" and d["star"] is True
    assert [s["id"] for s in d["steps"]] == ["get-data", "normalise", "study", "thresholds", "calculate",
                                             "check", "output", "display", "signoff", "record"]
    assert any(a.startswith("ASSUMPTION:") for a in d["assumptions"])
    assert any("not verified against P6" in a for a in d["assumptions"])
