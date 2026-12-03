"""Persistent run history for the web console.

Each verification run is stored as one row in a small SQLite database (stdlib
only, no server). The full request and response are kept as JSON so a run can
be reopened, compared or exported exactly as it was produced.

The database location is `$QFA_DATA_DIR/runs.db`, defaulting to `./data/`.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          TEXT PRIMARY KEY,
    created_at  TEXT NOT NULL,
    circuit     TEXT NOT NULL,
    backend     TEXT NOT NULL,
    spec        TEXT NOT NULL,
    verdict     TEXT NOT NULL,
    metric_value REAL,
    threshold   REAL,
    label       TEXT,
    payload     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_created ON runs(created_at DESC);
"""


def default_db_path() -> Path:
    return Path(os.environ.get("QFA_DATA_DIR", "data")) / "runs.db"


class RunStore:
    """Thread-safe SQLite store. One connection per call keeps it simple and
    safe under FastAPI's thread pool."""

    def __init__(self, path: Optional[os.PathLike] = None):
        self.path = Path(path) if path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._connect() as con:
            con.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        return con

    def save(self, run: Dict[str, Any]) -> Dict[str, Any]:
        """Assign an id and timestamp, store the run and return it."""
        run = dict(run)
        run.setdefault("id", uuid.uuid4().hex[:12])
        run.setdefault("created_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
        with self._lock, self._connect() as con:
            con.execute(
                "INSERT INTO runs (id, created_at, circuit, backend, spec, verdict, metric_value,"
                " threshold, label, payload) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (run["id"], run["created_at"], run.get("circuit", ""), run.get("backend", ""),
                 run.get("spec", ""), run.get("verdict", ""), run.get("metric_value"),
                 run.get("threshold"), run.get("label"), json.dumps(run, default=str)),
            )
        return run

    def get(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as con:
            row = con.execute("SELECT payload FROM runs WHERE id = ?", (run_id,)).fetchone()
        return json.loads(row["payload"]) if row else None

    def list(self, limit: int = 50, offset: int = 0, verdict: Optional[str] = None,
             circuit: Optional[str] = None) -> List[Dict[str, Any]]:
        """Newest first. Returns summary rows (no counts/explanation)."""
        q = ("SELECT id, created_at, circuit, backend, spec, verdict, metric_value, threshold, label,"
             " json_extract(payload, '$.circuit_name') AS circuit_name,"
             " json_extract(payload, '$.metric') AS metric FROM runs")
        where, args = [], []
        if verdict:
            where.append("verdict = ?")
            args.append(verdict)
        if circuit:
            where.append("circuit = ?")
            args.append(circuit)
        if where:
            q += " WHERE " + " AND ".join(where)
        q += " ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?"
        args += [int(limit), int(offset)]
        with self._connect() as con:
            return [dict(r) for r in con.execute(q, args).fetchall()]

    def all_full(self, limit: int = 1000) -> List[Dict[str, Any]]:
        with self._connect() as con:
            rows = con.execute(
                "SELECT payload FROM runs ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (int(limit),)).fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def count(self) -> int:
        with self._connect() as con:
            return con.execute("SELECT COUNT(*) FROM runs").fetchone()[0]

    def delete(self, run_id: str) -> bool:
        with self._lock, self._connect() as con:
            cur = con.execute("DELETE FROM runs WHERE id = ?", (run_id,))
        return cur.rowcount > 0
