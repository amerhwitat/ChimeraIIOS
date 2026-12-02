#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT/build/mobile-flash-gui}"
mkdir -p "$OUT"
for file in desktop/web-shell/mobile-flash.html desktop/web-shell/shell.css desktop/web-shell/README.md tools/mobile-flash/README.md tools/mobile-flash/build-gui.sh tools/mobile-flash/build-mobile-image.sh tools/mobile-flash/flash-mobile.sh tools/mobile-flash/identify-device.sh tools/mobile-flash/backup-user-data.sh tools/mobile-flash/verify-user-backup.sh tools/mobile-flash/restore-user-data.sh tools/mobile-flash/firmware-manifest.example.json; do
  [[ -s "$ROOT/$file" ]] || { echo "Missing GUI package input: $file" >&2; exit 2; }
  mkdir -p "$OUT/$(dirname "$file")"
  cp -f "$ROOT/$file" "$OUT/$file"
done
cat > "$OUT/README.txt" <<'EOF'
Koronos Mobile Flash GUI package
Open desktop/web-shell/mobile-flash.html in a modern browser.
The browser UI does not execute host commands or silently access devices.
Use the included read-only identification and host-side flashing scripts.
Only OEM-authorized, exact-model firmware is supported. No security bypasses.
EOF
TMP_ZIP="$(mktemp "${TMPDIR:-/tmp}/koronos-mobile-flash.XXXXXX.zip")"
rm -f "$TMP_ZIP" # zip(1) must create a new archive, not update mktemp\x27s empty file
trap 'rm -f "$TMP_ZIP"' EXIT
(
 cd "$OUT"
 zip -qr "$TMP_ZIP" desktop tools README.txt
)
mv -f "$TMP_ZIP" "$OUT/mobile-flash-gui.zip"
trap - EXIT
sha256sum "$OUT/mobile-flash-gui.zip" | tee "$OUT/mobile-flash-gui.zip.sha256"
echo "GUI package: $OUT/mobile-flash-gui.zip"
