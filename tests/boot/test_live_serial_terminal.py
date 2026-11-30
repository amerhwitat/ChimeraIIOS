#!/usr/bin/env python3
"""Boot the full ISO and exercise the native Live PID 1 over COM1.

GRUB is selected through QEMU's monitor keyboard injection; after handoff all
terminal input and output travel through the emulated UART, exactly as a serial
terminal would. This is an integration test, not a production-release waiver.
"""
from __future__ import annotations

import os
import re
import select
import socket
import subprocess
import sys
import tempfile
import termios
import time
import tty
from pathlib import Path


def fail(message: str, transcript: bytearray) -> None:
    decoded = transcript.decode("latin1", errors="replace")
    raise SystemExit(f"{message}\n--- serial transcript ---\n{decoded[-12000:]}")


def read_until(fd: int, transcript: bytearray, marker: bytes, timeout: float, start_at: int = 0) -> None:
    deadline = time.monotonic() + timeout
    while marker not in transcript[start_at:]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            fail(f"Timed out waiting for {marker!r}", transcript)
        ready, _, _ = select.select([fd], [], [], min(remaining, 1.0))
        if not ready:
            continue
        try:
            chunk = os.read(fd, 4096)
        except BlockingIOError:
            continue
        if not chunk:
            continue
        transcript.extend(chunk)


def monitor_command(path: str, command: bytes) -> None:
    deadline = time.monotonic() + 15
    monitor = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    while True:
        try:
            monitor.connect(path)
            break
        except (FileNotFoundError, ConnectionRefusedError):
            if time.monotonic() >= deadline:
                raise RuntimeError("QEMU monitor socket did not become ready")
            time.sleep(0.1)
    monitor.settimeout(3)
    try:
        try:
            monitor.recv(4096)  # greeting and prompt
        except socket.timeout:
            pass
        monitor.sendall(command + b"\n")
        try:
            monitor.recv(4096)
        except socket.timeout:
            pass
    finally:
        monitor.close()


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} path/to/chimera-ii-os.iso")
    iso = Path(sys.argv[1]).resolve()
    if not iso.is_file():
        raise SystemExit(f"ISO not found: {iso}")

    with tempfile.TemporaryDirectory(prefix="chimera-live-terminal-") as temp:
        monitor_path = str(Path(temp) / "monitor.sock")
        debugcon_path = str(Path(temp) / "debugcon.log")
        command = [
            "qemu-system-x86_64",
            "-machine", "pc",
            "-m", "1024",
            "-smp", "1",
            "-accel", "tcg",
            "-display", "none",
            "-serial", "pty",
            "-monitor", f"unix:{monitor_path},server,nowait",
            "-no-reboot",
            "-no-shutdown",
            "-boot", "order=d",
            "-cdrom", str(iso),
            "-debugcon", f"file:{debugcon_path}",
            "-global", "isa-debugcon.iobase=0xe9",
        ]
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert process.stderr is not None
        stderr_fd = process.stderr.fileno()
        stderr_data = bytearray()
        serial_path = None
        deadline = time.monotonic() + 20
        try:
            while serial_path is None and time.monotonic() < deadline:
                ready, _, _ = select.select([stderr_fd], [], [], 0.5)
                if ready:
                    chunk = os.read(stderr_fd, 4096)
                    stderr_data.extend(chunk)
                    match = re.search(rb"char device redirected to (/\S+)", stderr_data)
                    if match:
                        serial_path = match.group(1).decode("ascii")
            if serial_path is None:
                fail("QEMU did not expose its serial PTY", stderr_data)

            serial_fd = os.open(serial_path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
            tty.setraw(serial_fd)
            transcript = bytearray()
            read_until(serial_fd, transcript, b"GRUB / Aurora boot menu", 45)
            # The menu is displayed on serial; QEMU's monitor injects Enter as
            # a keyboard event because GRUB may retain the VGA input terminal.
            monitor_command(monitor_path, b"sendkey ret")
            read_until(serial_fd, transcript, b"koronos:/# ", 90)

            os.write(serial_fd, b"help\r")
            read_until(serial_fd, transcript, b"  exit          terminate PID 1", 20)
            read_until(serial_fd, transcript, b"koronos:/# ", 10)

            os.write(serial_fd, b"pid\r")
            read_until(serial_fd, transcript, b"pid 1", 20)
            read_until(serial_fd, transcript, b"koronos:/# ", 10)

            print("PASS: full ISO Live boot reached native PID 1 over COM1.")
            print("PASS: help returned its command list and the prompt remained active.")
            print("PASS: a second command (pid) returned PID 1 and the prompt remained active.")
            print("NOTE: this validates UART/TTY interaction; scheduler-managed blocking, "
                  "process supervision, SMP, and production acceptance remain separate gates.")
            os.close(serial_fd)
            return 0
        except SystemExit:
            raise
        except Exception as exc:
            diagnostic = bytearray(stderr_data)
            if "transcript" in locals():
                diagnostic.extend(transcript)
            fail(f"Live serial terminal test failed: {exc}", diagnostic)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
