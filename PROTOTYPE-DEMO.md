# SIPHI prototype — demo record

**Date of the demo run:** 9 December 2026, ~22:26 CST
**Task id:** `demo-20261209-222630`
**Status: COMPLETE** — SIPHI ran the full business-research workflow end to end, verified the result, recorded it, and produced a report. Exit code 0.

This file is the honest record of what the demo did and did not do. Read it before showing the demo to anyone.

## How to run the demo

```bash
cd siphi
python3 run_demo.py --approve-plan --approve-send
```

- `--approve-plan` is Gate 1 (the operator approves the plan). `--approve-send` is Gate 2 (the operator approves the draft). Without them the run stops at the gate and records the stop — that is the system working, not a failure.
- `--topic "your topic"` and `--seed-urls "url1,url2"` change the topic and the sources. `--mode live` runs the real provider path (see "Live run" below). `--db` changes the SQLite database; the default is `data/siphi-local.db`.
- The output goes to `demo-output/`: `report.md` (the draft), `verification.json`, `daily-report.json`, `run-log.json`.
- Tests: `./scripts/run_tests.sh` (creates a venv, installs `requirements.txt`, runs the whole suite). The core tests need only the standard library; the dashboard tests need FastAPI.

## What the demo actually did

**Topic:** "Opciones gratuitas de facturación CFDI para freelancers en México"
**Customer:** "Demo customer (no real customer yet)" — there is no real customer. Nothing was delivered to anyone.

**The full cycle, every step recorded in the database:**

| Step | What happened |
|---|---|
| OBSERVE | Fetched 4 source pages (see below); 1 source dropped because it could not be fetched. |
| ANALYZE | 4 sources, 39,838 characters of text — enough material, so it proceeded. |
| PLAN | Plan written: 0 AI requests expected in demo mode. |
| PROPOSE | Plan shown for approval — Gate 1. |
| EXECUTE | Draft written: 8 claims, 0 AI requests (demo extractive mode). |
| VERIFY | Strict verification passed: 0 flagged claims, 0 link errors, 0 unchecked links. |
| RECORD | Task, 4 sources, agent registration, 12 history rows written to SQLite. |
| REPORT | Draft shown for approval — Gate 2. Daily report written. |
| IMPROVE | Lesson recorded in the history: verification passed, 4 sources used, 1 dropped, 0 AI requests. |
| COMPLETE | Verified, both gates approved, recorded. |

**Sources fetched and verified:**

1. Cultura Colectiva — "Cómo facturar siendo freelance en México 2026" — 10,169 characters
2. LinkedIn Pulse — "7 Programas para facturar en México" — 12,942 characters
3. Distrito Emprendedor — "Sistemas de facturación electrónica 4.0 gratis" — 4,473 characters
4. Mercado Pago — "Herramientas online para emitir facturas sin errores" — 12,254 characters

**Source dropped:** Clara (facturación para freelancers) — the connection closed while fetching. It was dropped, never quoted, and the drop is in the run log.

**Verification, for real:** every claim in the draft was checked against the page it cites (40% significant-word overlap), and every link in the draft was re-checked live. All 8 claims passed. The database holds the evidence: task `demo-20261209-222630` is `complete`, both approvals are recorded (`plan_approved=1`, `send_approved=1`), agent `siphi-1` is registered, and the history has 12 rows with no duplicates.

**Cost and revenue:** $0 spent, $0 earned. The money table is empty — no money moved. The daily report says cost 0.0, revenue 0.0, 1 task complete, 0 blocked, 0 AI requests.

## What is simulated vs real

