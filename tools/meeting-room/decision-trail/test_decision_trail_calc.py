"""Reproduces the synthetic demo numbers of spec PR #56 exactly."""
import importlib.util, json, pathlib

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_trail_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s); _s.loader.exec_module(calc)
D = json.loads((HERE / "fixtures" / "demo.json").read_text())
T = calc.build_trail(D["documents"], D["classification"], D["as_of"])


def test_ages_and_order():
    assert [(r["date"], r["age_days"], r["id"]) for r in T["rows"]] == [
        ("2026-03-03", 104, "RCB-EML-0142"), ("2026-03-10", 97, "RCB-MOM-0009"),
        ("2026-03-12", 95, "RCB-EML-0160"), ("2026-03-20", 87, "RCB-REG-SUB-044"),
        ("2026-03-25", 82, "RCB-EML-0188")]


def test_counts():
    assert T["counts"] == {"documents": 5, "in_principle": 1, "accepted_ms": 1, "instructions": 0,
                           "statements_of_intent": 1, "not_found": 1}
    assert (T["days_since_in_principle"], T["days_since_ms_accepted"]) == (97, 87)


def test_written_instruction_not_found():
    assert T["not_found"] == [{"class": "instruction", "label": "Written instruction", "result": "not found"}]
    assert T["contradiction"] is True and not T["failed"]


def test_class_labels():
    assert [r["class_label"] for r in T["rows"]] == [
        "Proposal", "In-principle agreement, qualified", "Qualification / request",
        "Submittal accepted", "Statement of intent, not an instruction"]


def test_failed_quote_flagged_not_kept():
    bad = [dict(c) for c in D["classification"]]
    bad[0]["quote"] = bad[1]["quote"]   # quote from another document
    t = calc.build_trail(D["documents"], bad, D["as_of"])
    assert t["failed"] == [{"id": "RCB-EML-0142", "reason": "cited text not in RCB-EML-0142"}]
    assert t["counts"]["documents"] == 4


def test_instruction_present_clears_not_found():
    docs = D["documents"] + [{"id": "RCB-SI-001", "date": "2026-04-01", "kind": "instruction", "text": "Omit the soffit access scaffold at Pier 2."}]
    cl = D["classification"] + [{"id": "RCB-SI-001", "class": "instruction", "quote": "Omit the soffit access scaffold at Pier 2."}]
    t = calc.build_trail(docs, cl, D["as_of"])
    assert t["not_found"] == [] and t["counts"]["instructions"] == 1 and t["contradiction"] is False


def test_dedupe():
    t = calc.build_trail(D["documents"] * 2, D["classification"] * 2, D["as_of"])
    assert t["counts"]["documents"] == 5


def test_counts_line():
    assert calc.counts_line(T).startswith("Counts (code): 5 documents on the trail, 1 in-principle agreement, 1 accepted method statement, 0 written instructions, 1 statement of intent. Days since the in-principle agreement: 97.")


def test_missing_sources_flag():
    assert T["missing_sources"] == ["instruction"]          # demo has minutes and mail, no instruction
    only_mail = [d for d in D["documents"] if d["kind"] == "email"]
    cl = [c for c in D["classification"] if c["id"] in {d["id"] for d in only_mail}]
    t = calc.build_trail(only_mail, cl, D["as_of"])
    assert t["missing_sources"] == ["instruction", "minutes"]
    only_min = [d for d in D["documents"] if d["kind"] == "minutes"]
    t = calc.build_trail(only_min, [c for c in D["classification"] if c["id"] == "RCB-MOM-0009"], D["as_of"])
    assert t["missing_sources"] == ["instruction", "mail"]
