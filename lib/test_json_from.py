"""lib.common.json_from: bare JSON, line-1 fences, and prose/fence wrappers (5 Dec)."""
import json

import pytest

from lib.common import json_from


OBJ = {"files": [{"source_id": "ENG-012", "date": "2026-02-12"}], "missing": []}
ARR = ["rev02 logic", "rev03 progress"]


def test_bare_object_and_array_unchanged():
    assert json_from(json.dumps(OBJ)) == OBJ
    assert json_from(json.dumps(ARR)) == ARR
    assert json_from("  true  ") is True
    assert json_from("null") is None


def test_line_1_fence_json_tag_and_plain_unchanged():
    body = json.dumps(OBJ, indent=2)
    assert json_from(f"```json\n{body}\n```") == OBJ
    assert json_from(f"```\n{body}\n```") == OBJ


def test_prose_lead_in_then_object():
    text = "Here is the output JSON:\n\n" + json.dumps(OBJ, indent=2)
    assert json_from(text) == OBJ


def test_prose_trailer_after_object():
    text = json.dumps(OBJ, indent=2) + "\n\nI hope this helps."
    assert json_from(text) == OBJ


def test_fence_after_prose():
    body = json.dumps(OBJ, indent=2)
    text = "Here is the output JSON:\n\n```\n" + body + "\n```\n"
    assert json_from(text) == OBJ
    text2 = "Here is the output in JSON format:\n\n```json\n" + body + "\n```\nThank you."
    assert json_from(text2) == OBJ


def test_braces_inside_strings_do_not_end_the_object():
    obj = {"note": 'she said "} {" and also [1]', "ok": True}
    text = "Lead-in.\n" + json.dumps(obj) + "\ntrailer"
    assert json_from(text) == obj


def test_two_top_level_objects_use_the_first():
    """Documented: the first complete value is used when more than one sits in the text."""
    text = '{"a": 1}{"b": 2}'
    assert json_from(text) == {"a": 1}
    assert json_from("prefix {\"a\": 1} suffix {\"b\": 2}") == {"a": 1}


def test_no_json_still_raises_json_decode_error():
    with pytest.raises(json.JSONDecodeError):
        json_from("Here is the output JSON: none was given.")
    with pytest.raises(json.JSONDecodeError):
        json_from("")
    with pytest.raises(json.JSONDecodeError):
        json_from("lead-in {\"a\": 1")  # unclosed: not a silent partial
    # the original error class and the same 'expecting value' path as json.loads
    with pytest.raises(json.JSONDecodeError):
        json.loads("Here is the output JSON: none was given.".strip())
