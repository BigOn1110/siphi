#!/usr/bin/env python3
"""SIPHI prototype demo — run one authorized research-report workflow
end to end, in demo mode or live mode.

    python3 run_demo.py --approve-plan --approve-send

What it does, in order:
    1. Registers SIPHI as an agent and receives the task.
    2. OBSERVE: fetches the source pages for the topic.
    3. ANALYZE: checks there is enough material; stops honestly if not.
    4. PLAN + PROPOSE: writes the plan; Gate 1 needs --approve-plan.
    5. EXECUTE: drafts the report (demo mode: extractive, 0 AI requests;
       live mode: Gemini free tier, needs GEMINI_API_KEY).
    6. VERIFY: checks every claim against the fetched sources, strictly.
    7. RECORD: writes everything to the SQLite database.
    8. REPORT: writes the draft and the daily report to demo-output/.
    9. Gate 2 needs --approve-send before the task can complete.

Without the approval flags the run stops at the gate and records the
stop — that is the system working, not a failure. Nothing is sent to
any customer by this script: delivery is a founder action after she
has read the draft.

Exit code 0 means the task completed. Exit code 1 means it stopped
(blocked, failed verification, kill switch) — the reason is printed
and written to demo-output/run-log.json.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
CORE_DIR = REPO_ROOT / "siphi-core"
sys.path.insert(0, str(CORE_DIR))

from killswitch import KillSwitch  # noqa: E402
from model_adapter import ModelAdapter  # noqa: E402
from orchestrator import BlockedError, Task, run_task  # noqa: E402
from recorder import Recorder  # noqa: E402
from reporter import build_daily_report  # noqa: E402

DEFAULT_TOPIC = "Opciones gratuitas de facturación CFDI para freelancers en México"

# Source URLs for the demo topic, found with a normal browser search on
# 9 Dec 2026. The prototype itself fetches and verifies every page —
# only the query-to-URL step is operator-supplied, because no-key web
# search is bot-blocked from this machine (see research.py). The run
# record says so. One of these (Clara) failed to fetch in testing and
# is listed here so the drop is visible, not hidden.
DEFAULT_SEED_URLS = [
    "https://www.clara.com/es-mx/recupera-facturas/blog/"
    "facturacion-freelancers-trabajadores-independientes",
    "https://news.culturacolectiva.com/noticias/mexico/"
    "como-facturar-siendo-freelance-mexico-guia-paso-a-paso/",
    "https://es.linkedin.com/pulse/"
    "programas-para-facturar-en-m%C3%A9xico-7-sistemas-de-pymes-ricardo-24fcc",
    "https://distritoemprendedor.com/blog/sistemas-facturacion-electronica-gratis",
    "https://www.mercadopago.com.mx/blog/herramientas-emitir-facturas-sin-errores",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default=DEFAULT_TOPIC,
                        help="Research topic (default: the CFDI demo topic)")
    parser.add_argument("--customer", default="Demo customer (no real customer yet)",
                        help="Customer the report is for")
    parser.add_argument("--task-id", default="",
                        help="Task id (default: demo-<date>-<time>)")
    parser.add_argument("--mode", choices=["demo", "live"], default="demo",
                        help="demo = extractive drafting, 0 requests; "
                             "live = Gemini free tier, needs GEMINI_API_KEY")
    parser.add_argument("--approve-plan", action="store_true",
                        help="Operator approval at Gate 1 (plan). Recorded as given by the operator.")
    parser.add_argument("--approve-send", action="store_true",
                        help="Operator approval at Gate 2 (draft). Recorded as given by the operator.")
    parser.add_argument("--db", default=str(REPO_ROOT / "data" / "siphi-local.db"),
                        help="SQLite database path")
    parser.add_argument("--seed-urls", default="",
                        help="Comma-separated source URLs (default: the demo list)")
    parser.add_argument("--out", default=str(REPO_ROOT / "demo-output"),
                        help="Output directory for the report and logs")
    args = parser.parse_args()

    task_id = args.task_id or (
        "demo-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    )
    seed_urls = (
        [u.strip() for u in args.seed_urls.split(",") if u.strip()]
        if args.seed_urls
        else DEFAULT_SEED_URLS
    )
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    adapter = None
    if args.mode == "live":
        adapter = ModelAdapter()
        if not adapter.gemini_key and not adapter.openrouter_key:
            print("LIVE mode needs GEMINI_API_KEY (or OPENROUTER_API_KEY) "
                  "in the environment. See PROTOTYPE-DEMO.md for how to get "
                  "a free key. Refusing to run live without one.")
            return 1

    recorder = Recorder(path=args.db)
    task = Task(id=task_id, topic=args.topic, customer=args.customer)
    task.plan_approved = args.approve_plan
    task.send_approved = args.approve_send

    print(f"SIPHI prototype demo — task {task_id} ({args.mode} mode)")
    print(f"Topic: {args.topic}")
    print(f"Approvals given by the operator: plan={args.approve_plan}, "
          f"send={args.approve_send}")

    status = "complete"
    try:
        result = run_task(task, recorder, adapter=adapter,
                          seed_urls=seed_urls, mode=args.mode,
                          kill_switch=KillSwitch())
    except BlockedError as exc:
        print(f"STOPPED at a gate: {exc}")
        result = task
        status = task.status
    except Exception as exc:  # kill switch, verification, anything else
        print(f"STOPPED: {type(exc).__name__}: {exc}")
        result = task
        status = task.status

    # Evidence, written whether the run completed or stopped.
    (out_dir / "report.md").write_text(
        result.report_md or "# No draft\n\nThe run stopped before a draft existed.\n"
    )
    (out_dir / "verification.json").write_text(
        json.dumps(result.verification, indent=2, ensure_ascii=False)
    )
    (out_dir / "daily-report.json").write_text(
        json.dumps(build_daily_report(recorder), indent=2, ensure_ascii=False)
    )
    run_log = {
        "task_id": task.id,
        "topic": task.topic,
        "customer": task.customer,
        "mode": args.mode,
        "status": result.status,
        "approvals_given_by_operator": {
            "plan": args.approve_plan, "send": args.approve_send,
        },
        "sources_fetched": [
            {"url": s.url, "title": s.title, "chars": len(s.text)}
            for s in result.sources
        ],
        "sources_dropped": result.dropped,
        "claims": len(result.draft.get("claims", [])),
        "verification": result.verification,
        "ai_requests_used": result.ai_requests_used,
        "provider_used": result.provider_used,
        "cost_mxn": 0.0,
        "revenue_mxn": 0.0,
        "search_note": (
            "Search providers are bot-blocked from this machine; source "
            "URLs were supplied by the operator (found with a normal "
            "browser search). The prototype fetched and verified every "
            "page itself."
        ),
        "history": result.history,
    }
    (out_dir / "run-log.json").write_text(
        json.dumps(run_log, indent=2, ensure_ascii=False)
    )
    recorder.close()

    print(f"Status: {result.status}")
    print(f"Sources fetched: {len(result.sources)}; dropped: {len(result.dropped)}")
    print(f"Claims: {len(result.draft.get('claims', []))}; "
          f"verification passed: {result.verification.get('passed')}")
    print(f"AI requests: {result.ai_requests_used} via {result.provider_used}")
    print(f"Output written to {out_dir}/")
    return 0 if result.status == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
