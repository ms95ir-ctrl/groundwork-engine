"""SQLite persistence: runs, steps, findings, sign-offs, events."""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger("engine.store")

# First versioned schema (the current tables). Unversioned files are treated as 0 and migrated.
SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, tool_id TEXT, input TEXT, status TEXT,
  next_step INTEGER DEFAULT 0, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS steps(run_id TEXT, idx INTEGER, step_id TEXT, kind TEXT, status TEXT,
  result TEXT, PRIMARY KEY(run_id, idx));
CREATE TABLE IF NOT EXISTS findings(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, fid TEXT, step_id TEXT,
  severity TEXT, title TEXT, detail TEXT, status TEXT DEFAULT 'Open', code TEXT);
CREATE TABLE IF NOT EXISTS signoffs(run_id TEXT, step_id TEXT, question TEXT, shows TEXT, options TEXT,
  answer TEXT, answered REAL, note TEXT, outcomes TEXT, PRIMARY KEY(run_id, step_id));
CREATE TABLE IF NOT EXISTS events(run_id TEXT, seq INTEGER, type TEXT, data TEXT, ts TEXT,
  PRIMARY KEY(run_id, seq));
CREATE TABLE IF NOT EXISTS routes(id TEXT PRIMARY KEY, text TEXT, tool_id TEXT, department TEXT,
  reason TEXT, source TEXT, run_id TEXT, created REAL);
CREATE TABLE IF NOT EXISTS handover_notes(run_id TEXT, seq INTEGER, src TEXT, dst TEXT, fallback INTEGER,
  rejected TEXT, reason TEXT, retried INTEGER DEFAULT 0, retry_rejected TEXT, retry_reason TEXT,
  PRIMARY KEY(run_id, seq));
CREATE TABLE IF NOT EXISTS step_checks(run_id TEXT, step_id TEXT, verified INTEGER, unsupported TEXT, retried INTEGER,
  llm_mode TEXT, llm_mode_reason TEXT, PRIMARY KEY(run_id, step_id));
CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, project_id TEXT, pm_id TEXT, prompt TEXT, plan TEXT, created REAL);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, plan_id TEXT, project_id TEXT, status TEXT, job TEXT,
  created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