| Part | Real or simulated |
|---|---|
| Agent registration (`siphi-1`, TECEEF Corp) | Real — written to the database. |
| Receiving the task | Real — a RECEIVED audit row. |
| Fetching source pages | Real — live HTTP fetches, verified character counts. |
| Web search (find the sources) | **Simulated by the operator.** No-key search is bot-blocked from this machine (DuckDuckGo anomaly page, Bing unrelated results, Mojeek captcha, Yahoo 403, Brave 429). The source URLs were found with a normal browser search and given to the demo. The prototype fetched and verified every page itself; only the query-to-URL step is operator-supplied. The run log says so. |
| Drafting the report | **Simulated in demo mode.** The draft is extractive: sentences copied from the fetched sources, each carrying its source URL. No AI model was called. 0 AI requests. |
| Drafting in live mode | Real provider path (Gemini free tier via the model adapter) — wired and tested with a stub, **not yet run with a real key**. See "Live run". |
| Verification | Real — claim-vs-source overlap and live link checks. |
| Recording | Real — SQLite rows (task, sources, agent, history). |
| Report | Real — `demo-output/report.md` is the draft SIPHI produced. |
| Approval gates | Real — the run stops without the flags, and the dashboard writes approvals to the database. |
| Kill switch | Real — a flag file the orchestrator checks before every step. |
| Dashboard | Real — FastAPI app reading the same database. **No login yet: do not expose it to the internet.** |
| Activepieces workflow | **Not executed.** `workflows/research-report.json` is still a skeleton for later import. The prototype executes locally in Python. |
| Customer, revenue, delivery | None. Demo customer, $0, nothing sent. |

## What went wrong — and what was fixed

**The first demo attempt failed verification.** The draft itself was fine (0 flagged claims), but the link checker reported the Mercado Pago URL as unchecked: it sent `HEAD` with Python-urllib's default `User-Agent` and got blocked. The strict verifier correctly failed the run (`verification_failed`, exit code 1) instead of passing an unchecked link. The fix: the link checker now sends a browser `User-Agent` on both HEAD and GET. The failed attempt's database was deleted and the demo was re-run cleanly from scratch — the successful run above is the second attempt, and this paragraph is its record. The fix is covered by the verifier tests.

**Draft quality limits (known, not hidden):** the extractive draft reads like quoted fragments, not a written report — one claim is a page meta-description merged with its title. It passed verification because the words really are in the source, but a human would rewrite it. The "What could not be verified" section says the sources did not cover "gratuitas" in enough detail — that is a literal-keyword quirk (the sources say "gratuito"/"gratis", not the exact word "gratuitas"). Live-mode drafting with a real model should produce a proper report; that is the next thing to prove.

## Live run — what the founder must supply

The live path is wired. To run it with a real model:

1. **Get a free Gemini API key.** Go to [Google AI Studio](https://aistudio.google.com/) and sign in with your Google account. Click **Get API key** (or "Create API key"). Create it in a Google Cloud project — no credit card is needed for the free tier. Copy the key.
2. **Put the key in the environment — never in a file or in the code.**
   ```bash
   export GEMINI_API_KEY="paste-your-key-here"
   ```
   Keep the terminal session open, or add the line to your shell profile. The key is read from the environment only; SIPHI never writes it anywhere.
3. **Run the demo in live mode:**
   ```bash
   python3 run_demo.py --mode live --approve-plan --approve-send
   ```
   The draft is then written by Gemini Flash-Lite on the free tier (about 500 requests a day). The run log records the provider used and the request count.
4. **Read the draft before anything is sent.** Gate 2 still applies — nothing is delivered without approval, and this script sends nothing at all.

**Two warnings before a live run with a real customer:**
- On the free tier, Google may use your prompts and responses to improve its models. **Never send a client's confidential information through the free tier.** Tell the client in writing how their data is handled.
- The free tier can be cut without warning. If the run stops with a quota error, that is the provider, not a bug — the run log will say so.

## Dashboard

```bash
pip install -r requirements.txt
uvicorn dashboard.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 — task list, approval screen (Gate 1 and Gate 2), customers and revenue, daily report, and the kill switch. Approvals written here are read by the orchestrator, so approving on the dashboard really does unblock a task. **There is no login yet. Run it on localhost or behind SSH only; do not expose it to the internet and do not put real customer data behind it until login is added.**

## What is still not done

- Live-mode run with a real Gemini key (needs the founder's key — see above).
- The Agent Exchange investigation and build-vs-integrate comparison (Olas, TaskMarket, MCP/A2A) — separate work, completed 9 Dec 2026; see `agent-exchange-investigation.md` in the goal workspace.
- Activepieces import of the workflow — the prototype runs locally in Python; the workflow JSON is still a skeleton.
- Dashboard login, Neon Postgres, Oracle Cloud deployment — all planned, none built yet.
- A real first customer.
