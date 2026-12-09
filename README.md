# SIPHI — Autonomous AI Business Operator

**Owner:** TECCEF.CORP
**Status:** working prototype — the first milestone is met: SIPHI completes a research-report workflow end to end in demo mode, verifies the result, records it, and produces a report. See `PROTOTYPE-DEMO.md` for the honest record of what the demo did (9 Dec 2026, task complete, 8 claims verified, $0 spent). Do not sell anything from this repository until the day-18 milestone in the feasibility report is met, and do not expose the dashboard to the internet until it has a login.

SIPHI is a small AI business operator, not a chatbot. It takes an approved task, does the work through a defined workflow, checks its own result, records everything it did, and reports measurable outcomes to its human owner. Nothing leaves the building — no email to a customer, no payment, no public post — without a human saying yes.

## What SIPHI sells first

One service: **business research and reporting**. A customer asks for research on a topic; SIPHI researches it on the web, drafts a sourced report, verifies every claim against its sources, and delivers it after the founder has read and approved it. See `docs/service-catalogue.md` for the exact scope and what it does not promise.

The other services in the founding brief (customer-inquiry management, administrative workflow automation) come later, after the first service has a paying customer. One service first.

## The stack — $0 a month

| Layer | Choice | Why |
|---|---|---|
| Intelligence | Google Gemini API free tier (primary), OpenRouter `:free` models (fallback), behind one adapter in `siphi-core/model_adapter.py` | The only permanent no-card free tier from a major provider; the adapter makes the provider swappable so no single cut can kill the product |
| Execution | Activepieces Community Edition, self-hosted | MIT licence — the only workflow engine in the comparison whose licence clearly allows selling services built on it (n8n Community's Sustainable Use Licence does not) |
| Data | Neon free Postgres (SQLite locally while building) | Free Postgres that does not expire and wakes itself |
| Interface | Small dashboard in `dashboard/` (FastAPI + plain HTML) | Built by the founder; holds no customer data anywhere else |
| Hosting | Oracle Cloud Always Free, one Ampere A1 VM (2 OCPU, 12 GB RAM) | The only genuinely free always-on server found |

Full reasoning, prices and free-tier limits: see the feasibility report in the goal workspace (`siphi-feasibility-report.md`, checked 9 Dec 2026). Verify every price and limit on the vendor's own page before spending money or promising a customer anything.

## The operating cycle

Every task runs the same nine steps, in order:

1. **OBSERVE** — find the material (web research).
2. **ANALYZE** — decide whether there is enough good material; if not, stop and say so.
3. **PLAN** — write a short plan (sections, sources, expected AI requests).
4. **PROPOSE** — show the plan to the founder.
5. **EXECUTE** — run the approved workflow.
6. **VERIFY** — check the draft: every claim must trace to a fetched source.
7. **RECORD** — write the task, plan, sources, requests used, time spent and verification result to the database.
8. **REPORT** — show the draft and the daily report on the dashboard.
9. **IMPROVE** — use the record to refine the next workflow.

**A task is never reported complete unless verification passed.** A draft with no verification step is not done. A report sent without approval is a failure, not a success. A task with no database row did not happen.

## How to approve work — the two gates

There are two human gates, and both are hard stops in `siphi-core/orchestrator.py`:

- **Gate 1 — before work starts:** the orchestrator proposes a plan and its expected cost (in AI requests and time). The founder approves or rejects it on the dashboard. No approval, no work.
- **Gate 2 — before anything leaves:** the finished draft is shown to the founder. Only after approval does SIPHI send it to a customer. Drafts are never sent automatically.

There is also a **kill switch** on the dashboard that stops all workflows immediately.

## How to run it (development, on your own machine)

```bash
# 1. Clone and enter the repo
git clone https://github.com/BigOn1110/siphi.git
cd siphi

# 2. Copy the settings file and fill in your own keys (never commit the real one)
cp .env.example .env

# 3. Run the tests (creates a venv, installs requirements.txt, runs the suite)
./scripts/run_tests.sh

# 4. Run the demo — one research-report workflow end to end, in demo mode
python3 run_demo.py --approve-plan --approve-send
# Output goes to demo-output/ (report.md, verification.json, daily-report.json,
# run-log.json). See PROTOTYPE-DEMO.md for what the demo did and what is
# simulated. For a live run with a real Gemini free-tier key, see
# PROTOTYPE-DEMO.md, "Live run".

# 5. Start the dashboard (localhost only — no login yet)
uvicorn dashboard.app:app --host 127.0.0.1 --port 8000
```

Server install: see `scripts/setup.sh` and `docs/operations.md`.

## Rules of this repository

- **No real API key, password, or customer record is ever committed.** `.env.example` shows the names; the real values live only on the server. If a key is ever exposed, rotate it immediately.
- **No projected revenue is presented as real revenue.** The `money` table holds actual costs and actual revenue only.
- **Every decision is dated and written down** in `docs/decisions.md`. When a free tier changes, the response goes there.
- **Grow only when a new file is actually needed.** This structure is the starting point, not a wish list.

## Layout

```
siphi/
├── README.md                  # This file
├── PROTOTYPE-DEMO.md          # Honest record of the first demo run (9 Dec 2026)
├── run_demo.py                # Demo runner: full cycle in demo or live mode
├── LICENSE                    # MIT for SIPHI's own code
├── .env.example               # Every setting, with fake values
├── .gitignore                 # Never commit real keys or customer data
├── requirements.txt           # Dashboard dependencies (core needs only stdlib)
├── demo-output/               # Demo evidence (gitignored): report, verification, logs
├── docs/                      # architecture, operations, service catalogue, decisions
├── siphi-core/                # orchestrator, model adapter, verifier, recorder, reporter
├── workflows/                 # Activepieces workflow: research → draft report (skeleton; the prototype runs locally in Python, Activepieces import is a later step)
├── dashboard/                 # FastAPI app: tasks, approvals, customers, daily report
├── data/                      # schema.sql; backups/ (never commit real customer data)
├── tests/                     # verifier, recorder, adapter, orchestrator, dashboard tests
└── scripts/                   # setup.sh (Oracle VM), backup.sh (database dump), run_tests.sh
```
