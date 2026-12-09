"""SIPHI recorder — writes every action to the database.

Rule: every action SIPHI takes writes a row before it reports success.
A task with no database row did not happen.

Storage: SQLite locally while building (stdlib, no dependency). The
production database is Neon Postgres — see data/schema.sql for the
Postgres schema. TODO (prototype): add a Postgres recorder using the
DATABASE_URL setting; keep the same method names so nothing else changes.
"""

from __future__ import annotations

import json
import os
import sqlite3

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    customer TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'created',
    plan_json TEXT NOT NULL DEFAULT '{}',
    verification_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS task_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    step TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (task_id) REFERENCES tasks (id)
);
CREATE TABLE IF NOT EXISTS money (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,          -- 'cost' or 'revenue'
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'MXN',
    description TEXT NOT NULL DEFAULT '',
    at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


class Recorder:
    """Thin wrapper around the database. One method per write, so the
    orchestrator never touches SQL directly."""

    def __init__(self, path: str | None = None):
        self.path = path or os.environ.get("SQLITE_PATH", "./data/siphi-local.db")
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQLITE)
        self.conn.commit()

    def record_task(self, task) -> None:
        """Insert or replace the task row, then write its history steps."""
        self.conn.execute(
            """INSERT INTO tasks (id, topic, customer, status, plan_json,
                                  verification_json)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 topic=excluded.topic, customer=excluded.customer,
                 status=excluded.status, plan_json=excluded.plan_json,
                 verification_json=excluded.verification_json,
                 updated_at=datetime('now')""",
            (
                task.id,
                task.topic,
                task.customer,
                task.status,
                json.dumps(task.plan),
                json.dumps(task.verification),
            ),
        )
        for step in task.history:
            self.conn.execute(
                "INSERT INTO task_history (task_id, step, detail, at) VALUES (?, ?, ?, ?)",
                (task.id, step["step"], step.get("detail", ""), step["at"]),
            )
        self.conn.commit()

    def record_action(self, task_id: str, step: str, detail: str = "") -> None:
        """Write one history row for one action."""
        self.conn.execute(
            "INSERT INTO task_history (task_id, step, detail) VALUES (?, ?, ?)",
            (task_id, step, detail),
        )
        self.conn.commit()

    def record_money(self, kind: str, amount: float, description: str = "", currency: str = "MXN") -> None:
        """Record a real cost or real revenue. Projected numbers never go here."""
        if kind not in ("cost", "revenue"):
            raise ValueError("kind must be 'cost' or 'revenue'")
        self.conn.execute(
            "INSERT INTO money (kind, amount, currency, description) VALUES (?, ?, ?, ?)",
            (kind, amount, currency, description),
        )
        self.conn.commit()

    def get_task(self, task_id: str) -> dict | None:
        row = self.conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return dict(row) if row else None

    def list_tasks(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        self.conn.close()
