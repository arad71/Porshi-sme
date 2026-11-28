#!/usr/bin/env bash
# Restore the database from a backup. THIS REPLACES ALL CURRENT DATA.
#
#   sudo ./deploy/restore.sh                         # newest backup in /var/backups/porshi-sme
#   sudo ./deploy/restore.sh /path/sme-XXXX.sql.gz.age
#   sudo KEY=/path/key.txt ./deploy/restore.sh FILE  # private key elsewhere (default /root/porshi-sme-backup-key.txt)
#
# To restore from off-site storage, first download the file (e.g. from the Contabo/B2 web console) to the server.
set -euo pipefail
cd "$(dirname "$0")/.."

KEY="${KEY:-/root/porshi-sme-backup-key.txt}"
# shellcheck disable=SC2012  # our own fixed-format file names
FILE="${1:-$(ls -1t /var/backups/porshi-sme/sme-*.sql.gz* 2>/dev/null | head -1 || true)}"
[ -n "$FILE" ] && [ -f "$FILE" ] || { echo "No backup file found" >&2; exit 1; }

echo "Restore from: $FILE ($(du -h "$FILE" | cut -f1), $(date -r "$FILE" '+%Y-%m-%d %H:%M'))"
echo "This REPLACES every shop's current data with the data in that backup."
read -r -p "Type RESTORE to continue: " answer
[ "$answer" = "RESTORE" ] || { echo "Cancelled"; exit 1; }

echo "==> Safety backup of current data first"
./deploy/backup.sh || echo "!! safety backup failed — continuing"

decrypt() {
  if [[ "$FILE" == *.age ]]; then
    [ -f "$KEY" ] || { echo "Private key not found at $KEY (set KEY=...)" >&2; exit 1; }
    age -d -i "$KEY" "$FILE"
  else
    cat "$FILE"
  fi
}

echo "==> Stopping the API"
docker compose stop api
echo "==> Restoring"
decrypt | gunzip | docker compose exec -T db psql -U sme -d sme -v ON_ERROR_STOP=0 -q >/dev/null
echo "==> Starting the API (re-applies migrations and database permissions)"
docker compose up -d api
echo "==> Done"
