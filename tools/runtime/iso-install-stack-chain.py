#!/usr/bin/env python3
"""Boot the production Chimera II OS ISO through the native install stack.

Unlike the per-phase gate ISOs, this harness never rebuilds or patches the
image: it binds every result to one immutable ISO SHA-256 and drives the
production GRUB menu with real PS/2 key events:

    Native Installer  -> writes committed journal + installed root, resets
    Installed Root    -> verifies handoff, stages an interrupted transaction, resets
    Recovery          -> rolls back the journal, repairs the superblock, resets
    Verify            -> confirms the restored root, rollback and repair

All four phases share one persistent virtio-blk disk image. The kernel
evidence is read from the QEMU debugcon port, so a missing token fails the
case instead of being inferred from the menu label.

Exit codes: 0 all requested phases passed, 1 failure, 2 setup error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "CHM-ISO-INSTALL-STACK-CHAIN-1"

# The production GRUB menu appends the four native stack entries after the
# pre-existing Live/Normal/Install/... entries. Indexes are 0-based and are
# identical on BIOS and UEFI, because the entries are declared before the
# `if [ "$grub_platform" = efi ]` block.
PHASES = [
    {
        "id": "installer",
        "label": "Native Installer",
        "menu_index": 12,
        "mode": 1,
        "resets": True,
        "tokens": [
            "[INS ] JOURNAL WRITE PASS",
            "[INS ] JOURNAL COMMIT PASS",
            "[INS ] INSTALLED ROOT WRITTEN",
            "[INS ] HANDOFF next=installed",
            "[INS ] REBOOTING FOR NEXT PHASE",
        ],
    },
    {
        "id": "installed",
        "label": "Installed Root",
        "menu_index": 13,
        "mode": 2,
        "resets": True,
        "tokens": [
            "[INS ] INSTALLED ROOT HANDOFF PASS",
            "[INS ] ROOT MOUNTED=1",
            "[INS ] ROOT MARKER PASS",
            "[INS ] CRASH SIMULATION PASS",
            "[INS ] HANDOFF next=recovery",
            "[INS ] REBOOTING FOR NEXT PHASE",
        ],
    },
    {
        "id": "recovery",
        "label": "Recovery",
        "menu_index": 14,
        "mode": 3,
        "resets": True,
        "tokens": [
            "[REC ] JOURNAL ROLLBACK PASS",
            "[REC ] SUPERBLOCK REPAIR PASS",
            "[REC ] FILESYSTEM REPAIR PASS",
            "[REC ] HANDOFF next=verify",
            "[INS ] REBOOTING FOR NEXT PHASE",
        ],
    },
    {
        "id": "verify",
        "label": "Verify",
        "menu_index": 15,
        "mode": 4,
        "resets": False,
        "tokens": [
            "[INS ] ROOT VERIFY PASS",
            "[INS ] ROLLBACK VERIFY PASS",
            "[INS ] REPAIR VERIFY PASS",
            "[INS ] Native installer/installed-root/recovery gate passed",
        ],
    },
]

OVMF_CANDIDATES = [
    os.environ.get("CHIMERA_OVMF", ""),
    "/usr/share/OVMF/OVMF_CODE.fd",
    "/usr/share/ovmf/OVMF.fd",
    "/usr/share/qemu/OVMF.fd",
    "build/firmware/OVMF_CODE.fd",
]


def log(msg: str) -> None:
    print(f"[chain] {msg}", flush=True)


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


def connect_tcp(port: int, timeout: float, qemu: subprocess.Popen) -> socket.socket | None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=2)
        except OSError:
            if qemu.poll() is not None:
                return None
            time.sleep(0.2)
    return None


def connect_unix(path: Path, timeout: float, qemu: subprocess.Popen) -> socket.socket | None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(str(path))
            return sock
        except OSError:
            if qemu.poll() is not None:
                return None
            time.sleep(0.2)
    return None


def send_keys(monitor: socket.socket, keys: list[str]) -> None:
    for key in keys:
        monitor.sendall(f"sendkey {key}\n".encode())
        time.sleep(0.12)


def read_text(path: Path) -> str:
    try:
        return path.read_text("utf-8", "replace")
    except OSError:
        return ""


def run_phase(iso: Path, iso_hash: str, phase: dict, firmware: str, disk: Path,
              out_dir: Path, port: int, timeout: float) -> dict:
    phase_id = phase["id"]
    case_id = f"{firmware}-native-{phase_id}"
    debug_log = out_dir / f"{case_id}.debugcon.log"
    serial_log = out_dir / f"{case_id}.serial.log"
    mon_path = Path(f"/tmp/chimera-chain-{firmware}-{phase_id}.sock")
    try:
        mon_path.unlink()
    except FileNotFoundError:
        pass
    try:
        debug_log.unlink()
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
        "-drive", f"file={disk},if=virtio,format=raw",
        "-debugcon", f"file:{debug_log}",
        "-global", "isa-debugcon.iobase=0xe9",
    ]
    firmware_path = None
    if firmware == "uefi":
        firmware_path = resolve_ovmf()
        if not firmware_path:
            return {
                "id": case_id, "firmware": firmware, "phase": phase_id,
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
    evidence = {
        "id": case_id,
        "firmware": firmware,
        "firmware_path": firmware_path,
        "phase": phase_id,
        "mode": phase["mode"],
        "menu_index": phase["menu_index"],
        "qemu_cmd": qemu_cmd,
        "iso_sha256": iso_hash,
        "disk_sha256_before": sha256(disk),
    }
    try:
        sock = connect_tcp(port, 120, qemu)
        if sock is None:
            return {**evidence, "result": "FAIL", "reason": "serial TCP unavailable"}
        reader_buf = bytearray()

        def pump(seconds: float) -> bool:
            sock.settimeout(max(0.05, seconds))
            try:
                chunk = sock.recv(65536)
            except (socket.timeout, OSError):
                return False
            if chunk:
                reader_buf.extend(chunk)
                return True
            return False

        monitor = connect_unix(mon_path, 90, qemu)
        if monitor is None:
            return {**evidence, "result": "FAIL", "reason": "QEMU monitor unavailable"}

        # Wait for the GRUB menu on COM1, then drive the real menu cursor.
        saw_grub = False
        end = time.time() + min(90.0, timeout)
        while time.time() < end:
            pump(0.5)
            if b"GNU GRUB" in reader_buf or b"Chimera II OS" in reader_buf:
                saw_grub = True
                break
        evidence["grub_seen"] = saw_grub
        # The SVGA artwork/animation phase runs before the menu is drawn.
        # Wait for the explicit marker so injected keys are not queued behind
        # the animation and then replayed against the wrong entry.
        menu_ready = False
        ready_end = time.time() + min(120.0, timeout)
        while time.time() < ready_end:
            pump(0.5)
            if b"CHIMERA_MENU_READY" in reader_buf:
                menu_ready = True
                break
        evidence["menu_ready"] = menu_ready
        time.sleep(1.0)
        keys = ["down"] * phase["menu_index"] + ["ret"]
        selected = False
        deadline = time.time() + timeout
        next_press = time.time() + 1.0
        while time.time() < deadline:
            text = read_text(debug_log)
            if f"[INS ] mode_selected={phase['mode']}" in text:
                selected = True
                break
            if qemu.poll() is not None:
                break
            if time.time() >= next_press:
                send_keys(monitor, keys)
                next_press = time.time() + 8.0
            pump(0.5)
        evidence["menu_selected"] = selected
        if not selected:
            failures.append(
                f"kernel did not report mode_selected={phase['mode']} after menu selection")

        # Wait for every phase token. The reset phases exit by themselves
        # because QEMU runs with -no-reboot; Verify stays resident.
        while time.time() < deadline:
            text = read_text(debug_log)
            if all(token in text for token in phase["tokens"]):
                break
            if qemu.poll() is not None:
                break
            pump(0.5)
        text = read_text(debug_log)
        for token in phase["tokens"]:
            if token not in text:
                failures.append(f"missing debugcon token: {token}")

        evidence["mode_selected"] = f"[INS ] mode_selected={phase['mode']}" in text
        evidence["debugcon_bytes"] = len(text)
        evidence["serial_log"] = str(serial_log)
        serial_log.write_bytes(bytes(reader_buf))
        evidence["debugcon_log"] = str(debug_log)
        evidence["disk_sha256_after"] = sha256(disk)
        if phase["resets"]:
            try:
                qemu.wait(timeout=30)
            except subprocess.TimeoutExpired:
                failures.append("phase did not reset/exit within 30 s")
        if failures:
            evidence["result"] = "FAIL"
            evidence["failures"] = failures
            evidence["debugcon_tail"] = text[-3000:]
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
        if qemu.poll() is None:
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
    repo = Path(__file__).resolve().parents[2]
    ap.add_argument("--iso", default=str(repo / "build/iso/chimera-ii-os.iso"))
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--firmware", default="bios")
    ap.add_argument("--phases", default="installer,installed,recovery,verify")
    ap.add_argument("--disk", default=None)
    ap.add_argument("--timeout", type=float, default=420.0)
    ap.add_argument("--port-base", type=int, default=4810)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    iso = Path(args.iso).resolve()
    if not iso.is_file():
        log(f"FAIL: ISO missing: {iso}")
        return 2
    out_dir = Path(args.out_dir).resolve() if args.out_dir else iso.parent / "install-stack-chain"
    out_dir.mkdir(parents=True, exist_ok=True)

    requested = [p.strip() for p in args.phases.split(",") if p.strip()]
    by_id = {p["id"]: p for p in PHASES}
    unknown = [p for p in requested if p not in by_id]
    if unknown:
        log(f"FAIL: unknown phase(s): {', '.join(unknown)}")
        return 2

    disk = Path(args.disk).resolve() if args.disk else out_dir / "chain-disk.raw"
    if disk.exists():
        disk.unlink()
    disk.parent.mkdir(parents=True, exist_ok=True)
    disk.write_bytes(b"")
    # 8 MiB is the size used by the per-phase gate; grow with truncate.
    with disk.open("r+b") as f:
        f.truncate(8 * 1024 * 1024)

    iso_hash = sha256(iso)
    log(f"ISO: {iso}")
    log(f"SHA-256: {iso_hash}")
    log(f"disk: {disk}")

    results = []
    port = args.port_base
    for firmware in [f.strip() for f in args.firmware.split(",") if f.strip()]:
        for phase_id in requested:
            results.append(run_phase(iso, iso_hash, by_id[phase_id], firmware,
                                     disk, out_dir, port, args.timeout))
            port += 1
            log(f"{results[-1]['id']}: {results[-1]['result']}")
            if results[-1]["result"] == "FAIL":
                break
        if results and results[-1]["result"] == "FAIL":
            break

    report = {
        "schema": SCHEMA,
        "iso": str(iso),
        "iso_sha256": iso_hash,
        "disk": str(disk),
        "cases": results,
    }
    out_json = Path(args.json).resolve() if args.json else out_dir / "chain-report.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    log(f"report: {out_json}")

    if any(r["result"] != "PASS" for r in results):
        log("FAIL: install stack chain did not pass every requested phase")
        return 1
    log("PASS: native installer -> installed -> recovery -> verify chain")
    return 0


if __name__ == "__main__":
    sys.exit(main())