"""


class SchemaVersionError(RuntimeError):
    """The database schema cannot be used as-is (newer than this engine, or a migration failed)."""


class Store:
    def __init__(self, path: str | Path = "data/engine.db"):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(self.path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.executescript(SCHEMA)
            self._migrate()
            if "findings" in self._tables():  # optional machine code on a finding; idempotent, older files gain the column
                self._add_column("findings", "code", "TEXT")
                self._db.commit()
            if "step_checks" in self._tables():  # live→mock badge on a step; idempotent
                self._add_column("step_checks", "llm_mode", "TEXT")
                self._add_column("step_checks", "llm_mode_reason", "TEXT")
                self._db.commit()
            self._handover_notes_columns()
            self._db.commit()

    def schema_version(self) -> int:
        row = self._db.execute("SELECT MAX(version) FROM schema_version").fetchone()
        return int(row[0]) if row and row[0] is not None else 0

    def _set_version(self, ver: int) -> None:
        self._db.execute("DELETE FROM schema_version")
        self._db.execute("INSERT INTO schema_version(version) VALUES(?)", (ver,))

    def _tables(self) -> set[str]:
        return {r[0] for r in self._db.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _columns(self, table: str) -> list[str]:
        return [r[1] for r in self._db.execute(f"PRAGMA table_info({table})").fetchall()]

    def _add_column(self, table: str, name: str, decl: str) -> bool:
        if name in self._columns(table):
            return False
        self._db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
        log.info("Added column %s.%s on %s", table, name, self.path)
        return True

    def _migrate(self) -> None:
        ver = self.schema_version()
        if ver > SCHEMA_VERSION:
            raise SchemaVersionError(
                f"Database {self.path} has schema version {ver}, but this engine only knows version "
                f"{SCHEMA_VERSION}. Upgrade the engine, or set GROUNDWORK_DATA to a new directory "
                "and start with a fresh database."
            )
        if ver == SCHEMA_VERSION:
            return
        log.info("Migrating %s from schema version %s to %s", self.path, ver, SCHEMA_VERSION)
        try:
            self._db.execute("BEGIN")
            self._apply_migrations()
            self._set_version(SCHEMA_VERSION)
            self._db.commit()
        except SchemaVersionError:
            self._db.rollback()
            raise
        except Exception as e:
            try:
                self._db.rollback()
            except sqlite3.Error:
                pass
            raise SchemaVersionError(
                f"Could not migrate {self.path} to schema version {SCHEMA_VERSION}: {e}. "
                "Back up the file, then either repair it or set GROUNDWORK_DATA to a new "
                "directory and start with a fresh database."
            ) from e
        log.info("Migration of %s complete; schema version is now %s", self.path, SCHEMA_VERSION)

    def _apply_migrations(self) -> None:
        """Bring a missing or older database up to SCHEMA_VERSION. Existing runs are kept where possible."""
        tables = self._tables()
        # signoffs: note (81bf267), then outcomes (09b5c12). ADD COLUMN is safe; order matches SCHEMA.
        if "signoffs" in tables:
            self._add_column("signoffs", "note", "TEXT")
            self._add_column("signoffs", "outcomes", "TEXT")
        # findings: fid and status were added after the first schema
        if "findings" in tables:
            self._add_column("findings", "fid", "TEXT")
            self._add_column("findings", "status", "TEXT DEFAULT 'Open'")
            self._db.execute("UPDATE findings SET fid = 'f' || id WHERE fid IS NULL OR fid = ''")
            self._db.execute("UPDATE findings SET status = 'Open' WHERE status IS NULL OR status = ''")
        # events: PK and ts type changed; cannot ALTER, so copy then replace
        if "events" in tables:
            self._migrate_events()

    def _migrate_events(self) -> None:
        cols = self._columns("events")
        if "seq" in cols and "id" not in cols:
            return
        n = self._db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        log.warning(
            "Rebuilding events table in %s (old schema used an autoincrement id and a numeric ts); "
            "%s existing event row(s) will be copied with id as seq.",
            self.path, n,
        )
        self._db.execute(
            "CREATE TABLE events__new(run_id TEXT, seq INTEGER, type TEXT, data TEXT, ts TEXT, "
            "PRIMARY KEY(run_id, seq))"
        )
        has_id = "id" in cols
        for row in self._db.execute("SELECT * FROM events").fetchall():
            r = dict(row)
            seq = r["id"] if has_id else r.get("seq")
            if seq is None:
                raise SchemaVersionError(
                    f"{self.path}: events row has neither id nor seq; cannot migrate. "
                    "Set GROUNDWORK_DATA to a new directory or restore a backup."
                )
            ts = _event_ts(r.get("ts"))
            typ, run_id, raw = r.get("type"), r.get("run_id"), r.get("data")
            try:
                payload = json.loads(raw) if raw else {}
                if not isinstance(payload, dict):
                    payload = {"data": payload}
            except (TypeError, json.JSONDecodeError):
                payload = {"data": raw}
            ev = {**payload, "type": typ, "run_id": run_id, "seq": seq, "ts": ts}
            self._db.execute(
                "INSERT INTO events__new VALUES(?,?,?,?,?)",
                (run_id, seq, typ, json.dumps(ev, default=str), ts),
            )
        self._db.execute("DROP TABLE events")
        self._db.execute("ALTER TABLE events__new RENAME TO events")

    def _x(self, sql, args=()):
        with self._lock:
            cur = self._db.execute(sql, args)
            self._db.commit()
            return cur

    def _all(self, sql, args=()):
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args).fetchall()]

    # runs
    def create_run(self, run_id, tool_id, input_):
        now = time.time()
        self._x("INSERT INTO runs VALUES(?,?,?,?,0,?,?)", (run_id, tool_id, json.dumps(input_), "queued", now, now))

    def set_run(self, run_id, **kw):
        kw["updated"] = time.time()
        cols = ",".join(f"{k}=?" for k in kw)
        self._x(f"UPDATE runs SET {cols} WHERE id=?", (*kw.values(), run_id))

    def get_run(self, run_id):
        r = self._all("SELECT * FROM runs WHERE id=?", (run_id,))
        if not r:
            return None
        r = r[0]
        r["input"] = json.loads(r["input"])
        return r

    # plans (R4): the project manager's plan for a prompt on a project (engine/plan.py)
    def save_plan(self, plan: dict):
        self._x("INSERT INTO plans(id, project_id, pm_id, prompt, plan, created) VALUES(?,?,?,?,?,?)",
                (plan["id"], plan["project_id"], plan["pm"]["id"], plan["prompt"], json.dumps(plan), plan["created"]))

    def get_plan(self, plan_id: str):
        r = self._all("SELECT plan FROM plans WHERE id=?", (plan_id,))
        return json.loads(r[0]["plan"]) if r else None

    # jobs (R5): a plan being carried out (engine/job.py); the whole state is one JSON document
    def save_job(self, job: dict):
        self._x("INSERT INTO jobs(id, plan_id, project_id, status, job, created, updated) VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET status=excluded.status, job=excluded.job, updated=excluded.updated",
                (job["id"], job["plan_id"], job["project_id"], job["status"], json.dumps(job, default=str),
                 job["created"], time.time()))

    def get_job(self, job_id: str):
        r = self._all("SELECT job FROM jobs WHERE id=?", (job_id,))
        return json.loads(r[0]["job"]) if r else None

    def list_jobs(self, project_id: str | None = None):
        sql, args = "SELECT id, plan_id, project_id, status, created, updated FROM jobs", ()
        if project_id:
            sql, args = sql + " WHERE project_id=?", (project_id,)
        return self._all(sql + " ORDER BY created", args)

    # routes (A1): one Coordinator pick per request; a run can be started from it once
    def save_route(self, route_id, text, tool_id, department, reason, source):
        self._x("INSERT INTO routes(id, text, tool_id, department, reason, source, run_id, created) "
                "VALUES(?,?,?,?,?,?,NULL,?)", (route_id, text, tool_id, department, reason, source, time.time()))

    def get_route(self, route_id):
        r = self._all("SELECT * FROM routes WHERE id=?", (route_id,))
        return r[0] if r else None

    def link_route(self, route_id, run_id):
        self._x("UPDATE routes SET run_id=? WHERE id=?", (run_id, route_id))

    def route_for_run(self, run_id):
        r = self._all("SELECT * FROM routes WHERE run_id=?", (run_id,))
        return r[0] if r else None

    # A3 handover notes: kept beside the agent.handover event (same seq), never in its {from,to,text} payload
    def _handover_notes_columns(self):
        # files made earlier on 4 Dec have the first four note columns only; additive, idempotent
        for name, decl in (("retried", "INTEGER DEFAULT 0"), ("retry_rejected", "TEXT"), ("retry_reason", "TEXT")):
            self._add_column("handover_notes", name, decl)

    def save_handover_note(self, run_id, seq, src, dst, fallback, rejected=None, reason=None, *, retried=False,
                           retry_rejected=None, retry_reason=None):
        with self._lock:
            self._x("INSERT OR REPLACE INTO handover_notes(run_id, seq, src, dst, fallback, rejected, reason, retried, "
                    "retry_rejected, retry_reason) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (run_id, seq, src, dst, 1 if fallback else 0, rejected, reason, 1 if retried else 0,
                     retry_rejected, retry_reason))

    def handover_notes(self, run_id):
        rows = self._all("SELECT * FROM handover_notes WHERE run_id=? ORDER BY seq", (run_id,))
        for r in rows:
            r["fallback"] = bool(r["fallback"])
            r["retried"] = bool(r["retried"])
        return rows

    def list_runs(self):
        return self._all("SELECT id, tool_id, status, created FROM runs ORDER BY created DESC")

    # steps
    def save_step(self, run_id, idx, step_id, kind, status, result=None):
        self._x("INSERT OR REPLACE INTO steps VALUES(?,?,?,?,?,?)",
                (run_id, idx, step_id, kind, status, json.dumps(result, default=str)))

    def clear_steps(self, run_id):
        self._x("DELETE FROM steps WHERE run_id=?", (run_id,))
        self._x("DELETE FROM signoffs WHERE run_id=?", (run_id,))
        self._x("DELETE FROM step_checks WHERE run_id=?", (run_id,))

    def save_check(self, run_id, step_id, chk):
        """Figure-check verdict of an agent step, plus optional live→mock fields (docs/api/llm-mode.md)."""
        self._x("INSERT OR REPLACE INTO step_checks(run_id, step_id, verified, unsupported, retried, "
                "llm_mode, llm_mode_reason) VALUES(?,?,?,?,?,?,?)",
                (run_id, step_id, int(bool(chk["verified"])), json.dumps(chk["unsupported_figures"]),
                 int(bool(chk["retried"])), chk.get("llm_mode"), chk.get("llm_mode_reason")))

    def clear_steps_from(self, run_id, idx, step_ids=()):
        """Drop step rows from idx on and the sign-offs of those steps (re-run from a step; earlier rows stay)."""
        self._x("DELETE FROM steps WHERE run_id=? AND idx>=?", (run_id, idx))
        for sid in step_ids:
            self._x("DELETE FROM signoffs WHERE run_id=? AND step_id=?", (run_id, sid))

    def steps(self, run_id):
        rows = self._all("SELECT * FROM steps WHERE run_id=? ORDER BY idx", (run_id,))
        checks = {c["step_id"]: c for c in self._all("SELECT * FROM step_checks WHERE run_id=?", (run_id,))}
        for r in rows:
            r["result"] = json.loads(r["result"]) if r["result"] else None
            c = checks.get(r["step_id"])
            if c:  # agent steps only; absent for code/human steps and for runs made before the figure check
                r.update(verified=bool(c["verified"]), unsupported_figures=json.loads(c["unsupported"]), retried=bool(c["retried"]))
                if c.get("llm_mode"):  # live→mock fallback only; plain mock mode leaves these off
                    r["llm_mode"] = c["llm_mode"]
                    r["llm_mode_reason"] = c.get("llm_mode_reason")
        return rows

    # findings
    def add_finding(self, run_id, step_id, f):
        with self._lock:
            n = self._db.execute("SELECT COUNT(*) FROM findings WHERE run_id=?", (run_id,)).fetchone()[0]
            fid = f"f{n + 1}"
            self._x("INSERT INTO findings(run_id,fid,step_id,severity,title,detail,code) VALUES(?,?,?,?,?,?,?)",
                    (run_id, fid, step_id, f.severity, f.title, f.detail, f.code or None))
        return fid

    def findings(self, run_id):
        # creation order: the integer rowid (findings.id INTEGER PRIMARY KEY AUTOINCREMENT, also in migrated files).
        # A bare "ORDER BY id" would sort by the "fid AS id" alias as text (f1, f10, f2).
        rows = self._all("SELECT fid AS id,step_id,severity,title,detail,status,code FROM findings WHERE run_id=? "
                         "ORDER BY findings.rowid", (run_id,))
        for r in rows:
            if not r["code"]:  # optional field: absent unless set, so existing findings keep their shape
                del r["code"]
        return rows

    def set_finding_status(self, run_id, fid, status):
        cur = self._x("UPDATE findings SET status=? WHERE run_id=? AND fid=?", (status, run_id, fid))
        return cur.rowcount > 0

    # signoffs
    def open_signoff(self, run_id, step_id, s):
        self._x("INSERT OR REPLACE INTO signoffs VALUES(?,?,?,?,?,NULL,NULL,NULL,?)",
                (run_id, step_id, s.question, json.dumps(s.shows, default=str), json.dumps(s.options),
                 json.dumps({o: s.outcome_for(o) for o in s.options})))

    def signoffs(self, run_id):
        rows = self._all("SELECT * FROM signoffs WHERE run_id=?", (run_id,))
        for r in rows:
            r["shows"] = json.loads(r["shows"])
            r["options"] = json.loads(r["options"])
            r["outcomes"] = json.loads(r["outcomes"] or "{}")
        return rows

    def answer_signoff(self, run_id, step_id, answer, note=""):
        self._x("UPDATE signoffs SET answer=?, answered=?, note=? WHERE run_id=? AND step_id=?",
                (answer, time.time(), note, run_id, step_id))

    # events: one row per wire event; seq is per run, starts at 1, is the SSE id
    def add_event(self, run_id, type_, data=None):
        with self._lock:
            seq = self._db.execute("SELECT COALESCE(MAX(seq),0)+1 FROM events WHERE run_id=?", (run_id,)).fetchone()[0]
            ts = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            ev = {**(data or {}), "type": type_, "run_id": run_id, "seq": seq, "ts": ts}
            self._x("INSERT INTO events VALUES(?,?,?,?,?)", (run_id, seq, type_, json.dumps(ev, default=str), ts))
        return ev

    def events(self, run_id, after=0):
        rows = self._all("SELECT data FROM events WHERE run_id=? AND seq>? ORDER BY seq", (run_id, after))
        return [json.loads(r["data"]) for r in rows]


def _event_ts(ts) -> str:
    """Normalise a legacy numeric timestamp or keep an ISO string."""
    if ts is None or ts == "":
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(float(ts), timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return str(ts)
