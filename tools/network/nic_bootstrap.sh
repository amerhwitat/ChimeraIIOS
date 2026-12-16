#!/usr/bin/env bash
# Boot-target-aware NIC bootstrap for Chimera II OS media.
#
# Live:      inventory + best-effort DHCP, no persistent configuration.
# Installer: inventory only; no automatic DHCP and no storage writes here.
# Recovery:  read-only inventory; never runs DHCP and never writes config.
# Installed: defer persistence to systemd-networkd / aurora-network-wait.
#
# The only files written are the NIC definition artifact and the readiness flag
# under /run (tmpfs). Pass --dry-run to skip all network commands.
set -euo pipefail

TARGET=""
BASE="/sys/class/net"
DMI="/sys/class/dmi/id"
OFFLINE=0
DRY_RUN=0
TIMEOUT="${CHIMERA_NIC_TIMEOUT:-20}"
STATE_DIR="${CHIMERA_NIC_STATE_DIR:-/run/chimera}"
OUT=""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="${CHIMERA_ROOT:-$(cd "$SCRIPT_DIR/../.." && pwd)}"

if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS NIC bootstrap

Usage:
  nic_bootstrap.sh --target live|installer|recovery|installed [options]

Options:
  --target <name>   Boot target policy to apply (required).
  --base <dir>      sysfs net class directory (default /sys/class/net).
  --dmi <dir>       sysfs DMI directory (default /sys/class/dmi/id).
  --out <file>      NIC definition artifact path (default /run/chimera/nic-definition.json).
  --offline         Explicitly plan without a NIC (installer only).
  --dry-run         Detect and report only; never run ip/dhclient commands.
  --timeout <sec>   DHCP/readiness wait in seconds (default 20).
  -h, --help        Show this help and exit successfully.

The freestanding Koronos ring-3 targets do not yet have a native NIC driver.
This script is the Linux-hosted media/installer/recovery/installed path.
CHIMERA_HELP
  exit 0
fi

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:-}"; shift 2 ;;
    --base) BASE="${2:-}"; shift 2 ;;
    --dmi) DMI="${2:-}"; shift 2 ;;
    --out) OUT="${2:-}"; shift 2 ;;
    --offline) OFFLINE=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --timeout) TIMEOUT="${2:-20}"; shift 2 ;;
    *) echo "nic_bootstrap: unknown argument: $1" >&2; exit 2 ;;
  esac
done

case "$TARGET" in
  live|installer|recovery|installed) ;;
  *) echo "nic_bootstrap: --target must be live, installer, recovery or installed" >&2; exit 2 ;;
esac
[[ "$TIMEOUT" =~ ^[0-9]+$ ]] || { echo "nic_bootstrap: --timeout must be an integer" >&2; exit 2; }

if [ -f "$SCRIPT_DIR/nic_probe.py" ]; then
  PROBE="${CHIMERA_NIC_PROBE:-$SCRIPT_DIR/nic_probe.py}"
else
  PROBE="${CHIMERA_NIC_PROBE:-$ROOT/tools/network/nic_probe.py}"
fi

CONFIG="${CHIMERA_NIC_CONFIG:-}"
if [ -z "$CONFIG" ]; then
  for candidate in "$SCRIPT_DIR/../config/nic-boot-targets.json" "$ROOT/config/network/nic-boot-targets.json"; do
    if [ -s "$candidate" ]; then CONFIG="$candidate"; break; fi
  done
fi
[ -n "$CONFIG" ] || { echo "nic_bootstrap: NIC boot-target configuration not found" >&2; exit 2; }
[ -s "$PROBE" ] || { echo "nic_bootstrap: nic_probe.py not found at $PROBE" >&2; exit 2; }

mkdir -p "$STATE_DIR" 2>/dev/null || { STATE_DIR="${TMPDIR:-/tmp}/chimera-nic"; mkdir -p "$STATE_DIR"; }
[ -n "$OUT" ] || OUT="$STATE_DIR/nic-definition.json"

probe_args=(probe --target "$TARGET" --base "$BASE" --dmi "$DMI" --config "$CONFIG" --out "$OUT" --quiet)
if [ "$OFFLINE" = 1 ]; then probe_args+=(--offline); fi

set +e
python3 "$PROBE" "${probe_args[@]}"
RC=$?
set -e

if [ ! -s "$OUT" ]; then
  echo "nic_bootstrap: probe produced no definition artifact (rc=$RC)" >&2
  exit 2
fi

read -r STATUS USABLE VMXNET3 < <(
  python3 - "$OUT" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
usable = record.get("evidence", {}).get("usable_nic_count", 0)
vmx = any(n.get("driver") == "vmxnet3" for n in record.get("nics", []))
print(record.get("status", "unknown"), usable, "yes" if vmx else "no")
PY
)

echo "nic_bootstrap: target=$TARGET status=$STATUS usable_nics=$USABLE vmxnet3=$VMXNET3 artifact=$OUT"

case "$TARGET" in
  recovery)
    echo "nic_bootstrap: recovery is read-only; no DHCP and no configuration writes performed"
    exit 0
    ;;
  installer)
    if [ "$RC" = 3 ] || [ "$STATUS" = "blocked" ]; then
      echo "nic_bootstrap: installer requires a NIC; rerun with --offline only for an explicit offline plan" >&2
      exit 3
    fi
    echo "nic_bootstrap: installer NIC inventory ready; storage writes remain gated by the confirmation token"
    exit 0
    ;;
esac

if [ "$DRY_RUN" = 1 ]; then
  echo "nic_bootstrap: dry-run requested; skipping DHCP/readiness commands"
  exit 0
fi

if [ "$TARGET" = "installed" ] && command -v aurora-network-wait >/dev/null 2>&1; then
  aurora-network-wait --timeout "$TIMEOUT" || true
  exit 0
fi

if ip route show default 2>/dev/null | grep -q default; then
  mkdir -p /run/aurora 2>/dev/null || true
  echo online > /run/aurora/network.state 2>/dev/null || true
  echo "nic_bootstrap: default route already present"
  exit 0
fi

if [ "$TARGET" = "live" ] && [ "$USABLE" -gt 0 ] && command -v dhclient >/dev/null 2>&1; then
  IFACE="$(python3 - "$OUT" <<'PY'
import json, sys
record = json.load(open(sys.argv[1], encoding="utf-8"))
for nic in record.get("nics", []):
    if nic.get("install_usable") and not nic.get("loopback"):
        print(nic.get("name", ""))
        break
PY
)"
  if [ -n "$IFACE" ]; then
    echo "nic_bootstrap: live mode requesting a DHCP lease on $IFACE (no persistent config)"
    dhclient -1 -timeout "$TIMEOUT" "$IFACE" || true
  fi
fi

for _ in $(seq 1 "$TIMEOUT"); do
  if ip route show default 2>/dev/null | grep -q default; then
    mkdir -p /run/aurora 2>/dev/null || true
    echo online > /run/aurora/network.state 2>/dev/null || true
    echo "nic_bootstrap: network readiness reached"
    exit 0
  fi
  sleep 1
done

mkdir -p /run/aurora 2>/dev/null || true
echo offline > /run/aurora/network.state 2>/dev/null || true
echo "nic_bootstrap: no default route within ${TIMEOUT}s; live/installed continues degraded"
exit 0
