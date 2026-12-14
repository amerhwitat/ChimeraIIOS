#!/usr/bin/env python3
"""Run the immutable-ISO acceptance matrix: Live, Installer and Recovery on
BIOS and UEFI from the exact same ISO bytes.

The matrix never trusts a menu label. For each case it:

  1. records the ISO SHA-256 before boot;
  2. boots the ISO with the requested firmware;
  3. selects the GRUB target entry with real PS/2 key events;
  4. reads the kernel/target evidence from COM1;
  5. requires the target-specific `USERSPACE READY`, `KORONOS PID1 ACTIVE`
     and target payload markers;
  6. archives the QEMU command line, firmware, serial trace and result.

Exit codes: 0 all requested cases passed, 1 failure, 2 setup error.
A missing UEFI firmware is reported as SKIPPED, never as PASS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "CHM-ISO-SIX-CASE-MATRIX-1"

# Main GRUB menu order in the production ISO. Keep this explicit: a label is
# not evidence, so each case also requires the target-specific kernel marker.
MODES = {
    "live": {
        "downs": 0,
        "ready": b"USERSPACE READY: target=live ",
        "pid1": b"KORONOS PID1 ACTIVE: target=live",
        "payload": [b"koronos:/#"],
        "frames": b"Native Init.mp4 fallback frame sequence displayed: 12",
    },
    "installer": {
        "downs": 2,
        "ready": b"USERSPACE READY: target=installer ",
        "pid1": b"KORONOS PID1 ACTIVE: target=installer",
        "payload": [b"INSTALLER: storage plan (dry run)"],
        "frames": b"Native Init.mp4 fallback frame sequence displayed: 12",
    },
    "recovery": {
        "downs": 5,
        # The recovery entry loads /boot/jasper/recovery.cfg with configfile.
        "ready": b"USERSPACE READY: target=recovery ",
        "pid1": b"KORONOS PID1 ACTIVE: target=recovery",
        "payload": [b"RECOVERY: diagnostics report"],
        "frames": b"Native Init.mp4 fallback frame sequence displayed: 12",
    },
}

OVMF_CANDIDATES = [
    os.environ.get("CHIMERA_OVMF", ""),
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/ovmf/OVMF.fd",
    "/usr/share/qemu/OVMF.fd",
    "build/firmware/OVMF_CODE.fd",
]


def log(msg: str) -> None:
    print(f"[matrix] {msg}", flush=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_ovmf() -> str | None:
    for candidate in OVMF_CANDIDATES:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    return None


class Reader:
    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.buf = b""

    def _recv(self, timeout: float) -> bool:
        self.sock.settimeout(max(0.05, timeout))
        try:
            chunk = self.sock.recv(65536)
        except (socket.timeout, OSError):
            return False
        if chunk:
            self.buf += chunk
            return True
        return False

    def wait(self, needle: bytes, timeout: float) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            if needle in self.buf:
                return True
            self._recv(end - time.time())
        return needle in self.buf

    def drain(self, seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end:
            self._recv(end - time.time())

    def tail(self, limit: int = 5000) -> str:
        return self.buf[-limit:].decode("utf-8", "replace")


def connect_tcp(port: int, timeout: float, qemu: subprocess.Popen | None) -> socket.socket | None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=2)
        except OSError:
            if qemu is not None and qemu.poll() is not None:
                return None
            time.sleep(0.2)
    return None


def connect_unix(path: Path, timeout: float) -> socket.socket | None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(str(path))
            return sock
        except OSError:
            time.sleep(0.2)
    return None


def send_keys(monitor: socket.socket | None, keys: list[str]) -> bool:
    if monitor is None:
        return False
    try:
        for key in keys:
            monitor.sendall(f"sendkey {key}\n".encode())
            time.sleep(0.15)
        return True
    except OSError:
        return False


def run_case(iso: Path, iso_hash: str, mode: str, firmware: str, out_dir: Path,
             timeout: float, port: int) -> dict:
    spec = MODES[mode]
    case_id = f"{firmware}-{mode}"
    serial_log = out_dir / f"{case_id}.serial.log"
    # AF_UNIX paths are limited to ~108 bytes; keep the monitor short.
    mon_path = Path(f"/tmp/chimera-matrix-{firmware}-{mode}.sock")
    try:
        mon_path.unlink()
    except FileNotFoundError:
        pass

    qemu_cmd = [
        "qemu-system-x86_64",
        "-machine", "q35" if firmware == "uefi" else "pc",
        "-cpu", "max",
        "-smp", "2",
        "-m", "1024",
        "-accel", "tcg",
        "-display", "none",
        "-no-reboot",
        "-monitor", f"unix:{mon_path},server=on,wait=off",
        "-serial", f"tcp:127.0.0.1:{port},server=on,wait=off",
        "-boot", "d",
        "-cdrom", str(iso),
    ]
    firmware_path = None
    if firmware == "uefi":
        firmware_path = resolve_ovmf()
        if not firmware_path:
            return {
                "id": case_id,
                "firmware": firmware,
                "target": mode,
                "result": "SKIPPED",
                "reason": "OVMF firmware not found (set CHIMERA_OVMF or install ovmf)",
                "iso_sha256": iso_hash,
            }
        qemu_cmd[1:1] = ["-bios", firmware_path]

    log(f"{case_id}: launching")
    qemu = subprocess.Popen(qemu_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    sock = None
    monitor = None
    failures: list[str] = []
    evidence: dict = {
        "id": case_id,
        "firmware": firmware,
        "firmware_path": firmware_path,
        "target": mode,
        "qemu_cmd": qemu_cmd,
        "iso_sha256": iso_hash,
    }
    try:
        sock = connect_tcp(port, 120, qemu)
        if sock is None:
            return {**evidence, "result": "FAIL", "reason": "serial TCP unavailable"}
        reader = Reader(sock)
        monitor = connect_unix(mon_path, 90)
        if monitor is None:
            failures.append("QEMU monitor unavailable; cannot drive GRUB")
            return {**evidence, "result": "FAIL", "reason": failures[0]}

        # Wait for GRUB, then select the target entry. The production menu timeout
        # is 300 s, so an early key press is safe; repeat it until the kernel
        # marker appears in case the menu redraws.
        saw_grub = reader.wait(b"GNU GRUB", min(60.0, timeout))
        log(f"{case_id}: GRUB seen={saw_grub}")
        # The SVGA frame intro and artwork staging run before the menu is
        # drawn. Wait for the explicit readiness marker so the selection
        # keys are not consumed by the animation phase.
        menu_ready = reader.wait(b"CHIMERA_MENU_READY", min(90.0, timeout))
        log(f"{case_id}: menu ready={menu_ready}")
        if menu_ready:
            time.sleep(2.0)
        keys = ["down"] * spec["downs"] + ["ret"]
        deadline = time.time() + timeout
        pressed = 0
        next_press = time.time() + (2.0 if saw_grub else 5.0)
        while time.time() < deadline:
            if spec["pid1"] in reader.buf and all(m in reader.buf for m in spec["payload"]):
                break
            if time.time() >= next_press:
                if pressed == 0:
                    send_keys(monitor, keys)
                else:
                    # The recovery entry loads a second menu with configfile.
                    # Re-sending Down would move that submenu cursor, so only
                    # confirm the highlighted entry after the first selection.
                    send_keys(monitor, ["ret"])
                pressed += 1
                next_press = time.time() + 8.0
            reader._recv(0.5)

        if spec["ready"] not in reader.buf:
            failures.append(f"missing target readiness marker: {spec['ready'].decode()}")
        if spec["pid1"] not in reader.buf:
            failures.append(f"missing persistent PID 1 marker: {spec['pid1'].decode()}")
        for marker in spec["payload"]:
            if marker not in reader.buf:
                failures.append(f"missing target payload marker: {marker.decode()}")
        if spec["frames"] not in reader.buf:
            failures.append("native Init.frames module was not rendered by the framebuffer path")

        if mode == "live" and not failures:
            # Prove the Live console is interactive over both COM1 and real emulated PS/2 IRQ1.
            prompts = reader.buf.count(b"koronos:/#")
            sock.sendall(b"echo matrix-ok\r")
            if not reader.wait(b"matrix-ok", 30):
                failures.append("Live console did not echo matrix-ok")
            reader.drain(1.0)
            ps2_keys = list("keyboardok") + ["ret"]
            ps2_sent = send_keys(monitor, ps2_keys)
            ps2_echo = ps2_sent and reader.wait(b"keyboardok", 30)
            if not ps2_echo:
                failures.append("Live console did not receive and echo PS/2 keyboard input through IRQ1")
            reader.drain(1.0)
            ev = {
                "initial_prompts": prompts,
                "serial_echo_ok": b"matrix-ok" in reader.buf,
                "ps2_keyboard_keys_sent": ps2_sent,
                "ps2_keyboard_echo_ok": ps2_echo,
            }
            evidence.update(ev)

        evidence["serial_log"] = str(serial_log)
        evidence["serial_bytes"] = len(reader.buf)
        serial_log.write_bytes(reader.buf)
        evidence["kernel_pid1"] = spec["pid1"].decode() in reader.buf.decode("utf-8", "replace")
        evidence["native_init_frames_rendered"] = spec["frames"] in reader.buf
        if failures:
            evidence["result"] = "FAIL"
            evidence["failures"] = failures
            evidence["serial_tail"] = reader.tail(3000)
        else:
            evidence["result"] = "PASS"
        return evidence
    finally:
        for s in (monitor, sock):
            if s is not None:
                try:
                    s.close()
                except OSError:
                    pass
        qemu.terminate()
        try:
            qemu.wait(timeout=10)
        except subprocess.TimeoutExpired:
            qemu.kill()
        try:
            mon_path.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    default_iso = Path(__file__).resolve().parents[2] / "build/iso/chimera-ii-os.iso"
    ap.add_argument("--iso", default=str(default_iso))
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--modes", default="live,installer,recovery")
    ap.add_argument("--firmware", default="bios,uefi")
    ap.add_argument("--timeout", type=float, default=420.0)
    ap.add_argument("--port-base", type=int, default=4700)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    iso = Path(args.iso).resolve()
    if not iso.is_file():
        log(f"FAIL: ISO missing: {iso}")
        return 2
    out_dir = Path(args.out_dir).resolve() if args.out_dir else iso.parent / "six-case"
    out_dir.mkdir(parents=True, exist_ok=True)

    iso_hash = sha256(iso)
    log(f"ISO: {iso}")
    log(f"SHA-256: {iso_hash}")

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    firmware = [f.strip() for f in args.firmware.split(",") if f.strip()]
    unknown = [m for m in modes if m not in MODES]
    if unknown:
        log(f"FAIL: unknown mode(s): {', '.join(unknown)}")
        return 2

    cases = []
    port = args.port_base
    for fw in firmware:
        for mode in modes:
            cases.append(run_case(iso, iso_hash, mode, fw, out_dir, args.timeout, port))
            port += 1
            log(f"{cases[-1]['id']}: {cases[-1]['result']}")

    passed = sum(1 for c in cases if c["result"] == "PASS")
    skipped = sum(1 for c in cases if c["result"] == "SKIPPED")
    failed = [c for c in cases if c["result"] == "FAIL"]
    if failed:
        overall = "FAIL"
    elif skipped:
        overall = "PARTIAL"
    else:
        overall = "PASS"

    report = {
        "schema": SCHEMA,
        "iso": str(iso),
        "iso_sha256": iso_hash,
        "requested_modes": modes,
        "requested_firmware": firmware,
        "passed": passed,
        "skipped": skipped,
        "failed": len(failed),
        "result": overall,
        "cases": cases,
    }
    json_path = Path(args.json) if args.json else out_dir / "six-case-matrix.json"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    log(f"report: {json_path}")
    log(f"RESULT: {overall} ({passed} passed, {skipped} skipped, {len(failed)} failed)")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
