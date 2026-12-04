"""api/app.py serves ui/dist at / when it exists, and never shadows /api/*."""
from fastapi.testclient import TestClient

import api.app as appmod
from api.app import create_app
from engine.runner import Engine
from engine.store import Store
from models.llm import Llm


def _engine(tmp_path):
    return Engine(Store(tmp_path / "e.db"), Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))


def test_dist_is_served_and_api_still_wins(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>war room</html>")
    monkeypatch.setattr(appmod, "UI_DIST", dist)
    c = TestClient(create_app(_engine(tmp_path), sync=True))
    assert "war room" in c.get("/").text
    assert c.get("/api/health").json()["ok"] is True


def test_no_dist_means_api_only(tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "UI_DIST", tmp_path / "missing")
    c = TestClient(create_app(_engine(tmp_path), sync=True))
    assert c.get("/api/health").status_code == 200
    assert c.get("/").status_code == 404
