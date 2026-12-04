#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "$0")/../.." && pwd)"
TOOL="$ROOT/mobile/flash-tool/chimera-mobile-flash.sh"
BUILDER="$ROOT/mobile/flash-tool/build-tool.sh"
bash -n "$TOOL" "$BUILDER"
grep -Fq 'openssl dgst -sha256 -verify' "$TOOL"
grep -Fq 'Exact device profile mismatch.' "$TOOL"
grep -Fq 'Type SIDeload' "$TOOL"
grep -Fq 'adb -s "$serial" sideload "$image"' "$TOOL"
if grep -Eq 'fastboot[[:space:]]+flash|--disable-verity|--disable-verification|oem[[:space:]]+unlock|flashing[[:space:]]+unlock' "$TOOL"; then
  echo "Unsafe raw-flash or protection-bypass command detected" >&2
  exit 1
fi
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
bash "$BUILDER" "$TMP/out"
tar -tzf "$TMP/out/chimera-mobile-flash-tool.tar.gz" | grep -q 'chimera-mobile-flash-tool/chimera-mobile-flash.sh'
(cd "$TMP/out" && sha256sum -c chimera-mobile-flash-tool.tar.gz.sha256)
echo "Mobile flash tool contract checks passed."
