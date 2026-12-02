#!/usr/bin/env bash
# Capture a real QEMU display/serial trace for the ISO. This is diagnostic evidence,
# not a production-acceptance shortcut.
set -uo pipefail

ISO="${1:?usage: qemu-iso-snapshot.sh ISO OUTPUT_DIR bios|uefi}"
OUT="${2:?output directory required}"
MODE="${3:-bios}"
mkdir -p "$OUT"
SERIAL="$OUT/serial.log"
DEBUGCON="$OUT/debugcon.log"
SCREEN="$OUT/qemu-screen.png"
MONITOR="$OUT/monitor.sock"
QEMU_LOG="$OUT/qemu.log"
REPORT="$OUT/boot-report.json"
rm -f "$SERIAL" "$DEBUGCON" "$SCREEN" "$MONITOR" "$QEMU_LOG"

python3 - "$ISO" "$MODE" "$REPORT" <<'PY'
import hashlib, json, pathlib, sys
iso, mode, report = sys.argv[1:]
p = pathlib.Path(iso)
doc = {
    "schema": "CHIMERA-QEMU-BOOT-OBSERVATION-1",
    "mode": mode,
    "iso_sha256": None,
    "qemu_started": False,
    "screen_captured": False,
    "serial_log_bytes": 0,
    "markers": {},
    "native_session_ready": False,
    "production_ready": False,
    "limitations": ["A QEMU display capture is diagnostic only; native session acceptance requires PID1, VFS, graphics, input and target-specific runtime postconditions."]
}
if p.is_file():
    digest = hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    doc["iso_sha256"] = digest.hexdigest()
pathlib.Path(report).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
PY

QEMU="$(command -v qemu-system-x86_64 || true)"
if [[ -z "$QEMU" || ! -s "$ISO" ]]; then
  echo "QEMU or ISO missing; observation report retained" >&2
  exit 0
fi

ARGS=(-machine q35,accel=tcg -m 2048 -cdrom "$ISO" -boot d -display sdl
      -monitor "unix:$MONITOR,server,nowait" -serial "file:$SERIAL"
      -debugcon "file:$DEBUGCON" -global isa-debugcon.iobase=0xe9 -vga std
      -no-reboot -no-shutdown)
if [[ "$MODE" == "uefi" ]]; then
  OVMF_DIR=""
  for d in /usr/share/OVMF /usr/share/ovmf; do
    [[ -d "$d" ]] && OVMF_DIR="$d" && break
  done
  CODE=""
  VARS=""
  if [[ -n "$OVMF_DIR" ]]; then
    for candidate in "$OVMF_DIR"/OVMF_CODE_4M.fd "$OVMF_DIR"/OVMF_CODE.fd "$OVMF_DIR"/OVMF_CODE.secboot.fd; do
      [[ -s "$candidate" ]] && CODE="$candidate" && break
    done
  fi
  if [[ -n "$CODE" ]]; then
    candidate="${CODE/OVMF_CODE/OVMF_VARS}"
    [[ -s "$candidate" ]] && VARS="$candidate"
  fi
  if [[ -z "$CODE" || -z "$VARS" ]]; then
    echo "OVMF firmware pair not found; UEFI observation skipped" >&2
    exit 0
  fi
  cp "$VARS" "$OUT/OVMF_VARS.fd"
  ARGS+=(-drive "if=pflash,format=raw,readonly=on,file=$CODE"
         -drive "if=pflash,format=raw,file=$OUT/OVMF_VARS.fd")
elif [[ "$MODE" != "bios" ]]; then
  echo "unsupported boot mode: $MODE" >&2
  exit 2
fi

"$QEMU" "${ARGS[@]}" >"$QEMU_LOG" 2>&1 &
PID=$!
cleanup() {
  kill "$PID" 2>/dev/null || true
  wait "$PID" 2>/dev/null || true
}
trap cleanup EXIT

for _ in $(seq 1 30); do
  [[ -S "$MONITOR" ]] && break
  kill -0 "$PID" 2>/dev/null || break
  sleep 1
done

QEMU_STARTED=false
if [[ -S "$MONITOR" ]]; then
  QEMU_STARTED=true
  python3 - "$MONITOR" "$SCREEN" <<'PY'
import socket, sys, time
monitor, screen = sys.argv[1:]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.settimeout(5)
s.connect(monitor)
time.sleep(0.3)
try:
    s.recv(4096)
except Exception:
    pass
s.sendall(b"sendkey ret\n")
time.sleep(float(__import__("os").environ.get("QEMU_BOOT_SECONDS", "25")) )
s.sendall(("screendump " + screen + "\n").encode())
time.sleep(1)
s.close()
PY
else
  echo "QEMU monitor socket did not appear" >&2
fi

cleanup
trap - EXIT
python3 - "$SERIAL" "$DEBUGCON" "$SCREEN" "$REPORT" "$QEMU_STARTED" <<'PY'
import json, pathlib, sys
serial_path, debugcon_path, screen_path, report_path = map(pathlib.Path, sys.argv[1:5])
qemu_started = sys.argv[5] == "true"
serial = serial_path.read_text(errors="replace") if serial_path.exists() else ""
debugcon = debugcon_path.read_text(errors="replace") if debugcon_path.exists() else ""
combined = serial + "\\n" + debugcon
markers = {
    "kernel_ready": "KORONOS READY" in combined,
    "pid1_active": "KORONOS PID1 ACTIVE" in combined,
    "userspace_ready": "USERSPACE READY" in combined,
    "panic": "KORONOS PANIC" in combined or "Kernel panic" in combined,
}
doc = json.loads(report_path.read_text(encoding="utf-8"))
doc["qemu_started"] = qemu_started
doc["screen_captured"] = screen_path.is_file() and screen_path.stat().st_size > 0
doc["serial_log_bytes"] = len(serial.encode())
doc["debugcon_log_bytes"] = len(debugcon.encode())
doc["debugcon_log_captured"] = debugcon_path.is_file()
doc["markers"] = markers
doc["native_session_ready"] = markers["kernel_ready"] and markers["pid1_active"] and markers["userspace_ready"] and not markers["panic"]
doc["limitations"].append("No production certification is inferred from a successful emulator start or a captured boot screen.")
report_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
print(json.dumps(doc, indent=2))
PY
exit 0
