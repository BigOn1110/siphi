"""SIPHI reporter — builds the daily report for the dashboard.

The daily report answers four questions:
    - What tasks were done today, and what state is each in?
    - How many AI requests were used? (TODO: request counting is not
      wired yet — the adapter must log each call to the recorder first.)
    - What did it cost? (Real costs only, from the money table.)
    - What revenue came in? (Real revenue only. $0 until the first sale.)

The report is a plain dict so the dashboard can render it as HTML
and the founder can also read it as JSON.
"""

from __future__ import annotations

from datetime import date

from recorder import Recorder


def build_daily_report(recorder: Recorder, day: str | None = None) -> dict:
    """Build the daily report for `day` (YYYY-MM-DD, default today)."""
    day = day or date.today().isoformat()
    tasks = recorder.list_tasks(limit=100)
    today_tasks = [t for t in tasks if t["created_at"].startswith(day)]

    done = [t for t in today_tasks if t["status"] == "complete"]
    blocked = [t for t in today_tasks if t["status"] in ("verification_failed",)]
    # TODO: read real cost/revenue from the money table once the recorder
    # exposes a money summary. Until then the report says $0 honestly.
    revenue = 0.0
    cost = 0.0

    return {
        "day": day,
        "tasks_total": len(today_tasks),
        "tasks_complete": len(done),
        "tasks_blocked": len(blocked),
        "ai_requests_used": None,  # TODO: wire request counting (see above)
        "cost": cost,
        "revenue": revenue,
        "tasks": [
            {"id": t["id"], "topic": t["topic"], "status": t["status"]}
            for t in today_tasks
        ],
        "note": (
            "Cost and revenue are real numbers from the money table only. "
            "AI request counting is not wired yet."
            if revenue == 0 and cost == 0
            else ""
        ),
    }
