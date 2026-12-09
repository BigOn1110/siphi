#!/usr/bin/env bash
# SIPHI setup — install on a fresh Oracle Cloud Always Free VM (Ampere A1).
# Run this on the VM, not on your own computer. Read it before running it:
# every step is explained, and the steps that need a human (sign-ups, keys)
# stop and tell you so.
#
# From the feasibility report, Phase 0 (days 1–3):
#   1. GitHub repo exists (this repo).
#   2. Oracle VM provisioned (2 OCPU, 12 GB RAM) in a region with capacity.
#   3. Neon project created, schema.sql applied.
#   4. Gemini + OpenRouter keys obtained (AI Studio / OpenRouter, no card).
#   5. docs/decisions.md started (already in this repo).
set -euo pipefail

echo "== SIPHI setup: Oracle Always Free VM =="
echo "If any step fails, stop and read the error — do not skip ahead."

# 1. System packages (Ubuntu image; on Oracle Linux use dnf instead).
echo "[1/7] Updating system packages..."
sudo apt-get update -y
sudo apt-get upgrade -y
sudo apt-get install -y git curl python3 python3-venv python3-pip postgresql-client

# 2. Docker (runs Activepieces Community Edition).
echo "[2/7] Installing Docker..."
if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker "$USER"
    echo "Docker installed. Log out and back in for the group change, then re-run this script."
fi
docker --version

# 3. Clone the repo.
echo "[3/7] Cloning the SIPHI repo..."
if [ ! -d "$HOME/siphi" ]; then
    git clone https://github.com/BigOn1110/siphi.git "$HOME/siphi"
fi
cd "$HOME/siphi"

# 4. Python environment.
echo "[4/7] Creating the Python environment..."
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip
# TODO: requirements.txt does not exist yet. Create it first (fastapi,
# uvicorn, jinja2, httpx) and uncomment the next line:
# pip install -r requirements.txt

# 5. Settings — the human step. Keys live only on this server.
echo "[5/7] Settings..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "STOP: edit .env now and add your real keys (Gemini, OpenRouter,"
    echo "Neon DATABASE_URL, Activepieces). Never commit .env."
    echo "Then run: psql \"\$DATABASE_URL\" -f data/schema.sql"
    exit 0
fi

# 6. Database schema (Neon Postgres).
echo "[6/7] Applying the database schema..."
# shellcheck disable=SC1091
set -a; source .env; set +a
psql "$DATABASE_URL" -f data/schema.sql

# 7. Tests — the skeleton must pass before anything else is built on it.
echo "[7/7] Running the tests..."
python3 -m unittest discover -s tests -v

echo "== Setup done. Next: start Activepieces (see docs/operations.md) and"
echo "   build the model adapter (feasibility report, Phase 1, day 4–10). =="
