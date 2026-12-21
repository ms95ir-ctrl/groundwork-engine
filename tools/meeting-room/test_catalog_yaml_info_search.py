"""My four catalog YAMLs (meeting-room x3, planner look-ahead) must parse and carry the required keys."""
import pathlib
import pytest
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
FILES = [ROOT / "catalog/meeting-room" / f"{n}.yaml" for n in ("decision-trail", "handover-pack", "minutes-action-tracker")] + \
        [ROOT / "catalog/planner/three-week-look-ahead.yaml"]


@pytest.mark.parametrize("f", FILES, ids=lambda f: f.stem)
def test_yaml_parses(f):
    d = yaml.safe_load(f.read_text())
    for k in ("id", "name", "department", "signoff_by", "status", "spec", "inputs", "outputs", "steps", "signoffs", "findings", "assumptions"):
        assert k in d, k
    assert all(s["kind"] in ("code", "agent", "human") for s in d["steps"])
