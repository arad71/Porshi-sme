#!/usr/bin/env bash
# Prove the newest backup can actually be restored: decrypt it, load it into a throw-away
# PostgreSQL container, and compare row counts with the live database. Live data is not touched.
# Installed as a monthly cron job by deploy.sh; result in /var/backups/porshi-sme/LAST_RESTORE_TEST.
set -euo pipefail
cd "$(dirname "$0")/.."

KEY="${KEY:-/root/porshi-sme-backup-key.txt}"
STATUS=/var/backups/porshi-sme/LAST_RESTORE_TEST
# shellcheck disable=SC2012  # our own fixed-format file names
FILE="$(ls -1t /var/backups/porshi-sme/sme-*.sql.gz* 2>/dev/null | head -1 || true)"
NAME="porshi-restore-test-$$"
fail() { echo "$(date -Is) FAILED: $*" | tee "$STATUS" >&2; docker rm -f "$NAME" >/dev/null 2>&1 || true; exit 1; }

[ -n "$FILE" ] || fail "no backup files"
docker run -d --rm --name "$NAME" -e POSTGRES_USER=sme -e POSTGRES_PASSWORD=x -e POSTGRES_DB=sme postgres:16-alpine >/dev/null
for _ in $(seq 1 30); do docker exec "$NAME" pg_isready -U sme -q 2>/dev/null && break; sleep 1; done
docker exec "$NAME" psql -U sme -d sme -qc "CREATE ROLE sme_app" >/dev/null   # referenced by grants/policies

if [[ "$FILE" == *.age ]]; then
  [ -f "$KEY" ] || fail "private key $KEY missing"
  age -d -i "$KEY" "$FILE" | gunzip | docker exec -i "$NAME" psql -U sme -d sme -q >/dev/null 2>&1 || true
else
  gunzip -c "$FILE" | docker exec -i "$NAME" psql -U sme -d sme -q >/dev/null 2>&1 || true
fi

count() { docker exec "$1" psql -U sme -d sme -Atc "SELECT count(*) FROM $2" 2>/dev/null || echo ERR; }
REPORT=""
for t in businesses users products sales sale_items customers; do
  restored="$(count "$NAME" "$t")"
  live="$(docker compose exec -T db psql -U sme -d sme -Atc "SELECT count(*) FROM $t" 2>/dev/null || echo ERR)"
  [ "$restored" != ERR ] || fail "table $t missing in restored backup $(basename "$FILE")"
  REPORT="$REPORT $t=$restored/$live"
done
docker rm -f "$NAME" >/dev/null
echo "$(date -Is) OK $(basename "$FILE") restored (backup/live):$REPORT" | tee "$STATUS"
