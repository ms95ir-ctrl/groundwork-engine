"""Reproduces the synthetic demo numbers of spec PR #57 exactly."""
import importlib.util, json, pathlib

HERE = pathlib.Path(__file__).parent
_s = importlib.util.spec_from_file_location("mr_handover_calc", HERE / "calc.py")
calc = importlib.util.module_from_spec(_s); _s.loader.exec_module(calc)
D = json.loads((HERE / "fixtures" / "demo.json").read_text())
PACK = calc.build_pack(D["registers"], D["as_of"], D["expected_deliverables"], D["package"])


def test_overdue_and_sort():
    o = PACK["open_overdue"]
    assert [(r["id"], r["overdue_days"]) for r in o] == [("RCB-NCR-0014", 26), ("RCB-RFI-0061", 14), ("RCB-SUB-0077", 10)]


def test_ages():
    rows = PACK["open_overdue"] + PACK["open_no_due"]
    assert {r["id"]: r["age_days"] for r in rows} == {
        "RCB-NCR-0014": 48, "RCB-RFI-0061": 28, "RCB-SUB-0077": 24, "RCB-VOP-0008": 42, "RCB-EW-0003": 61}


def test_no_due_rows_have_no_overdue():
    assert [r["id"] for r in PACK["open_no_due"]] == ["RCB-EW-0003", "RCB-VOP-0008"]
    assert all(r["overdue_days"] is None for r in PACK["open_no_due"])


def test_counts():
    assert PACK["counts"] == {"open": 5, "overdue": 3, "no_due": 2, "pending_decision_no_due": 1,
                              "not_found": 1, "recently_closed": 1}


def test_recently_closed_rfi_0044():
    r = PACK["recently_closed"][0]
    assert r["id"] == "RCB-RFI-0044" and r["days_late"] == 0 and r["days_early"] == 1


def test_not_found():
    nf = PACK["not_found"][0]
    assert nf["item"].startswith("As-built sketch") and nf["result"] == "not found in the file as of 2026-06-15"


def test_dedupe_and_package_filter():
    regs = {"RFI": D["registers"]["RFI"] + D["registers"]["RFI"],
            "NCR": D["registers"]["NCR"] + [{**D["registers"]["NCR"][0], "id": "RCB-NCR-9", "package": "OTHER"}]}
    p = calc.build_pack(regs, D["as_of"], package="TW-P2")
    assert p["counts"]["open"] == 2 and p["counts"]["recently_closed"] == 1


def test_not_yet_due_is_not_overdue():
    regs = {"RFI": [{"id": "X-1", "title": "t", "status": "open", "issued": "2026-06-01", "due": "2026-06-15", "closed_on": None, "owner": "o", "package": "P"}]}
    p = calc.build_pack(regs, "2026-06-15")
    assert p["counts"]["overdue"] == 0 and p["open_not_yet_due"][0]["overdue_days"] is None


def test_quotes_verified_against_own_document():
    ok, bad = calc.verify_quotes(PACK, D["quotes"], D["documents"])
    assert len(ok) == 6 and not bad
    swapped = {**D["quotes"], "RCB-NCR-0014": D["quotes"]["RCB-SUB-0077"]}
    ok, bad = calc.verify_quotes(PACK, swapped, D["documents"])
    assert bad == [{"id": "RCB-NCR-0014", "reason": "cited text not in RCB-NCR-0014"}]


def test_cover_line():
    assert calc.cover_line(PACK["counts"], "TW-P2", "2026-06-15") == (
        "Package TW-P2, as of 2026-06-15. Counts (code): 5 open items, of which 3 overdue; "
        "1 pending decision with no due date; 1 expected document not found; 1 recently closed.")


def test_closure_supported_by_register_date():
    assert PACK["closure_unsupported"] == []
    assert PACK["recently_closed"][0]["register_date_supports_closure"] is True
    regs = {"RFI": [{**D["registers"]["RFI"][1], "closed_on": None},
                    {**D["registers"]["RFI"][1], "id": "R-FUT", "closed_on": "2026-07-01"}]}
    p = calc.build_pack(regs, D["as_of"])
    assert sorted((u["id"], u["reason"]) for u in p["closure_unsupported"]) == [
        ("R-FUT", "close date is after the as-of date"), ("RCB-RFI-0044", "no close date in the register")]
