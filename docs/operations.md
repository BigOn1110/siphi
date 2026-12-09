# SIPHI — Operations

How to start, stop, back up, and restore SIPHI. Write down every change to this file in `docs/decisions.md` — the project must survive a bad week, and that only works if the routine is written here, not in one person's head.

## Where SIPHI runs

One Oracle Cloud Always Free Ampere A1 VM (2 OCPU, 12 GB RAM, 200 GB disk). On it: Activepieces Community Edition (Docker), the dashboard (FastAPI), and the database connection to Neon Postgres. Nothing else is needed on the server.

TODO: record the real VM region, public IP, and SSH user in the server's own notes (never in this repo).

## Start SIPHI

```bash
# On the VM, from the repo directory:
ssh <user>@<vm-host>            # host from ORACLE_VM_HOST in .env (not in the repo)
cd siphi

# 1. Start Activepieces (Docker)
docker compose up -d            # TODO: add docker-compose.yml for Activepieces CE

# 2. Start the dashboard
source .venv/bin/activate
uvicorn dashboard.app:app --host 0.0.0.0 --port 8000

# 3. Check both are up
curl http://localhost:8080       # Activepieces — should answer
curl http://localhost:8000       # Dashboard — should answer
```

TODO: the dashboard is a skeleton; `uvicorn dashboard.app:app` will not serve a finished product until the routes are wired to the recorder (see README).

## Stop SIPHI

```bash
# Stop the dashboard: Ctrl+C in its terminal, or kill the uvicorn process.
# Stop Activepieces:
docker compose down
```

### Kill switch (stop all work immediately)

The dashboard has a kill-switch button. It sets a flag that the orchestrator checks before every step; a running workflow stops at the next step boundary. If the dashboard is unreachable, stop Activepieces directly (`docker compose down`) — no workflow can run without it.

TODO: implement the kill-switch flag in the database and the check in `siphi-core/orchestrator.py`.

## Back up

```bash
# Weekly, and before any change to the server:
./scripts/backup.sh
```

That script dumps the Neon database to `data/backups/siphi-YYYYMMDD-HHMM.sql.gz`. Copy the dump off the VM (for example, download it to the founder's computer) — a backup that lives on the same machine as the data is not a backup. Neon's own restore history is only 6 hours; it is not a backup strategy.

## Restore

```bash
# On a fresh database (Neon project, or local Postgres):
gunzip -c data/backups/siphi-YYYYMMDD-HHMM.sql.gz | psql "$DATABASE_URL"
# Then run the tests:
python3 -m unittest discover -s tests -v
```

## Weekly routine (do this every week, no exceptions)

1. Run `./scripts/backup.sh` and copy the dump off the VM.
2. Check Neon usage (compute-hours, storage, egress) on the Neon dashboard. The free tier is 100 compute-hours a month; batch work only, no polling loops.
3. Check Gemini and OpenRouter usage against their daily caps. Gemini main models are about 20 requests a day; Flash-Lite about 500.
4. Check the Oracle VM is still running and has real activity. Oracle may reclaim an Always Free instance if CPU, network, and memory all stay under 20% for 7 days — keep real work running, and keep the move plan below ready.

## If Oracle reclaims the VM or sign-up fails

- Sign-up "out of capacity": retry in another region or at another time. The home region cannot be changed after sign-up.
- Reclaimed instance: restore the database dump to a new Neon project (or the same one), reinstall on a $5–$12/month VPS (Hetzner or DigitalOcean) with `scripts/setup.sh`, and re-point `ACTIVEPIECES_URL` and `DATABASE_URL`. The whole stack is designed to move; no layer depends on Oracle specifically.
- While building (before the first customer), a home computer is an acceptable fallback — but customer data must not live on a personal machine once a paying customer exists.

## If a free tier is cut

Do not panic and do not buy a subscription the same day. The model adapter exists for exactly this: change the provider and model in `.env`, run the adapter test (`tests/test_adapter.py`), and record the change in `docs/decisions.md`. Free tiers have been cut before (Groq, Dec 2026; Gemini quotas, Dec 2025; Oracle, June 2026). Expect it again.
