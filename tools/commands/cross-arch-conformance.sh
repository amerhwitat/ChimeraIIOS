#!/usr/bin/env bash
# Build the native multicall command for CISC and RISC ABIs and run the
# conformance suite against each real executable.
#
#   x86_64   native host execution (CISC)
#   aarch64  qemu-user (RISC)
#   riscv64  qemu-user (RISC)
#
# The cross toolchains and qemu-user are used inside a disposable Ubuntu
# container so the host needs no root packages. Results are written as JSON
# under build/cross-conformance/results and consumed by
# tools/isa/conversion-report.py.
set -euo pipefail

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/commands/cross-arch-conformance.sh

Usage:
  tools/commands/cross-arch-conformance.sh

Builds src/chimera-command-compat/chimera-cmd.c for x86_64, aarch64 and
riscv64 in a disposable Ubuntu container and runs
tools/commands/native-command-conformance.py against each executable.
x86_64 runs natively; aarch64/riscv64 run under qemu-user.

Environment:
  CHIMERA_CROSS_DIR   work directory (default build/cross-conformance)
  CHIMERA_DOCKER_IMAGE container image (default ubuntu:24.04)
CHIMERA_HELP
  exit 0
fi

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="${CHIMERA_CROSS_DIR:-$ROOT/build/cross-conformance}"
IMAGE="${CHIMERA_DOCKER_IMAGE:-ubuntu:24.04}"
SRC="$ROOT/src/chimera-command-compat/chimera-cmd.c"
CONF="$ROOT/tools/commands/native-command-conformance.py"
MANIFEST="$ROOT/system/commands/native-multicall-commands.txt"
RESULTS="$WORK/results"

command -v docker >/dev/null 2>&1 || {
  echo "ERROR: docker is required for cross-ABI conformance" >&2
  exit 2
}
[[ -f "$SRC" && -f "$CONF" && -f "$MANIFEST" ]] || {
  echo "ERROR: missing sources under $ROOT" >&2
  exit 2
}

mkdir -p "$WORK" "$RESULTS"
cp -f "$SRC" "$WORK/chimera-cmd.c"
cp -f "$CONF" "$WORK/native-command-conformance.py"
cp -f "$MANIFEST" "$WORK/native-multicall-commands.txt"

echo "[cross] workdir: $WORK"
echo "[cross] image:   $IMAGE"

docker run --rm -v "$WORK:/w" -w /w "$IMAGE" bash -lc '
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/tmp/apt.log 2>&1
apt-get install -y -qq --no-install-recommends \
    gcc libc6-dev gcc-aarch64-linux-gnu gcc-riscv64-linux-gnu \
    libc6-dev-arm64-cross libc6-dev-riscv64-cross qemu-user-static python3 \
    >>/tmp/apt.log 2>&1 || { echo "APT_FAIL"; tail -40 /tmp/apt.log; exit 1; }

for pair in x86_64:gcc aarch64:aarch64-linux-gnu-gcc riscv64:riscv64-linux-gnu-gcc; do
  arch=${pair%%:*}; cc=${pair##*:}
  $cc -std=c11 -O2 -static -o /w/chimera-cmd-$arch /w/chimera-cmd.c
  echo "BUILD_OK_$arch"
  rm -rf /w/run-$arch; mkdir -p /w/run-$arch
  cp /w/chimera-cmd-$arch /w/run-$arch/chimera-cmd
  while IFS= read -r c; do
    c=${c%%#*}
    c=$(echo "$c" | tr -d "\r" | sed -e "s/^[[:space:]]*//" -e "s/[[:space:]]*$//")
    [ -z "$c" ] && continue
    ln -sf chimera-cmd "/w/run-$arch/$c"
  done < /w/native-multicall-commands.txt
done

status=0
python3 /w/native-command-conformance.py --bin-dir /w/run-x86_64 --arch x86_64 \
    --output /w/results/x86_64.json || status=1
python3 /w/native-command-conformance.py --bin-dir /w/run-aarch64 --arch aarch64 \
    --runner qemu-aarch64-static --output /w/results/aarch64.json || status=1
python3 /w/native-command-conformance.py --bin-dir /w/run-riscv64 --arch riscv64 \
    --runner qemu-riscv64-static --output /w/results/riscv64.json || status=1
exit $status
'

echo "[cross] results:"
for arch in x86_64 aarch64 riscv64; do
  python3 - "$RESULTS/$arch.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print(f"  {d['architecture']:8s} runner={d['runner']:20s} "
      f"passed={d['passed']}/{d['total']} skipped={d.get('skipped', 0)}")
PY
done
