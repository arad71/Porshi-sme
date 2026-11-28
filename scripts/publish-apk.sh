#!/usr/bin/env bash
# Put a built Android APK on the website so shops can download it.
#
#   ./scripts/publish-apk.sh path/to/build.apk
#
# Copies the APK to website/downloads/ (versioned file + a stable "hisab-khata.apk" name) and writes
# website/downloads/latest.json, which the website's download section reads (version, size, date).
# With docker compose, website/downloads is mounted into nginx, so no rebuild or restart is needed.
set -euo pipefail

APK="${1:?usage: publish-apk.sh path/to/app.apk}"
[ -f "$APK" ] || { echo "No such file: $APK" >&2; exit 1; }

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/website/downloads"
VERSION="$(python3 -c "import json;print(json.load(open('$ROOT/app/app.json'))['expo']['version'])")"
mkdir -p "$OUT"

cp "$APK" "$OUT/hisab-khata-$VERSION.apk"
cp "$APK" "$OUT/hisab-khata.apk"
SIZE_MB="$(python3 -c "import os;print(round(os.path.getsize('$APK')/1048576,1))")"
SHA="$(sha256sum "$APK" | cut -d' ' -f1)"

# keep any iOS link already set in latest.json
IOS_URL="$(python3 -c "import json;print(json.load(open('$OUT/latest.json')).get('ios_url',''))" 2>/dev/null || true)"

python3 - "$OUT/latest.json" "$VERSION" "$SIZE_MB" "$SHA" "$IOS_URL" <<'EOF'
import json, sys, datetime
path, version, size, sha, ios = sys.argv[1:]
json.dump({
    "version": version,
    "android_url": "/downloads/hisab-khata.apk",
    "android_size_mb": float(size),
    "sha256": sha,
    "updated": datetime.date.today().isoformat(),
    "ios_url": ios,
}, open(path, "w"), indent=2)
EOF

echo "Published version $VERSION ($SIZE_MB MB) -> $OUT"
