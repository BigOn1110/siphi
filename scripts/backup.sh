#!/usr/bin/env bash
# SIPHI backup — dump the Neon database to a dated file.
# Run weekly, and before any change to the server (see docs/operations.md).
# The dump may contain real customer data: copy it off the VM after it is
# made. A backup that lives on the same machine as the data is not a backup.
# Neon's own restore history is only 6 hours — it is not a backup strategy.
set -euo pipefail

cd "$(dirname "$0")/.."   # repo root, wherever the script is called from

if [ -z "${DATABASE_URL:-}" ]; then
    # shellcheck disable=SC1091
    if [ -f .env ]; then set -a; source .env; set +a; fi
fi
if [ -z "${DATABASE_URL:-}" ]; then
    echo "ERROR: DATABASE_URL is not set (and no .env was found)." >&2
    exit 1
fi

STAMP="$(date +%Y%m%d-%H%M)"
OUT="data/backups/siphi-${STAMP}.sql.gz"
mkdir -p data/backups

pg_dump "$DATABASE_URL" | gzip > "$OUT"
echo "Backup written: $OUT"
echo "Copy it off this VM now (for example: scp $OUT <your-computer>:~/siphi-backups/)"
ls -la "$OUT"
