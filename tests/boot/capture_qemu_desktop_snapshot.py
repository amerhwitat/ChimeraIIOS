#!/usr/bin/env python3
"""Boot the full ISO's default graphical target in QEMU and capture a desktop frame.

This is visual smoke evidence for the hosted Linux/Aurora desktop payload. It is
not native Koronos compositor acceptance or production release certification.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def monitor_connect(path: str, proc: subprocess.Popen) -> socket.socket:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"QEMU exited early with code {proc.returncode}")
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            client.connect(path)
            client.settimeout(2)
            try:
                client.recv(4096)
            except TimeoutError:
                pass
            return client
        except (FileNotFoundError, ConnectionRefusedError):
            client.close()
            time.sleep(0.2)
    raise RuntimeError("QEMU monitor socket did not become ready")


def command(client: socket.socket, value: str) -> None:
    client.sendall((value + "\n").encode("utf-8"))
    time.sleep(0.5)
    try:
        client.recv(4096)
    except (TimeoutError, BlockingIOError):
        pass


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} ISO OUTPUT_DIRECTORY")
    iso = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve()
    if not iso.is_file():
        raise SystemExit(f"ISO not found: {iso}")
    out.mkdir(parents=True, exist_ok=True)
    ppm = out / "chimera-aurora-desktop.ppm"
    png = out / "chimera-aurora-desktop.png"
    ocr_file = out / "chimera-aurora-desktop-ocr.txt"
    serial = out / "chimera-aurora-desktop-serial.log"

    display_help = subprocess.run(
        ["qemu-system-x86_64", "-display", "help"],
        capture_output=True, text=True, check=False
    )
    display_text = display_help.stdout + display_help.stderr
    if "sdl" in display_text.lower():
        display = "sdl,gl=off"
    elif "gtk" in display_text.lower():
        display = "gtk,gl=off"
    else:
        raise RuntimeError("QEMU has neither SDL nor GTK display support")

    with tempfile.TemporaryDirectory(prefix="chimera-aurora-snapshot-") as td:
        monitor_path = str(Path(td) / "monitor.sock")
        args = [
            "qemu-system-x86_64", "-machine", "q35", "-m", "4096", "-smp", "2",
            "-accel", "tcg", "-display", display,
            "-monitor", f"unix:{monitor_path},server,nowait",
            "-serial", f"file:{serial}", "-no-reboot", "-no-shutdown",
            "-boot", "order=d", "-cdrom", str(iso),
        ]
        proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        monitor = None
        try:
            monitor = monitor_connect(monitor_path, proc)
            # GRUB defaults to the hosted Linux/Aurora graphical desktop when
            # the Linux live payload is present in the ISO.
            time.sleep(5)
            command(monitor, "sendkey ret")
            # Allow Linux live-boot, autologin, Xorg/Openbox and the kiosk shell
            # to start before capturing the visible display.
            time.sleep(105)
            command(monitor, f"screendump {ppm}")
            deadline = time.monotonic() + 10
            while not ppm.is_file() and time.monotonic() < deadline:
                time.sleep(0.2)
            if not ppm.is_file() or ppm.stat().st_size < 100_000:
                raise RuntimeError("QEMU did not produce a usable graphical screen dump")
        finally:
            if monitor is not None:
                monitor.close()
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)

    subprocess.run(["convert", str(ppm), str(png)], check=True)
    ocr = subprocess.run(
        ["tesseract", str(png), "stdout"], capture_output=True, text=True, check=False
    )
    text = ocr.stdout
    ocr_file.write_text(text, encoding="utf-8")
    if ocr.returncode != 0:
        raise RuntimeError("Tesseract could not inspect the captured desktop frame")
    normalized = " ".join(text.lower().split())
    if "aurora" not in normalized or not any(
        token in normalized for token in ("applications", "file", "terminal")
    ):
        raise RuntimeError(
            "Screenshot does not contain expected Aurora desktop text; "
            f"OCR was: {text[:1200]!r}"
        )
    print(f"PASS: captured hosted Aurora desktop snapshot: {png} ({png.stat().st_size} bytes)")
    print("PASS: OCR found Aurora desktop chrome and application/terminal labels.")
    print("Boundary: hosted Linux/Openbox/WebKit GUI; not native Koronos compositor acceptance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
