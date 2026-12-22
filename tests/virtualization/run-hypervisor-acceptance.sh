#!/usr/bin/env bash
# Hypervisor acceptance runner. Requires a guest image and a guest-side
# test agent that emits explicit KORONOS_HWTEST key=value records to serial.
set -Eeuo pipefail
usage(){ echo "usage: $0 --iso IMAGE.iso --target live|recovery|installer|installed --out DIR [--hypervisor qemu|vmware]"; }
ISO="" TARGET="" OUT="" HYPERVISOR=qemu
while (($#)); do case "$1" in
 --iso) ISO="$2"; shift 2;; --target) TARGET="$2"; shift 2;;
 --out) OUT="$2"; shift 2;; --hypervisor) HYPERVISOR="$2"; shift 2;;
 -h|--help) usage; exit 0;; *) echo "unknown arg: $1" >&2; usage; exit 2;; esac; done
[[ -n "$ISO" && -f "$ISO" && -n "$TARGET" && -n "$OUT" ]] || { usage; exit 2; }
case "$TARGET" in live|recovery|installer|installed) ;; *) echo "invalid target" >&2; exit 2;; esac
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
LOG="$OUT/$HYPERVISOR-$TARGET-$STAMP.log"
REPORT="$OUT/$HYPERVISOR-$TARGET-$STAMP.json"
DISK="$OUT/$HYPERVISOR-$TARGET-$STAMP.qcow2"
cleanup(){ [[ -n "${QEMU_PID:-}" ]] && kill "$QEMU_PID" 2>/dev/null || true; }
trap cleanup EXIT
if [[ "$HYPERVISOR" == qemu ]]; then
 command -v qemu-system-x86_64 >/dev/null
 command -v qemu-img >/dev/null
 qemu-img create -f qcow2 "$DISK" 2G >/dev/null
 # Use disposable overlay for every boot; never point this runner at a host disk.
 timeout "${BOOT_TIMEOUT:-240}" qemu-system-x86_64 \
   -machine q35,accel=tcg -m 2048 -smp 2 -nographic -no-reboot \
   -serial "file:$LOG" -monitor none -cdrom "$ISO" \
   -drive "file=$DISK,if=virtio,format=qcow2" \
   -device e1000 -device virtio-net-pci \
   -device virtio-vga -device qxl-vga -device vmware-svga \
   -device virtio-blk-pci,drive=unused 2>"$OUT/qemu-$TARGET-$STAMP.stderr" || RC=$?
 # QEMU exits by timeout for a healthy interactive guest. The serial evidence
 # below, not the process exit code, decides acceptance.
elif [[ "$HYPERVISOR" == vmware ]]; then
 echo "VMware mode requires a prepared disposable VM and vmrun; see docs/VMWARE_QEMU_ACCEPTANCE.md" >&2
 command -v vmrun >/dev/null
 echo "VMware harness is intentionally not auto-launching an arbitrary VMX; provide a controlled snapshot workflow." >&2
 exit 3
else echo "unknown hypervisor" >&2; exit 2; fi
python3 - "$LOG" "$REPORT" "$TARGET" "$HYPERVISOR" <<'PY'
import json, re, sys
from pathlib import Path
log, report, target, hypervisor = map(str,sys.argv[1:])
raw=Path(log).read_text(errors="replace") if Path(log).exists() else ""
records={}
for line in raw.splitlines():
 m=re.search(r"KORONOS_HWTEST ([A-Z0-9_]+)=([^\\s]+)",line)
 if m: records[m.group(1)]=m.group(2)
required=("PCI_ENUM","NIC_BOUND","NIC_TX_RX","DISPLAY_BOUND","DISPLAY_MODE","BLOCK_RW","BLOCK_PERSIST")
missing=[k for k in required if records.get(k)!="PASS"]
result={"schema":"KORONOS-HYPERVISOR-ACCEPTANCE-1","target":target,"hypervisor":hypervisor,
 "serial_log":log,"records":records,"required":list(required),"missing_or_failed":missing,
 "accepted":not missing}
Path(report).write_text(json.dumps(result,indent=2)+"\\n")
print(json.dumps(result,indent=2))
raise SystemExit(0 if not missing else 1)
PY
