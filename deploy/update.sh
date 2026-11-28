#!/usr/bin/env bash
# Pull the latest code from GitHub and rebuild. Data (database, certificates, APKs) is kept.
#   sudo ./deploy/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> Backing up database first"
./deploy/backup.sh || echo "!! backup failed — continuing"

echo "==> Pulling latest code"
git pull --ff-only

echo "==> Rebuilding and restarting"
docker compose up -d --build --remove-orphans
docker image prune -f >/dev/null

PORT="$(grep -E '^WEB_PORT=' .env | cut -d= -f2 || true)"
PORT="${PORT:-8080}"
for _ in $(seq 1 60); do
  curl -fsS --max-time 3 "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && { echo "==> Healthy"; exit 0; }
  sleep 3
done
docker compose logs --tail 50 api web
echo "xx Site not healthy after update — see logs above" >&2
exit 1
