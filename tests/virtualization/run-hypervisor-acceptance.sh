#!/usr/bin/env bash
# Hypervisor acceptance runner. A guest-side agent must emit explicit
# KORONOS_HWTEST KEY=PASS records after doing the real hardware operations.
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
MONITOR="$OUT/$HYPERVISOR-$TARGET-$STAMP.monitor"
cleanup(){ if [[ -n "${QEMU_PID:-}" ]]; then kill "$QEMU_PID" 2>/dev/null || true; wait "$QEMU_PID" 2>/dev/null || true; fi; }
trap cleanup EXIT
if [[ "$HYPERVISOR" == qemu ]]; then
 command -v qemu-system-x86_64 >/dev/null
 command -v qemu-img >/dev/null
 command -v xorriso >/dev/null
 qemu-img create -f qcow2 "$DISK" 2G >/dev/null
 # Select a real GRUB entry by ID. For non-GRUB hosted images, only the Live
 # default is accepted; other target labels fail closed rather than booting Live.
 GRUBCFG="$OUT/grub.cfg"
 MENU_INDEX="$(python3 - "$ISO" "$GRUBCFG" "$TARGET" <<'PY'
import re, subprocess, sys
iso, out, target = sys.argv[1:]
p = subprocess.run(["xorriso","-osirrox","on","-indev",iso,"-extract","/boot/grub/grub.cfg",out],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if p.returncode:
    if target == "live":
        print(-1)
        raise SystemExit(0)
    raise SystemExit("ISO has no /boot/grub/grub.cfg; cannot select requested non-Live target")
text = open(out, encoding="utf-8", errors="replace").read()
ids = re.findall(r"^\s*menuentry\s+.*?--id\s+([A-Za-z0-9_-]+)", text, re.M)
aliases = {
 "live": ("aurora-live","live"),
 "installer": ("native-installer","install","installer"),
 "installed": ("native-installed","installed"),
 "recovery": ("native-recovery","recovery")
}
for name in aliases[target]:
    if name in ids:
        print(ids.index(name))
        break
else:
    if target == "live":
        print(0)
    else:
        raise SystemExit(f"no GRUB entry ID found for target {target}: {ids}")
PY
 )"
 # One standard VGA adapter exercises the Bochs VBE DISPI mode-set driver.
 # Separate NICs and a fresh qcow2 disk provide real PCI devices; no host disk
 # or host network interface is passed through.
 timeout "${BOOT_TIMEOUT:-240}" qemu-system-x86_64 \
   -machine q35,accel=tcg -m 2048 -smp 2 -display none \
   -boot order=d,menu=on -serial "file:$LOG" -monitor "unix:$MONITOR,server,nowait" \
   -debugcon "file:$OUT/qemu-$TARGET-$STAMP-debugcon.log" -global isa-debugcon.iobase=0xe9 \
   -cdrom "$ISO" -vga std \
   -drive "file=$DISK,if=none,id=disposable,format=qcow2" \
   -device virtio-blk-pci,drive=disposable,disable-modern=on \
   -netdev user,id=net0 -device e1000,netdev=net0 \
   -netdev user,id=net1 -device virtio-net-pci,netdev=net1,disable-modern=on \
   >"$OUT/qemu-$TARGET-$STAMP.stdout" 2>"$OUT/qemu-$TARGET-$STAMP.stderr" &
 QEMU_PID=$!
 # Wait for GRUB's explicit ready marker before injecting keys; otherwise a
 # bootloader keypress can be lost while firmware is still starting.
 if [[ "$MENU_INDEX" != "-1" ]]; then
   python3 - "$MONITOR" "$LOG" "$MENU_INDEX" <<'PY'
import socket, sys, time
monitor, log, index = sys.argv[1], sys.argv[2], int(sys.argv[3])
deadline = time.monotonic() + 90
while not __import__("os").path.exists(monitor):
    if time.monotonic() > deadline: raise SystemExit("QEMU monitor did not start")
    time.sleep(.1)
while time.monotonic() < deadline:
    try:
        if "CHIMERA_MENU_READY" in open(log, errors="replace").read(): break
    except OSError: pass
    time.sleep(.2)
else:
    raise SystemExit("GRUB menu-ready marker not observed; target was not selected")
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(monitor)
def send(command):
    s.sendall(command.encode("ascii") + b"\n")
    time.sleep(.18)
send("sendkey home")
for _ in range(index): send("sendkey down")
send("sendkey ret")
s.close()
print(f"Selected GRUB menu index {index}")
PY
 fi
 # The VM runs through BOOT_TIMEOUT so a guest agent can test TX/RX, exercise
 # storage and reboot once to verify the persistence sentinel.
 wait "$QEMU_PID" || RC=$?
elif [[ "$HYPERVISOR" == vmware ]]; then
 echo "VMware mode requires a prepared disposable VM and vmrun; see docs/VMWARE_QEMU_ACCEPTANCE.md" >&2
 command -v vmrun >/dev/null
 echo "VMware orchestration is intentionally not auto-launching an arbitrary VMX; use a snapshot-controlled VM and collect its serial log." >&2
 exit 3
else echo "unknown hypervisor" >&2; exit 2; fi

python3 - "$LOG" "$REPORT" "$TARGET" "$HYPERVISOR" <<'PY'
import json, re, sys
from pathlib import Path
log, report, target, hypervisor = map(str,sys.argv[1:])
raw=Path(log).read_text(errors="replace") if Path(log).exists() else ""
records={}
for line in raw.splitlines():
    m=re.search(r"KORONOS_HWTEST ([A-Z0-9_]+)=([^\s]+)",line)
    if m: records[m.group(1)]=m.group(2)
required=("PCI_ENUM","NIC_BOUND","NIC_TX_RX","DISPLAY_BOUND","DISPLAY_MODE","BLOCK_RW","BLOCK_PERSIST")
missing=[key for key in required if records.get(key)!="PASS"]
result={"schema":"KORONOS-HYPERVISOR-ACCEPTANCE-1","target":target,"hypervisor":hypervisor,
        "serial_log":log,"records":records,"required":list(required),"missing_or_failed":missing,
        "accepted":not missing}
Path(report).write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
raise SystemExit(0 if not missing else 1)
PY
