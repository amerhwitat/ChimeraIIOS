#!/usr/bin/env bash
# Contract test for installer/driver-discovery.sh.
# Runs the script in an isolated temp output dir. It must not require network,
# must not modify system state outside OUT, and must emit a discovery manifest.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

bash -n installer/driver-discovery.sh

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

OUT="$TMP/out"
CHIMERA_DRIVER_DISCOVERY_DIR="$OUT" bash installer/driver-discovery.sh "$TMP/target" >/dev/null

test -s "$OUT/repositories/sources.json"
test -s "$OUT/manifests/discovery.txt"
test -s "$OUT/manifests/SHA256SUMS"

# Policy/manifest assertions (portable shell, no python dependency).
grep -Fq '"proprietary_binaries":"disabled"' "$OUT/repositories/sources.json"
grep -Fq '"arbitrary_urls":"disabled"' "$OUT/repositories/sources.json"
grep -Fq '"name":"Linux kernel"' "$OUT/repositories/sources.json"
grep -Fq 'CHM-DRIVER-DISCOVERY-1' "$OUT/manifests/discovery.txt"
grep -Fq 'KORONOS_DRIVER_ABI' "$OUT/manifests/discovery.txt"
test -n "$(cat "$OUT/manifests/SHA256SUMS")"

echo "driver-discovery contract: PASS"
