"""SIPHI orchestrator — the nine-step operating cycle.

Every task runs the same steps, in order:
    OBSERVE -> ANALYZE -> PLAN -> PROPOSE -> EXECUTE
    -> VERIFY -> RECORD -> REPORT -> IMPROVE

Two human gates are hard stops, not suggestions:
    Gate 1 — before EXECUTE: the plan must be approved by the founder.
    Gate 2 — before anything leaves: the finished draft must be approved
             before it is sent to a customer.

A task is NEVER marked complete unless verification passed. A draft with no
verification step is not done. A report sent without approval is a failure,
not a success. A task with no database row did not happen.

This is a skeleton. The workflow execution (EXECUTE) and the delivery step
are TODOs until the Activepieces workflow in workflows/ is connected.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from recorder import Recorder
from verifier import verify_draft


class BlockedError(Exception):
    """Raised when a gate stops a task. This is normal, not a bug."""


class VerificationError(Exception):
    """Raised when a task cannot be completed because verification failed."""


@dataclass
class Task:
    """One unit of work. A dict is enough for the skeleton; the database
    is the real record (see recorder.py and data/schema.sql)."""

    id: str
    topic: str
    customer: str = ""
    status: str = "created"
    plan: dict = field(default_factory=dict)
    plan_approved: bool = False
    draft: dict = field(default_factory=dict)
    verification: dict = field(default_factory=dict)
    send_approved: bool = False
    history: list = field(default_factory=list)

    def note(self, step: str, detail: str = "") -> None:
        self.history.append(
            {
                "step": step,
                "detail": detail,
                "at": datetime.now(timezone.utc).isoformat(),
            }
        )


def observe(task: Task) -> Task:
    """OBSERVE: find the material for the task's topic.

    TODO: call the Activepieces research workflow (web search) and attach
    the fetched sources to the task. For now it only records the step.
    """
    task.note("OBSERVE", f"Collecting sources for topic: {task.topic}")
    task.status = "observed"
    return task


def analyze(task: Task) -> Task:
    """ANALYZE: decide whether there is enough good material.

    If there is not enough material, the task stops here and says so.
    SIPHI does not invent material to fill a gap.
    """
    task.note("ANALYZE", "Checking whether the material is enough for a report")
    # TODO: real check against the fetched sources once OBSERVE returns them.
    # For now the analysis always passes; the verifier is the real check.
    task.status = "analyzed"
    return task


def plan(task: Task, expected_requests: int = 10) -> Task:
    """PLAN: write a short plan — sections, sources, expected AI requests."""
    task.plan = {
        "sections": ["Summary", "Findings", "Sources", "What could not be verified"],
        "expected_requests": expected_requests,
        "topic": task.topic,
    }
    task.note("PLAN", f"Plan written; expected AI requests: {expected_requests}")
    task.status = "planned"
    return task


def propose(task: Task) -> Task:
    """PROPOSE: show the plan to the founder on the dashboard.

    TODO: write the plan to the database so the dashboard can display it.
    """
    task.note("PROPOSE", "Plan shown for approval (Gate 1)")
    task.status = "proposed"
    return task


def gate_plan_approved(task: Task) -> None:
    """Gate 1 — hard stop. No approval, no work."""
    if not task.plan_approved:
        raise BlockedError(
            f"Task {task.id}: Gate 1 — plan not approved. Work cannot start."
        )


def execute(task: Task) -> Task:
    """EXECUTE: run the approved workflow.

    TODO: trigger the Activepieces 'research-report' workflow and collect
    its draft. The draft must attach a source to every claim.
    """
    gate_plan_approved(task)
    task.note("EXECUTE", "Running research-report workflow (TODO: not connected)")
    # Skeleton draft: the real draft comes from the workflow.
    task.draft = {"claims": [], "links": []}
    task.status = "executed"
    return task


def verify(task: Task) -> Task:
    """VERIFY: check the draft. Every claim must trace to a fetched source.

    Anything unverified is marked unverified, not silently fixed.
    """
    task.verification = verify_draft(task.draft)
    task.note(
        "VERIFY",
        f"Verification passed={task.verification['passed']}; "
        f"flagged claims={len(task.verification['flagged'])}",
    )
    task.status = "verified" if task.verification["passed"] else "verification_failed"
    return task


def gate_send_approved(task: Task) -> None:
    """Gate 2 — hard stop. No approval, nothing is sent."""
    if not task.send_approved:
        raise BlockedError(
            f"Task {task.id}: Gate 2 — draft not approved. Nothing may be sent."
        )


def record(task: Task, recorder: Recorder) -> Task:
    """RECORD: write the task, plan, sources, requests, time and
    verification result to the database. Without this row, the task
    did not happen.

    Recording is an action, not a state: it keeps the task's current
    status (so a completed task stays 'complete' in the database) and
    just writes the row. Call it again after the status changes if the
    final status must reach the database too.
    """
    recorder.record_task(task)
    task.note("RECORD", "Task history written to the database")
    return task


def report(task: Task) -> Task:
    """REPORT: make the draft and the result visible on the dashboard."""
    task.note("REPORT", "Draft shown for approval (Gate 2)")
    task.status = "reported"
    return task


def improve(task: Task) -> Task:
    """IMPROVE: use the record to refine the next workflow.

    TODO: read past verification failures and adjust the plan template.
    For now it only records the step.
    """
    task.note("IMPROVE", "Record kept for the next workflow")
    task.status = "reported"
    return task


def complete(task: Task) -> Task:
    """Mark a task complete.

    REFUSES unless verification passed and both gates were approved.
    This refusal is the most important line in the whole project.
    """
    if not task.verification.get("passed"):
        raise VerificationError(
            f"Task {task.id}: cannot complete — verification did not pass. "
            "A draft with no verification step is not done."
        )
    if not task.plan_approved:
        raise VerificationError(f"Task {task.id}: cannot complete — Gate 1 never approved.")
    if not task.send_approved:
        raise VerificationError(f"Task {task.id}: cannot complete — Gate 2 never approved.")
    task.status = "complete"
    task.note("COMPLETE", "Verified, both gates approved, recorded")
    return task


def run_task(task: Task, recorder: Recorder) -> Task:
    """Run one task through the full cycle.

    Approvals come from the founder on the dashboard (task.plan_approved
    and task.send_approved are set there). This function never approves
    anything by itself.
    """
    observe(task)
    analyze(task)
    plan(task)
    propose(task)
    gate_plan_approved(task)  # Gate 1 — stops here without approval
    execute(task)
    verify(task)
    if not task.verification["passed"]:
        record(task, recorder)
        return task  # Not complete. The failure is recorded, not hidden.
    record(task, recorder)
    report(task)
    gate_send_approved(task)  # Gate 2 — stops here without approval
    improve(task)
    completed = complete(task)
    record(completed, recorder)  # the final 'complete' status must reach the DB too
    return completed
