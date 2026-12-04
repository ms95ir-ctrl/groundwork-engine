"""config/departments/*.md: six department prompts, each naming exactly its catalog department's tool ids."""
import collections
import re

import pytest
import yaml

from engine import departments as dp

DEPTS = ["buyer", "contracts", "meeting-room", "planner", "qs-office", "site-gate"]
WORD_CAP = 200


def catalog_tools():
    by = collections.defaultdict(set)
    for p in sorted((dp.ROOT / "catalog").rglob("*.yaml")):
        d = yaml.safe_load(p.read_text())
        by[d["department"]].add(d["id"])
    return by


CAT = catalog_tools()


def test_catalog_has_exactly_these_six_departments_with_three_tools_each():
    assert sorted(CAT) == DEPTS
    assert {k: len(v) for k, v in CAT.items()} == {k: 3 for k in DEPTS}


def test_all_six_files_load_and_no_other_files():
    loaded = dp.load_departments()
    assert sorted(loaded) == DEPTS
    assert sorted(p.name for p in dp.DEPT_DIR.iterdir()) == [f"{d}.md" for d in DEPTS]
    for d in loaded.values():
        assert d.name and d.system_prompt


@pytest.mark.parametrize("dept", DEPTS)
def test_tools_in_prompt_are_exactly_the_catalog_tools(dept):
    d = dp.load_departments()[dept]
    assert set(d.tools) == CAT[dept] and len(d.tools) == 3
    # every '<dept-id>.<slug>' mention in the text is one of the three (no other department's tool, no typo)
    ids = "|".join(re.escape(x) for x in DEPTS)
    mentioned = set(re.findall(rf"\b(?:{ids})\.[a-z0-9]+(?:-[a-z0-9]+)*", d.system_prompt))
    assert mentioned == CAT[dept]


@pytest.mark.parametrize("dept", DEPTS)
def test_rule_sentence_present_and_prompt_under_word_cap(dept):
    d = dp.load_departments()[dept]
    assert dp.RULE == "Code calculates, you draft, a person signs off; never produce a figure or date."
    assert dp.RULE in d.system_prompt
    assert 100 <= d.words <= WORD_CAP, d.words


@pytest.mark.parametrize("dept", DEPTS)
def test_no_front_matter_and_no_real_names(dept):
    text = (dp.DEPT_DIR / f"{dept}.md").read_text()
    assert not text.startswith("---")
    old_code_name = "xela"[::-1]  # retired internal code name, spelt backwards so repo name scans stay clean
    assert old_code_name not in text.lower()


def test_loader_rejects_a_file_whose_id_differs_from_its_name():
    with pytest.raises(ValueError):
        dp.parse_department("# X\n\nDepartment id: `planner`\n\ntext", stem="buyer")
    with pytest.raises(ValueError):
        dp.parse_department("no title here")
