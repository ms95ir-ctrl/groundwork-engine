"""Schema versioning and migration for the SQLite store."""
from __future__ import annotations

import logging
import os
import sqlite3
import subprocess
import time
from pathlib import Path

import pytest

from engine.runner import Engine
from engine.store import SCHEMA_VERSION, SchemaVersionError, Store
from models.llm import Llm

ROOT = Path(__file__).resolve().parent.parent

# Pre-change schema (3ae1094): signoffs has no note/outcomes; findings has no fid/status;
# events uses an autoincrement id and a numeric ts. No schema_version table.
OLD_SIGNOFFS_SCHEMA = """
CREATE TABLE runs(id TEXT PRIMARY KEY, tool_id TEXT, input TEXT, status TEXT,
  next_step INTEGER DEFAULT 0, created REAL, updated REAL);
CREATE TABLE steps(run_id TEXT, idx INTEGER, step_id TEXT, kind TEXT, status TEXT,
  result TEXT, PRIMARY KEY(run_id, idx));
CREATE TABLE findings(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, step_id TEXT,
  severity TEXT, title TEXT, detail TEXT);
CREATE TABLE signoffs(run_id TEXT, step_id TEXT, question TEXT, shows TEXT, options TEXT,
  answer TEXT, answered REAL, PRIMARY KEY(run_id, step_id));
CREATE TABLE events(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, type TEXT,
  data TEXT, ts REAL);
"""


def _write_old_schema_db(path: Path) -> None:
    """Create a pre-change database with one run, sign-off, finding and event."""
    now = time.time()
    db = sqlite3.connect(path)
    db.executescript(OLD_SIGNOFFS_SCHEMA)
    db.execute(
        "INSERT INTO runs VALUES(?,?,?,?,0,?,?)",
        ("r-old", "demo.totals", '{"numbers": [1, 2]}', "waiting", now, now),
    )
    db.execute(
        "INSERT INTO steps VALUES(?,?,?,?,?,?)",
        ("r-old", 0, "sum", "code", "done", '{"sum": 3}'),
    )
    db.execute(
        "INSERT INTO signoffs VALUES(?,?,?,?,?,?,?)",
        ("r-old", "sign", "Accept the total?", '{"sum": 3}', '["Sign off", "Send back"]', None, None),
    )
    db.execute(
        "INSERT INTO findings(run_id,step_id,severity,title,detail) VALUES(?,?,?,?,?)",
        ("r-old", "sum", "info", "Legacy finding", "kept across the migration"),
    )
    db.execute(
        "INSERT INTO events(run_id,type,data,ts) VALUES(?,?,?,?)",
        ("r-old", "run.started", '{"hello": 1}', now),
    )
    db.commit()
    db.close()


def test_old_schema_db_opens_and_migrates(tmp_path, caplog):
    path = tmp_path / "old.db"
    _write_old_schema_db(path)
    caplog.set_level(logging.INFO, logger="engine.store")
    store = Store(path)
    assert store.schema_version() == SCHEMA_VERSION
    cols = {r["name"] for r in store._db.execute("PRAGMA table_info(signoffs)").fetchall()}
    assert {"note", "outcomes"} <= cols
    run = store.get_run("r-old")
    assert run is not None and run["tool_id"] == "demo.totals" and run["input"] == {"numbers": [1, 2]}
    so = store.signoffs("r-old")
    assert len(so) == 1 and so[0]["question"] == "Accept the total?" and so[0]["outcomes"] == {}
    findings = store.findings("r-old")
    assert findings[0]["id"] == "f1" and findings[0]["title"] == "Legacy finding" and findings[0]["status"] == "Open"
    ev = store.events("r-old")
    assert ev[0]["type"] == "run.started" and ev[0]["hello"] == 1 and ev[0]["seq"] == 1
    assert "Migrating" in caplog.text and str(SCHEMA_VERSION) in caplog.text
    # A second open is a no-op (already at the current version)
    store._db.close()
    store2 = Store(path)
    assert store2.schema_version() == SCHEMA_VERSION
    assert store2.get_run("r-old")["id"] == "r-old"


def test_fresh_db_gets_current_schema_version(tmp_path):
    store = Store(tmp_path / "fresh.db")
    assert store.schema_version() == SCHEMA_VERSION
    row = store._db.execute("SELECT version FROM schema_version").fetchone()
    assert row[0] == SCHEMA_VERSION


def test_newer_than_known_schema_version_raises(tmp_path):
    path = tmp_path / "newer.db"
    store = Store(path)
    store._set_version(SCHEMA_VERSION + 7)
    store._db.commit()
    store._db.close()
    with pytest.raises(SchemaVersionError, match="only knows version"):
        Store(path)


def test_demo_run_works_on_migrated_db(tmp_path):
    path = tmp_path / "old.db"
    _write_old_schema_db(path)
    store = Store(path)
    assert store.get_run("r-old") is not None
    eng = Engine(store, Llm(mode="mock", cost_log=tmp_path / "c.jsonl"))
    rid = eng.start("demo.totals", {"numbers": [12, 30, 58]})
    run = eng.execute(rid)
    assert run["status"] == "waiting"
    so = eng.detail(rid)["signoffs"][0]
    assert so["shows"]["sum"] == 100
    run = eng.resume(rid, "Sign off")
    assert run["status"] == "done"
    # The pre-migration run is still there
    assert {r["id"] for r in store.list_runs()} >= {"r-old", rid}


def test_demo_sh_uses_temp_dir_unless_groundwork_data_is_set(tmp_path, monkeypatch):
    """demo.sh (and therefore make demo) uses mktemp -d unless GROUNDWORK_DATA is already set."""
    script = (ROOT / "demo.sh").read_text()
    # Stop after the data-dir echo; do not start the dummy run or the server.
    cut = []
    for line in script.splitlines(True):
        cut.append(line)
        if line.startswith('echo "GROUNDWORK_DATA='):
            cut.append("exit 0\n")
            break
    else:
        raise AssertionError("demo.sh does not echo GROUNDWORK_DATA")
    truncated = tmp_path / "demo-prefix.sh"
    truncated.write_text("".join(cut))

    env = {k: v for k, v in os.environ.items() if k != "GROUNDWORK_DATA"}
    env["TMPDIR"] = str(tmp_path / "tmp")
    (tmp_path / "tmp").mkdir()
    p = subprocess.run(["sh", str(truncated)], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    line = next(l for l in p.stdout.splitlines() if l.startswith("GROUNDWORK_DATA="))
    used = Path(line.split("=", 1)[1])
    assert used.is_dir() and used.parent == tmp_path / "tmp"

    given = tmp_path / "given"
    given.mkdir()
    env["GROUNDWORK_DATA"] = str(given)
    p = subprocess.run(["sh", str(truncated)], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    line = next(l for l in p.stdout.splitlines() if l.startswith("GROUNDWORK_DATA="))
    assert line.split("=", 1)[1] == str(given)
