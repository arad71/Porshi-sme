#!/usr/bin/env bash
# Dump the PostgreSQL database to /var/backups/porshi-sme and keep the last 14 days.
# Installed as a daily cron job by deploy.sh. Restore with:
#   gunzip -c /var/backups/porshi-sme/sme-YYYYmmdd-HHMM.sql.gz | docker compose exec -T db psql -U sme sme
set -euo pipefail
cd "$(dirname "$0")/.."

DEST=/var/backups/porshi-sme
mkdir -p "$DEST"
chmod 700 "$DEST"
FILE="$DEST/sme-$(date +%Y%m%d-%H%M).sql.gz"

docker compose exec -T db pg_dump -U sme --clean --if-exists sme | gzip > "$FILE.tmp"
mv "$FILE.tmp" "$FILE"
find "$DEST" -name 'sme-*.sql.gz' -mtime +14 -delete
echo "$(date -Is) backup ok: $FILE ($(du -h "$FILE" | cut -f1))"
