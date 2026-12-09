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
    ai_requests_used INTEGER NOT NULL DEFAULT 0,
    provider_used TEXT NOT NULL DEFAULT '',
    plan_approved INTEGER NOT NULL DEFAULT 0,
    send_approved INTEGER NOT NULL DEFAULT 0,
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
-- The same step must not be recorded twice: the orchestrator re-records
-- a task after it completes, and re-inserting every history step would
-- double the audit trail. Identical (task, step, detail, time) rows are
-- one row, so re-recording is safe.
CREATE UNIQUE INDEX IF NOT EXISTS idx_history_dedupe
    ON task_history (task_id, step, detail, at);
CREATE TABLE IF NOT EXISTS money (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,          -- 'cost' or 'revenue'
    amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'MXN',
    description TEXT NOT NULL DEFAULT '',
    at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    url TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (task_id) REFERENCES tasks (id)
);
-- One row per (task, source): re-recording a task must not duplicate them.
CREATE UNIQUE INDEX IF NOT EXISTS idx_sources_dedupe ON sources (task_id, url);
CREATE TABLE IF NOT EXISTS ai_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    provider TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'draft',
    at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (task_id) REFERENCES tasks (id)
);
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,         -- e.g. 'siphi-1'
    name TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT '',
    owner TEXT NOT NULL DEFAULT '',
    capabilities_json TEXT NOT NULL DEFAULT '[]',
    registered_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


class Recorder:
    """Thin wrapper around the database. One method per write, so the
    orchestrator never touches SQL directly."""

    def __init__(self, path: str | None = None):
        self.path = path or os.environ.get("SQLITE_PATH", "./data/siphi-local.db")
        # check_same_thread=False: the dashboard serves requests from
        # several threads against this one connection. Every write is
        # committed immediately, so no thread reads a half-written row.
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA_SQLITE)
        self.conn.commit()

    def record_task(self, task) -> None:
        """Insert or replace the task row, then write its history steps.

        History rows are written with INSERT OR IGNORE against the
        dedupe index, so re-recording a task (which the orchestrator
        does after completion) does not duplicate the audit trail.
        """
        self.conn.execute(
            """INSERT INTO tasks (id, topic, customer, status, plan_json,
                                  verification_json, ai_requests_used,
                                  provider_used, plan_approved, send_approved)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 topic=excluded.topic, customer=excluded.customer,
                 status=excluded.status, plan_json=excluded.plan_json,
                 verification_json=excluded.verification_json,
                 ai_requests_used=excluded.ai_requests_used,
                 provider_used=excluded.provider_used,
                 plan_approved=excluded.plan_approved,
                 send_approved=excluded.send_approved,
                 updated_at=datetime('now')""",
            (
                task.id,
                task.topic,
                task.customer,
                task.status,
                json.dumps(task.plan),
                json.dumps(task.verification),
                getattr(task, "ai_requests_used", 0),
                getattr(task, "provider_used", ""),
                1 if getattr(task, "plan_approved", False) else 0,
                1 if getattr(task, "send_approved", False) else 0,
            ),
        )
        for step in task.history:
            self.conn.execute(
                "INSERT OR IGNORE INTO task_history (task_id, step, detail, at) "
                "VALUES (?, ?, ?, ?)",
                (task.id, step["step"], step.get("detail", ""), step["at"]),
            )
        self.conn.commit()

    def record_source(self, task_id: str, url: str, title: str = "") -> None:
        """Record one fetched source for a task (what OBSERVE found).
        Re-recording the same source for the same task is a no-op."""
        self.conn.execute(
            "INSERT OR IGNORE INTO sources (task_id, url, title) VALUES (?, ?, ?)",
            (task_id, url, title),
        )
        self.conn.commit()

    def record_ai_request(self, task_id: str, provider: str, purpose: str = "draft") -> None:
        """Record one AI request spent on a task (for cost tracking)."""
        self.conn.execute(
            "INSERT INTO ai_requests (task_id, provider, purpose) VALUES (?, ?, ?)",
            (task_id, provider, purpose),
        )
        self.conn.commit()

    def record_agent(self, agent_id: str, name: str, version: str = "",
                     owner: str = "", capabilities: list | None = None) -> None:
        """Register an agent (see siphi-core/agent.py). Re-registering
        the same id updates its record instead of duplicating it."""
        self.conn.execute(
            """INSERT INTO agents (id, name, version, owner, capabilities_json)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 name=excluded.name, version=excluded.version,
                 owner=excluded.owner,
                 capabilities_json=excluded.capabilities_json,
                 registered_at=datetime('now')""",
            (agent_id, name, version, owner, json.dumps(capabilities or [])),
        )
        self.conn.commit()

    def get_sources(self, task_id: str) -> list[dict]:
        rows = self.conn.execute(
            "SELECT url, title FROM sources WHERE task_id = ? ORDER BY id",
            (task_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def ai_request_count(self, day: str | None = None) -> int:
        """How many AI requests were spent (optionally on one YYYY-MM-DD day)."""
        if day:
            row = self.conn.execute(
                "SELECT COUNT(*) AS n FROM ai_requests WHERE substr(at, 1, 10) = ?",
                (day,),
            ).fetchone()
        else:
            row = self.conn.execute("SELECT COUNT(*) AS n FROM ai_requests").fetchone()
        return row["n"]

    def money_summary(self) -> dict:
        """Real cost and real revenue, from the money table only."""
        rows = self.conn.execute(
            "SELECT kind, COALESCE(SUM(amount), 0) AS total FROM money GROUP BY kind"
        ).fetchall()
        summary = {"cost": 0.0, "revenue": 0.0}
        for row in rows:
            summary[row["kind"]] = float(row["total"])
        return summary

    def set_approval(self, task_id: str, gate: str, approved: bool,
                     note: str = "") -> None:
        """Persist a founder approval: gate is 'plan' (Gate 1) or 'send'
        (Gate 2). The approval is also written to the audit trail."""
        column = "plan_approved" if gate == "plan" else "send_approved"
        self.conn.execute(
            f"UPDATE tasks SET {column} = ?, updated_at=datetime('now') WHERE id = ?",
            (1 if approved else 0, task_id),
        )
        self.conn.execute(
            "INSERT INTO task_history (task_id, step, detail) VALUES (?, ?, ?)",
            (task_id, f"APPROVAL-{gate.upper()}",
             f"{'approved' if approved else 'rejected'}: {note}"),
        )
        self.conn.commit()

    def set_status(self, task_id: str, status: str) -> None:
        self.conn.execute(
            "UPDATE tasks SET status = ?, updated_at=datetime('now') WHERE id = ?",
            (status, task_id),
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

    def list_customers(self, limit: int = 50) -> list[dict]:
        """Customers only — a prospect becomes a customer after a paid job,
        so this table is empty until the first sale."""
        rows = self.conn.execute(
            "SELECT * FROM customers ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]

    def close(self) -> None:
        self.conn.close()
