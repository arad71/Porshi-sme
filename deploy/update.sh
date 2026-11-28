#!/usr/bin/env bash
# Update to the latest code from GitHub. Backs up first; deploy.sh then rebuilds, migrates the
# database and restarts. Data, certificates, APKs and .env are kept.
#   sudo ./deploy/update.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> Backing up database first"
./deploy/backup.sh || { echo "!! backup failed - stopping. Fix it, or run deploy/deploy.sh yourself." >&2; exit 1; }

echo "==> Pulling latest code"
git pull --ff-only

exec ./deploy/deploy.sh
