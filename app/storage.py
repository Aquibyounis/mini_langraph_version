# app/storage.py
import sqlite3
import json
import time
from typing import Dict, Any, Optional
from .models import RunRecord, new_id, RunStatus

SCHEMA = """
CREATE TABLE IF NOT EXISTS graphs (
    graph_id TEXT PRIMARY KEY,
    spec_json TEXT,
    created_at REAL
);
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    graph_id TEXT,
    started_at REAL,
    finished_at REAL,
    status TEXT,
    state_json TEXT,
    logs_json TEXT
);
"""

class InMemoryStore:
    """
    Simple in-memory store used for development and tests.
    """
    def __init__(self):
        self.graphs: Dict[str, Dict[str, Any]] = {}
        self.runs: Dict[str, RunRecord] = {}

    def save_graph(self, graph_spec: Dict[str, Any]) -> str:
        graph_id = new_id("g-")
        self.graphs[graph_id] = graph_spec
        return graph_id

    def get_graph(self, graph_id: str) -> Optional[Dict[str, Any]]:
        return self.graphs.get(graph_id)

    def create_run(self, graph_id: str, initial_state: Dict[str, Any]) -> str:
        run_id = new_id("r-")
        record = RunRecord(
            run_id=run_id,
            graph_id=graph_id,
            started_at=time.time(),
            state=initial_state.copy() if initial_state else {},
            logs=[]
        )
        self.runs[run_id] = record
        return run_id

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        return self.runs.get(run_id)

    def update_run(self, run_id: str, **kwargs):
        rec = self.runs.get(run_id)
        if not rec:
            return
        for k, v in kwargs.items():
            setattr(rec, k, v)
        return rec

class SqliteStore:
    """
    Small sqlite-backed store. Keeps graphs and runs as JSON.
    """
    def __init__(self, path: str = "langraph.db"):
        self.path = path
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    def save_graph(self, graph_spec: Dict[str, Any]) -> str:
        graph_id = new_id("g-")
        self._conn.execute(
            "INSERT INTO graphs(graph_id, spec_json, created_at) VALUES (?, ?, ?)",
            (graph_id, json.dumps(graph_spec), time.time())
        )
        self._conn.commit()
        return graph_id

    def get_graph(self, graph_id: str) -> Optional[Dict[str, Any]]:
        cur = self._conn.execute("SELECT spec_json FROM graphs WHERE graph_id = ?", (graph_id,))
        row = cur.fetchone()
        return json.loads(row[0]) if row else None

    def create_run(self, graph_id: str, initial_state: Dict[str, Any]) -> str:
        run_id = new_id("r-")
        started = time.time()
        state_json = json.dumps(initial_state or {})
        logs_json = json.dumps([])
        self._conn.execute(
            "INSERT INTO runs(run_id, graph_id, started_at, finished_at, status, state_json, logs_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (run_id, graph_id, started, 0.0, RunStatus.RUNNING.value, state_json, logs_json)
        )
        self._conn.commit()
        return run_id

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        cur = self._conn.execute(
            "SELECT run_id, graph_id, started_at, finished_at, status, state_json, logs_json FROM runs WHERE run_id = ?",
            (run_id,)
        )
        row = cur.fetchone()
        if not row:
            return None
        state = json.loads(row[5] or "{}")
        logs = json.loads(row[6] or "[]")
        rec = RunRecord(
            run_id=row[0],
            graph_id=row[1],
            started_at=row[2],
            finished_at=row[3],
            status=RunStatus(row[4]),
            state=state,
            logs=logs
        )
        return rec

    def update_run(self, run_id: str, **kwargs):
        # Accepts keys: status, finished_at, state, logs
        cur = self._conn
        if "state" in kwargs:
            cur.execute("UPDATE runs SET state_json = ? WHERE run_id = ?", (json.dumps(kwargs["state"]), run_id))
        if "logs" in kwargs:
            cur.execute("UPDATE runs SET logs_json = ? WHERE run_id = ?", (json.dumps(kwargs["logs"]), run_id))
        if "status" in kwargs:
            status_val = kwargs["status"].value if hasattr(kwargs["status"], "value") else kwargs["status"]
            cur.execute("UPDATE runs SET status = ? WHERE run_id = ?", (status_val, run_id))
        if "finished_at" in kwargs:
            cur.execute("UPDATE runs SET finished_at = ? WHERE run_id = ?", (kwargs["finished_at"], run_id))
        self._conn.commit()
        return self.get_run(run_id)
