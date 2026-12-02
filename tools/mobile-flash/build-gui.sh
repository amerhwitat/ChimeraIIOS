#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT/build/mobile-flash-gui}"
mkdir -p "$OUT"
for file in desktop/web-shell/mobile-flash.html desktop/web-shell/shell.css tools/mobile-flash/README.md tools/mobile-flash/build-mobile-image.sh tools/mobile-flash/flash-mobile.sh tools/mobile-flash/firmware-manifest.example.json; do
  [[ -s "$ROOT/$file" ]] || { echo "Missing GUI package input: $file" >&2; exit 2; }
  mkdir -p "$OUT/$(dirname "$file")"
  cp -f "$ROOT/$file" "$OUT/$file"
done
cat > "$OUT/README.txt" <<'EOF'
Koronos Mobile Flash GUI package
Open desktop/web-shell/mobile-flash.html in a modern browser.
The browser UI does not execute host commands or silently access devices.
Use the included host-side scripts and follow README.md for firmware validation.
This package supports authorized devices only; it does not bypass OEM locks,
Verified Boot, FRP, device-owner controls, or vendor authorization.
EOF
# Build outside the package tree so repeat runs never include the previous ZIP.
TMP_ZIP="$(mktemp "${TMPDIR:-/tmp}/koronos-mobile-flash.XXXXXX.zip")"
trap 'rm -f "$TMP_ZIP"' EXIT
(
 cd "$OUT"
 zip -qr "$TMP_ZIP" desktop README.txt
)
mv -f "$TMP_ZIP" "$OUT/mobile-flash-gui.zip"
trap - EXIT
sha256sum "$OUT/mobile-flash-gui.zip"
echo "GUI package: $OUT/mobile-flash-gui.zip"
