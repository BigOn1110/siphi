"""Tests for the wired dashboard (dashboard/app.py).

What each test must prove:
    - The task list shows real tasks from the database, not stubs.
    - Approving a proposed task records Gate 1 in the database.
    - Approving a reported task records Gate 2.
    - Rejecting without a reason does nothing; with a reason it records
      the rejection and the status.
    - The daily report page shows real numbers.
    - The kill switch activates and clears, and its state is reported.

Runs against the test virtualenv (fastapi installed there), with an
in-memory database and a temporary kill-switch flag.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "siphi-core"))
sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from dashboard.app import app  # noqa: E402
from killswitch import KillSwitch  # noqa: E402
from orchestrator import Task  # noqa: E402
from recorder import Recorder  # noqa: E402


class TestDashboard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.recorder = Recorder(path=":memory:")
        app.state.recorder = self.recorder
        app.state.kill_switch = KillSwitch(Path(self.tmp.name) / "flag")
        self.client = TestClient(app)

    def tearDown(self):
        self.tmp.cleanup()

    def _seed(self, task_id, status, plan_approved=False, send_approved=False):
        task = Task(id=task_id, topic="Test topic", customer="Cust")
        task.status = status
        task.plan_approved = plan_approved
        task.send_approved = send_approved
        self.recorder.record_task(task)

    def test_task_list_shows_real_tasks(self):
        self._seed("t-1", "complete")
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Test topic", response.text)
        self.assertIn("complete", response.text)

    def test_approve_gate1_writes_to_database(self):
        self._seed("t-2", "proposed")
        response = self.client.post("/approve/t-2", data={"note": "looks good"})
        self.assertEqual(response.status_code, 200)  # follows the redirect
        row = self.recorder.get_task("t-2")
        self.assertEqual(row["plan_approved"], 1)
        self.assertEqual(row["send_approved"], 0)

    def test_approve_gate2_writes_to_database(self):
        self._seed("t-3", "reported", plan_approved=True)
        self.client.post("/approve/t-3", data={"note": "send it"})
        row = self.recorder.get_task("t-3")
        self.assertEqual(row["send_approved"], 1)

    def test_reject_needs_a_reason(self):
        self._seed("t-4", "proposed")
        self.client.post("/reject/t-4", data={"reason": ""})
        row = self.recorder.get_task("t-4")
        self.assertEqual(row["status"], "proposed")
        self.assertEqual(row["plan_approved"], 0)
        self.client.post("/reject/t-4", data={"reason": "wrong topic"})
        row = self.recorder.get_task("t-4")
        self.assertEqual(row["status"], "rejected")
        self.assertEqual(row["plan_approved"], 0)

    def test_daily_report_shows_real_numbers(self):
        self._seed("t-5", "complete")
        self.recorder.record_money("cost", 0.0, "Gemini free tier: $0")
        response = self.client.get("/report")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Complete: 1", response.text)

    def test_kill_switch_activates_and_clears(self):
        status = self.client.get("/kill-switch")
        self.assertFalse(status.json()["active"])
        self.client.post("/kill-switch")
        self.assertTrue(self.client.get("/kill-switch").json()["active"])
        self.client.post("/kill-switch/clear")
        self.assertFalse(self.client.get("/kill-switch").json()["active"])


if __name__ == "__main__":
    unittest.main()
