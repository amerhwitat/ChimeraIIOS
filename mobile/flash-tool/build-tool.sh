#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "$0")/../.." && pwd)"
if [[ $# -gt 0 ]]; then OUT="$1"; else OUT="$ROOT/dist/mobile-flash-tool"; fi
mkdir -p "$OUT"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/chimera-mobile-flash-tool"
cp "$ROOT/mobile/flash-tool/chimera-mobile-flash.sh" "$ROOT/mobile/flash-tool/README.md" "$STAGE/chimera-mobile-flash-tool/"
tar -C "$STAGE" -czf "$OUT/chimera-mobile-flash-tool.tar.gz" chimera-mobile-flash-tool
sha256sum "$OUT/chimera-mobile-flash-tool.tar.gz" > "$OUT/chimera-mobile-flash-tool.tar.gz.sha256"
echo "Tool bundle created. This does not build or flash a device image."
