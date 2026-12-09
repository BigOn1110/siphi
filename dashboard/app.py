"""SIPHI dashboard — the control room.

Four pages and nothing more:
    /           task list
    /approve    approve / reject with a reason (Gate 1 and Gate 2)
    /customers  customers and revenue
    /report     daily report

The pages read the real database (SQLite locally, Neon Postgres on the
server). Approvals written here are read by the orchestrator
(see orchestrator.load_approvals), so a founder approving on her phone
really does unblock the task. The kill switch is real: it creates the
flag file the orchestrator checks before every step.

SECURITY — read before putting customer data in this dashboard:
    - There is NO authentication yet. Do not expose this dashboard to the
      internet, and do not put real customer data behind it, until login
      is added. Run it on the VM behind SSH, or on localhost only.
    - The kill switch stops a running task at the next step check. It
      does not resume stopped tasks; clearing it only allows new ones.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

BASE_DIR = Path(__file__).resolve().parent
CORE_DIR = BASE_DIR.parent / "siphi-core"
if str(CORE_DIR) not in sys.path:
    sys.path.insert(0, str(CORE_DIR))

from killswitch import KillSwitch  # noqa: E402
from recorder import Recorder  # noqa: E402
from reporter import build_daily_report  # noqa: E402

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="SIPHI dashboard", version="0.1.0-prototype")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

# One recorder per process. Tests replace it with an in-memory one via
# app.state.recorder — the routes always read app.state.recorder.
app.state.recorder = Recorder()
app.state.kill_switch = KillSwitch()


def _db(request: Request) -> Recorder:
    return request.app.state.recorder


def _switch(request: Request) -> KillSwitch:
    return request.app.state.kill_switch


@app.get("/", response_class=HTMLResponse)
async def task_list(request: Request):
    """Task list — every task SIPHI has run, newest first."""
    tasks = _db(request).list_tasks()
    return templates.TemplateResponse(
        request, "tasks.html", {"tasks": tasks, "title": "Tasks"}
    )


@app.get("/approve", response_class=HTMLResponse)
async def approve_page(request: Request):
    """Approval screen — Gate 1 (plan) and Gate 2 (draft)."""
    tasks = _db(request).list_tasks()
    waiting = [t for t in tasks if t.get("status") in ("proposed", "reported")]
    return templates.TemplateResponse(
        request,
        "approve.html",
        {
            "tasks": waiting,
            "kill_active": _switch(request).is_active(),
            "title": "Approve",
        },
    )


@app.post("/approve/{task_id}")
async def approve_task(task_id: str, request: Request, note: str = Form("")):
    """Approve a task's plan (Gate 1) or its draft (Gate 2).

    The gate is decided by the task's current status: 'proposed' means
    Gate 1, 'reported' means Gate 2. The approval is written to the
    database with the time — an approval that leaves no record did
    not happen.
    """
    db = _db(request)
    row = db.get_task(task_id)
    if row is None:
        return RedirectResponse(url="/approve", status_code=303)
    gate = "plan" if row["status"] == "proposed" else "send"
    db.set_approval(task_id, gate, True, note or "approved on the dashboard")
    return RedirectResponse(url="/approve", status_code=303)


@app.post("/reject/{task_id}")
async def reject_task(task_id: str, request: Request, reason: str = Form("")):
    """Reject a task. A reason is required — a rejection without a reason
    teaches the system nothing."""
    db = _db(request)
    if not reason.strip():
        return RedirectResponse(url="/approve", status_code=303)
    row = db.get_task(task_id)
    if row is None:
        return RedirectResponse(url="/approve", status_code=303)
    gate = "plan" if row["status"] == "proposed" else "send"
    db.set_approval(task_id, gate, False, reason)
    db.set_status(task_id, "rejected")
    return RedirectResponse(url="/approve", status_code=303)


@app.get("/customers", response_class=HTMLResponse)
async def customers_page(request: Request):
    """Customers and revenue — real numbers from the money table only."""
    db = _db(request)
    money = db.money_summary()
    return templates.TemplateResponse(
        request,
        "customers.html",
        {
            "customers": db.list_customers(),
            "revenue": money["revenue"],
            "cost": money["cost"],
            "title": "Customers",
        },
    )


@app.get("/report", response_class=HTMLResponse)
async def report_page(request: Request):
    """Daily report — tasks done, requests used, cost, revenue."""
    report = build_daily_report(_db(request))
    return templates.TemplateResponse(
        request, "daily-report.html", {"report": report, "title": "Daily report"}
    )


@app.get("/kill-switch")
async def kill_switch_status(request: Request):
    """Is the kill switch active right now?"""
    return JSONResponse({"active": _switch(request).is_active()})


@app.post("/kill-switch")
async def kill_switch(request: Request):
    """Stop all workflows immediately. The orchestrator checks the
    switch before every step; a running task stops at the next check."""
    _switch(request).activate()
    return RedirectResponse(url="/approve", status_code=303)


@app.post("/kill-switch/clear")
async def kill_switch_clear(request: Request):
    """Clear the switch. This does not resume stopped tasks; it only
    allows new ones to start."""
    _switch(request).clear()
    return RedirectResponse(url="/approve", status_code=303)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("DASHBOARD_HOST", "127.0.0.1"),
        port=int(os.environ.get("DASHBOARD_PORT", "8000")),
    )
