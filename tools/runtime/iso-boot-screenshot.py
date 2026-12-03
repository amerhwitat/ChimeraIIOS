#!/usr/bin/env python3
"""Capture real QEMU screendumps from a Chimera II OS ISO boot.

Boots the ISO headless, drives GRUB over the QEMU monitor, waits for serial
markers, and saves a PPM/PNG at each interesting stage. Evidence only: every
image is tied to the exact ISO path and SHA-256 printed in the manifest.
"""
import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1] if (Path(__file__).resolve().parents[1] / "build").is_dir() else Path.cwd()


def log(msg):
    print(f"[shot] {msg}", flush=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def monitor(sock_path, command, wait=1.0):
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(10)
            s.connect(sock_path)
            s.sendall((command + "\n").encode())
            time.sleep(wait)
            s.recv(65536)
    except Exception as exc:  # noqa: BLE001
        log(f"monitor command failed ({command}): {exc}")


def send_keys(sock_path, keys, hold=0.05):
    for key in keys:
        monitor(sock_path, f"sendkey {key}", hold)


def wait_serial(serial_path, needles, timeout):
    """Return the matched needle once it appears in the serial log."""
    deadline = time.time() + timeout
    seen = ""
    while time.time() < deadline:
        if Path(serial_path).is_file():
            seen = Path(serial_path).read_bytes().replace(b"\x00", b"").decode("utf-8", "replace")
            for needle in needles:
                if needle in seen:
                    return needle, seen
        time.sleep(1.0)
    return None, seen


def convert_ppm_to_png(ppm, png):
    try:
        from PIL import Image  # type: ignore
        Image.open(ppm).save(png)
        return True
    except Exception:
        pass
    for tool in ("convert", "magick"):
        try:
            if subprocess.run([tool, ppm, png], check=True,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return True
        except Exception:
            continue
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--iso", required=True)
    ap.add_argument("--out-dir", default="build/logs/boot-gates/screenshots")
    ap.add_argument("--timeout", type=float, default=420.0)
    ap.add_argument("--monitor-sock", default="/tmp/chimera-shot-mon.sock")
    ap.add_argument("--serial", default="/tmp/chimera-shot-serial.log")
    ap.add_argument("--boot-wait", type=float, default=16.0)
    args = ap.parse_args()

    iso = Path(args.iso).resolve()
    if not iso.is_file():
        log(f"FAIL: ISO missing: {iso}")
        return 1
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for stale in (Path(args.monitor_sock), Path(args.serial)):
        try:
            stale.unlink()
        except FileNotFoundError:
            pass

    iso_hash = sha256_file(iso)
    log(f"ISO: {iso}")
    log(f"SHA-256: {iso_hash}")

    cmd = [
        "qemu-system-x86_64", "-machine", "pc", "-m", "2048", "-smp", "1",
        "-accel", "tcg", "-display", "none", "-no-reboot",
        "-monitor", f"unix:{args.monitor_sock},server=on,wait=off",
        "-serial", f"file:{args.serial}",
        "-boot", "d", "-cdrom", str(iso),
    ]
    log("launching: " + " ".join(cmd))
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    shots = []
    try:
        # Let GRUB draw its menu, then capture it.
        time.sleep(args.boot_wait)
        menu_ppm = out / "01-grub-menu.ppm"
        monitor(args.monitor_sock, f"screendump {menu_ppm}", wait=2.0)
        if wait_serial(args.serial, ["CHIMERA_MENU_READY", "Chimera II OS"], 25)[0] is None:
            log("note: no early serial menu text yet (graphical GRUB may be active)")

        # Select the default Live entry.
        send_keys(args.monitor_sock, ["ret"], hold=0.2)
        needle, _ = wait_serial(args.serial, ["KORONOS PID1 ACTIVE", "USERSPACE READY"], args.timeout)
        log(f"boot marker: {needle}")
        time.sleep(2.0)
        live_ppm = out / "02-live-console.ppm"
        monitor(args.monitor_sock, f"screendump {live_ppm}", wait=2.0)

        # Try a command so the snapshot shows a real interactive session.
        for ch in "help":
            monitor(args.monitor_sock, f"sendkey {ch}", 0.05)
        monitor(args.monitor_sock, "sendkey ret", 0.2)
        time.sleep(3.0)
        cmd_ppm = out / "03-live-help.ppm"
        monitor(args.monitor_sock, f"screendump {cmd_ppm}", wait=2.0)

        for ppm in (menu_ppm, live_ppm, cmd_ppm):
            if ppm.is_file() and ppm.stat().st_size > 0:
                png = ppm.with_suffix(".png")
                if convert_ppm_to_png(str(ppm), str(png)):
                    shots.append({"stage": png.stem, "png": str(png), "ppm": str(ppm),
                                  "bytes": png.stat().st_size})
                else:
                    shots.append({"stage": ppm.stem, "ppm": str(ppm), "bytes": ppm.stat().st_size})
    finally:
        try:
            monitor(args.monitor_sock, "quit", wait=0.5)
        except Exception:
            pass
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()

    manifest = {
        "iso": str(iso),
        "iso_sha256": iso_hash,
        "shots": shots,
        "serial": str(args.serial),
        "result": "PASS" if shots else "FAIL",
    }
    (out / "screenshots.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log(f"captured {len(shots)} screenshot(s) -> {out}")
    log(json.dumps(manifest, indent=2))
    return 0 if shots else 1


if __name__ == "__main__":
    sys.exit(main())
