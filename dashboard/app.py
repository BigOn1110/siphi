"""SIPHI dashboard — the control room.

Four pages and nothing more:
    /           task list
    /approve    approve / reject with a reason (Gate 1 and Gate 2)
    /customers  customers and revenue
    /report     daily report

This is a skeleton: the pages render, but the approve/reject actions and
the kill switch are stubs until the recorder and orchestrator are wired
in (feasibility report, Phase 1, day 4–10).

SECURITY — read before putting customer data in this dashboard:
    - There is NO authentication yet. Do not expose this dashboard to the
      internet, and do not put real customer data behind it, until login
      is added. Run it on the VM behind SSH, or on localhost only.
    - The kill switch must stop all workflows. It is a stub here; a stub
      kill switch is worse than none, because it looks safe. Wire it
      before the first real task runs.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="SIPHI dashboard", version="0.1.0-skeleton")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# TODO: replace this in-memory stub with the real Recorder (SQLite locally,
# Neon Postgres on the server). The dashboard must never invent task data.
TASKS: list[dict] = []


@app.get("/", response_class=HTMLResponse)
async def task_list(request: Request):
    """Task list — every task SIPHI has run, newest first."""
    return templates.TemplateResponse(
        request, "tasks.html", {"tasks": TASKS, "title": "Tasks"}
    )


@app.get("/approve", response_class=HTMLResponse)
async def approve_page(request: Request):
    """Approval screen — Gate 1 (plan) and Gate 2 (draft)."""
    # TODO: list tasks waiting for Gate 1 or Gate 2 approval from the DB.
    waiting = [t for t in TASKS if t.get("status") in ("proposed", "reported")]
    return templates.TemplateResponse(
        request, "approve.html", {"tasks": waiting, "title": "Approve"}
    )


@app.post("/approve/{task_id}")
async def approve_task(task_id: str, note: str = Form("")):
    """Approve a task's plan (Gate 1) or its draft (Gate 2).

    TODO: write the approval to the database with the founder's name and
    the time. An approval that leaves no record did not happen.
    """
    for task in TASKS:
        if task["id"] == task_id:
            task["plan_approved"] = True
            task["send_approved"] = True
            task["status"] = "approved"
    return RedirectResponse(url="/approve", status_code=303)


@app.post("/reject/{task_id}")
async def reject_task(task_id: str, reason: str = Form("")):
    """Reject a task. A reason is required — a rejection without a reason
    teaches the system nothing."""
    if not reason.strip():
        # TODO: return a proper error page instead of silently redirecting.
        return RedirectResponse(url="/approve", status_code=303)
    for task in TASKS:
        if task["id"] == task_id:
            task["status"] = "rejected"
            task["reject_reason"] = reason
    return RedirectResponse(url="/approve", status_code=303)


@app.get("/customers", response_class=HTMLResponse)
async def customers_page(request: Request):
    """Customers and revenue — real numbers from the money table only."""
    # TODO: read customers and the money table from the database.
    return templates.TemplateResponse(
        request,
        "customers.html",
        {"customers": [], "revenue": 0.0, "cost": 0.0, "title": "Customers"},
    )


@app.get("/report", response_class=HTMLResponse)
async def report_page(request: Request):
    """Daily report — tasks done, requests used, cost, revenue."""
    # TODO: build the real report with siphi_core.reporter.build_daily_report.
    report = {
        "day": "today",
        "tasks_total": 0,
        "tasks_complete": 0,
        "tasks_blocked": 0,
        "ai_requests_used": None,
        "cost": 0.0,
        "revenue": 0.0,
        "tasks": [],
        "note": "Dashboard is a skeleton — no real data yet.",
    }
    return templates.TemplateResponse(
        request, "daily-report.html", {"report": report, "title": "Daily report"}
    )


@app.post("/kill-switch")
async def kill_switch():
    """Stop all workflows immediately.

    TODO: THIS IS A STUB. It must set a flag the orchestrator checks
    before every step, and stop Activepieces. Do not trust this endpoint
    until the flag exists and a test proves a running workflow stops.
    """
    return {"status": "TODO — kill switch is not implemented yet"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("DASHBOARD_HOST", "127.0.0.1"),
        port=int(os.environ.get("DASHBOARD_PORT", "8000")),
    )
