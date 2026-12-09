"""Tests for siphi-core/recorder.py.

What each test must prove:
    - Running a task leaves a complete row in the database.
    - Every action leaves a database row (the audit trail).
    - Only real costs and revenue go in the money table; a bad kind is refused.

Run: python3 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

CORE_DIR = os.path.join(os.path.dirname(__file__), "..", "siphi-core")
sys.path.insert(0, os.path.abspath(CORE_DIR))

from orchestrator import Task  # noqa: E402
from recorder import Recorder  # noqa: E402


class TestRecorder(unittest.TestCase):
    def setUp(self):
        # In-memory database: the test never touches a real file.
        self.recorder = Recorder(path=":memory:")

    def tearDown(self):
        self.recorder.close()

    def test_fake_task_leaves_a_complete_row(self):
        """Run a fake task; the database must hold a complete row for it."""
        task = Task(id="test-001", topic="Test topic", customer="Test customer")
        task.status = "recorded"
        task.plan = {"sections": ["Summary"]}
        self.recorder.record_task(task)

        row = self.recorder.get_task("test-001")
        self.assertIsNotNone(row)
        self.assertEqual(row["topic"], "Test topic")
        self.assertEqual(row["customer"], "Test customer")
        self.assertEqual(row["status"], "recorded")

    def test_every_action_leaves_a_row(self):
        """Each recorded action must leave one history row."""
        task = Task(id="test-002", topic="Test topic")
        self.recorder.record_task(task)
        self.recorder.record_action("test-002", "OBSERVE", "found 3 sources")
        self.recorder.record_action("test-002", "VERIFY", "passed")

        rows = self.recorder.conn.execute(
            "SELECT step FROM task_history WHERE task_id = ?", ("test-002",)
        ).fetchall()
        steps = [r["step"] for r in rows]
        self.assertIn("OBSERVE", steps)
        self.assertIn("VERIFY", steps)

    def test_money_rejects_a_bad_kind(self):
        """Only 'cost' or 'revenue' are allowed — projected numbers and
        typos must not enter the money table."""
        with self.assertRaises(ValueError):
            self.recorder.record_money("projected", 100.0, "not real money")

    def test_money_accepts_real_cost_and_revenue(self):
        self.recorder.record_money("cost", 0.0, "Gemini free tier: $0")
        self.recorder.record_money("revenue", 50.0, "First report (example)")
        rows = self.recorder.conn.execute(
            "SELECT kind, amount FROM money ORDER BY id"
        ).fetchall()
        self.assertEqual([(r["kind"], r["amount"]) for r in rows], [("cost", 0.0), ("revenue", 50.0)])


if __name__ == "__main__":
    unittest.main()
