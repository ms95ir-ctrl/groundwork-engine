"""Catalog schema test. Every catalog/*/*.yaml must:
  parse with no null keys; have id, department, title and purpose; give every input a desc;
  give every step a non-empty string title; give every human step a signoff with `by` and `options`.

The loader normalises the shapes seats use today (signoff / signoffs / signoff_options / signoff_by, and
options in a step's `options` or its `note: "options: A / B"`), so all are accepted now.
`name` is accepted as the title; `summary` / `line` as purpose (deprecated aliases, they warn).
Other seats own these YAMLs and are not edited here. Known failures are listed per tool in XFAIL
(strict: each entry must be removed as soon as its seat fixes the YAML).
"""
import re
import warnings
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "catalog").glob("*/*.yaml"))
PURPOSE_ALIASES = ("summary", "line")  # deprecated

# (check, tool id) -> reason naming the owning seat. strict xfail.
XFAIL: dict[tuple[str, str], str] = {
    # empty: all six earlier entries (monthly-update-review purpose, 3 site-gate purposes,
    # programme-quality-check input desc, minutes-action-tracker chair_12_1 options) are fixed.
}


def _tid(f: Path) -> str:
    return f"{f.parent.name}.{f.stem}"


def null_keys(node, path="") -> list[str]:
    bad = []
    if isinstance(node, dict):
        for k, v in node.items():
            if k is None:
                bad.append(path or "<root>")
            bad += null_keys(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            bad += null_keys(v, f"{path}[{i}]")
    return bad


def _options_from_note(note) -> list[str]:
    m = re.match(r"\s*options:\s*(.+)$", str(note or ""))
    return [o.strip() for o in m.group(1).split("/") if o.strip()] if m else []


def load(f: Path) -> dict:
    """Parse and normalise one catalog file."""
    raw = yaml.safe_load(f.read_text())
    n = {"raw": raw, "file": f}
    n["id"] = raw.get("id")
    n["department"] = raw.get("department")
    n["title"] = raw.get("title") or raw.get("name")
    purpose = raw.get("purpose")
    if not purpose:
        for a in PURPOSE_ALIASES:
            if raw.get(a):
                warnings.warn(f"{_tid(f)}: `{a}` used as purpose (deprecated alias)")
                purpose = raw[a]
                break
    n["purpose"] = purpose
    inputs = []
    for i in raw.get("inputs") or []:
        if isinstance(i, dict) and "desc" in i:
            inputs.append((i.get("id") or i.get("name"), i["desc"]))
        elif isinstance(i, dict) and len(i) == 1:  # {input_id: "description"}
            (k, v), = i.items()
            inputs.append((k, v))
        else:
            inputs.append((i.get("id") if isinstance(i, dict) else str(i), None))
    n["inputs"] = inputs
    n["steps"] = [(s.get("id"), s.get("title"), s.get("kind")) for s in raw.get("steps") or []]
    # sign-off shapes -> {step_id or None: {"by": ..., "options": [...]}}
    so_by_step, default = {}, {}
    sig = raw.get("signoff")
    if isinstance(sig, dict):
        default = {"by": sig.get("by"), "options": sig.get("options")}
    sigs = raw.get("signoffs")
    if isinstance(sigs, list):
        for s in sigs:
            so_by_step[s.get("step")] = {"by": s.get("by") or s.get("who"), "options": s.get("options")}
    elif isinstance(sigs, dict):
        for k, s in sigs.items():
            so_by_step[k] = {"by": s.get("by") or s.get("who"), "options": s.get("options")}
    if not default.get("options") and raw.get("signoff_options"):
        default["options"] = raw["signoff_options"]
    if not default.get("by") and raw.get("signoff_by"):
        default["by"] = raw["signoff_by"]
    humans = []
    for s in raw.get("steps") or []:
        if s.get("kind") != "human":
            continue
        so = dict(default)
        so.update({k: v for k, v in so_by_step.get(s.get("id"), {}).items() if v})
        so["by"] = so.get("by") or raw.get("signoff_by")
        so["options"] = so.get("options") or s.get("options") or _options_from_note(s.get("note"))
        humans.append((s.get("id"), so))
    n["humans"] = humans
    return n


def _params(check):
    out = []
    for f in FILES:
        marks = []
        reason = XFAIL.get((check, _tid(f)))
        if reason:
            marks.append(pytest.mark.xfail(strict=True, reason=reason))
        out.append(pytest.param(f, id=_tid(f), marks=marks))
    return out


def test_there_are_18_catalog_files():
    assert len(FILES) == 18


@pytest.mark.parametrize("f", _params("null_keys"))
def test_parses_with_no_null_keys(f):
    raw = yaml.safe_load(f.read_text())
    assert isinstance(raw, dict)
    assert null_keys(raw) == []


@pytest.mark.parametrize("f", _params("keys"))
def test_has_id_department_title(f):
    n = load(f)
    assert n["id"] == _tid(f)
    assert n["department"] == f.parent.name
    assert isinstance(n["title"], str) and n["title"].strip()


@pytest.mark.parametrize("f", _params("purpose"))
def test_has_purpose(f):
    p = load(f)["purpose"]
    assert isinstance(p, str) and p.strip()


@pytest.mark.parametrize("f", _params("input_desc"))
def test_every_input_has_desc(f):
    for iid, desc in load(f)["inputs"]:
        assert isinstance(desc, str) and desc.strip(), f"input {iid} has no desc"


@pytest.mark.parametrize("f", _params("step_titles"))
def test_every_step_has_a_title(f):
    steps = load(f)["steps"]
    assert steps
    for sid, title, kind in steps:
        assert isinstance(title, str) and title.strip(), f"step {sid} has no title"
        assert kind in ("code", "agent", "human"), f"step {sid} kind {kind!r}"


@pytest.mark.parametrize("f", _params("signoffs"))
def test_every_human_step_has_signoff_by_and_options(f):
    humans = load(f)["humans"]
    assert humans, "no human step"
    for sid, so in humans:
        assert isinstance(so["by"], str) and so["by"].strip(), f"{sid}: no signoff by"
        assert so["options"] and all(isinstance(o, str) and o for o in so["options"]), f"{sid}: no options"


def test_loader_accepts_the_four_signoff_shapes(tmp_path):
    def mk(extra):
        p = tmp_path / "x.yaml"
        p.write_text(yaml.safe_dump({"id": "d.x", "department": "d", "name": "X", "purpose": "p",
                                     "steps": [{"id": "h", "title": "H", "kind": "human"}], **extra}))
        return load(p)["humans"][0][1]
    assert mk({"signoff": {"by": "A", "options": ["o"]}}) == {"by": "A", "options": ["o"]}
    assert mk({"signoffs": [{"step": "h", "who": "B", "options": ["p"]}]})["by"] == "B"
    assert mk({"signoff_options": ["q"], "signoff_by": "C"}) == {"by": "C", "options": ["q"]}
    assert mk({"signoff_by": "D"})["options"] == []
    assert null_keys({None: 1, "a": [{None: 2}]}) == ["<root>", "/a[0]"]
