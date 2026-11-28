#!/usr/bin/env bash
# Encrypted database backup, kept on this server for 14 days and (if configured) copied off-site for 30.
# Installed as a daily cron job by deploy.sh. Run by hand any time:  sudo ./deploy/backup.sh
#
#   encryption : age, using BACKUP_AGE_RECIPIENT (public key) from .env. Only someone holding the private
#                key (/root/porshi-sme-backup-key.txt + your own safe copy) can read a backup.
#   off-site   : any S3-compatible storage (Contabo Object Storage, Backblaze B2, Wasabi, AWS…) via rclone,
#                when BACKUP_S3_BUCKET etc. are set. Unencrypted backups are never uploaded.
# Restore: deploy/restore.sh
set -euo pipefail
cd "$(dirname "$0")/.."

envget() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
RECIPIENT="$(envget BACKUP_AGE_RECIPIENT)"
BUCKET="$(envget BACKUP_S3_BUCKET)"
PREFIX="$(envget BACKUP_S3_PREFIX)"; PREFIX="${PREFIX:-porshi-sme}"

DEST=/var/backups/porshi-sme
mkdir -p "$DEST"
chmod 700 "$DEST"
STAMP="$(date +%Y%m%d-%H%M)"
RAW="$DEST/.sme-$STAMP.sql.gz.tmp"
trap 'rm -f "$RAW"' EXIT

docker compose exec -T db pg_dump -U sme --clean --if-exists sme | gzip > "$RAW"
[ -s "$RAW" ] || { echo "$(date -Is) backup FAILED: empty dump" >&2; exit 1; }

if [ -n "$RECIPIENT" ] && command -v age >/dev/null 2>&1; then
  FILE="$DEST/sme-$STAMP.sql.gz.age"
  age -r "$RECIPIENT" -o "$FILE.tmp" "$RAW"
  mv "$FILE.tmp" "$FILE"
else
  FILE="$DEST/sme-$STAMP.sql.gz"
  mv "$RAW" "$FILE"
  echo "$(date -Is) WARNING: backup is NOT encrypted (no BACKUP_AGE_RECIPIENT or 'age' missing; re-run deploy.sh)" >&2
fi
chmod 600 "$FILE"
find "$DEST" -maxdepth 1 -name 'sme-*.sql.gz*' -mtime +14 -delete
echo "$(date -Is) backup ok: $FILE ($(du -h "$FILE" | cut -f1))"

# ---- off-site copy ----
if [ -n "$BUCKET" ]; then
  if [[ "$FILE" != *.age ]]; then
    echo "$(date -Is) off-site copy SKIPPED: refusing to upload an unencrypted backup" >&2
    exit 1
  fi
  rclone() {
    docker run --rm -v "$DEST:/data:ro" \
      -e RCLONE_CONFIG_OFFSITE_TYPE=s3 \
      -e RCLONE_CONFIG_OFFSITE_PROVIDER="$(envget BACKUP_S3_PROVIDER)" \
      -e RCLONE_CONFIG_OFFSITE_ENDPOINT="$(envget BACKUP_S3_ENDPOINT)" \
      -e RCLONE_CONFIG_OFFSITE_ACCESS_KEY_ID="$(envget BACKUP_S3_ACCESS_KEY)" \
      -e RCLONE_CONFIG_OFFSITE_SECRET_ACCESS_KEY="$(envget BACKUP_S3_SECRET_KEY)" \
      -e RCLONE_CONFIG_OFFSITE_NO_CHECK_BUCKET=true \
      rclone/rclone:1 "$@"
  }
  rclone copy "/data/$(basename "$FILE")" "offsite:$BUCKET/$PREFIX/" --quiet
  rclone delete "offsite:$BUCKET/$PREFIX/" --min-age 30d --include 'sme-*.age' --quiet || true
  echo "$(date -Is) off-site ok: $BUCKET/$PREFIX/$(basename "$FILE")"
fi
