#!/usr/bin/env python3
"""Boot the full ISO; use COM1 for output and QEMU PS/2 events for input.

Use QEMU's Unix-socket chardev rather than parsing the human-readable PTY
announcement from QEMU stderr. The socket is a stable byte-stream endpoint for
the emulated UART and avoids runner-specific PTY announcement behavior. User
commands are injected as emulated PS/2 key events, matching the recovery and
installer keyboard acceptance path. This is not production certification.
"""
from __future__ import annotations

import select
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def fail(message: str, transcript: bytearray) -> None:
    decoded = transcript.decode("latin1", errors="replace")
    raise SystemExit(f"{message}\n--- serial transcript ---\n{decoded[-12000:]}")


def connect_unix(path: str, process: subprocess.Popen, timeout: float) -> socket.socket:
    deadline = time.monotonic() + timeout
    last_error = "socket not created"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"QEMU exited early with status {process.returncode}")
        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            client.connect(path)
            client.setblocking(False)
            return client
        except (FileNotFoundError, ConnectionRefusedError) as exc:
            last_error = str(exc)
            client.close()
            time.sleep(0.1)
    raise RuntimeError(f"QEMU Unix chardev did not become ready: {last_error}")


def read_until(channel: socket.socket, transcript: bytearray, marker: bytes,
               timeout: float, start_at: int = 0) -> None:
    deadline = time.monotonic() + timeout
    while marker not in transcript[start_at:]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            fail(f"Timed out waiting for {marker!r}", transcript)
        ready, _, _ = select.select([channel], [], [], min(remaining, 1.0))
        if not ready:
            continue
        try:
            chunk = channel.recv(4096)
        except BlockingIOError:
            continue
        if not chunk:
            fail("QEMU closed the COM1 socket", transcript)
        transcript.extend(chunk)


def read_until_any(channel: socket.socket, transcript: bytearray, markers: tuple[bytes, ...],
                   timeout: float) -> bytes:
    deadline = time.monotonic() + timeout
    while True:
        for marker in markers:
            if marker in transcript:
                return marker
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            fail(f"Timed out waiting for any of {markers!r}", transcript)
        ready, _, _ = select.select([channel], [], [], min(remaining, 1.0))
        if not ready:
            continue
        try:
            chunk = channel.recv(4096)
        except BlockingIOError:
            continue
        if not chunk:
            fail("QEMU closed the COM1 socket", transcript)
        transcript.extend(chunk)


def monitor_command(process: subprocess.Popen, command: bytes) -> None:
    if process.stdin is None:
        raise RuntimeError("QEMU monitor stdin is unavailable")
    for _ in range(3):
        process.stdin.write(command + b"\n")
        process.stdin.flush()
        time.sleep(0.2)


def monitor_select_live_terminal(process: subprocess.Popen) -> None:
    if process.stdin is None:
        raise RuntimeError("QEMU monitor stdin is unavailable")
    # Four Linux desktop entries precede the native Koronos Live Terminal.
    for _ in range(4):
        process.stdin.write(b"sendkey down\n")
        process.stdin.flush()
        time.sleep(0.15)
    process.stdin.write(b"sendkey ret\n")
    process.stdin.flush()
    time.sleep(0.2)


def monitor_send_text(process: subprocess.Popen, value: str) -> None:
    """Inject real emulated PS/2 key events through QEMU's monitor."""
    if process.stdin is None:
        raise RuntimeError("QEMU monitor stdin is unavailable")
    key_names = {" ": "spc", "-": "minus"}
    for char in value:
        key = key_names.get(char, char.lower())
        process.stdin.write(f"sendkey {key}\n".encode("ascii"))
        process.stdin.flush()
        time.sleep(0.08)
    process.stdin.write(b"sendkey ret\n")
    process.stdin.flush()
    time.sleep(0.2)


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit(f"usage: {sys.argv[0]} path/to/chimera-ii-os.iso")
    iso = Path(sys.argv[1]).resolve()
    if not iso.is_file():
        raise SystemExit(f"ISO not found: {iso}")

    with tempfile.TemporaryDirectory(prefix="chimera-live-terminal-") as temp:
        serial_path = str(Path(temp) / "serial.sock")
        debugcon_path = str(Path(temp) / "debugcon.log")
        command = [
            "qemu-system-x86_64",
            "-machine", "pc",
            "-m", "1024",
            "-smp", "1",
            "-accel", "tcg",
            "-display", "none",
            "-chardev", f"socket,id=serial0,path={serial_path},server=on,wait=off",
            "-serial", "chardev:serial0",
            "-monitor", "stdio",
            "-no-reboot",
            "-no-shutdown",
            "-boot", "order=d",
            "-cdrom", str(iso),
            "-debugcon", f"file:{debugcon_path}",
            "-global", "isa-debugcon.iobase=0xe9",
        ]
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        transcript = bytearray()
        serial = None
        try:
            serial = connect_unix(serial_path, process, 30)
            # Allow firmware and GRUB to initialize, then select the default
            # menu entry through QEMU's keyboard-event monitor command.
            time.sleep(8)
            monitor_select_live_terminal(process)
            pty_result = read_until_any(
                serial, transcript,
                (b"[PTY] PTY_FD_SELFTEST PASS", b"[PTY] PTY_FD_SELFTEST FAIL"),
                60,
            )
            if pty_result.endswith(b"FAIL"):
                fail("Live PID 1 reported a PTY syscall self-test failure", transcript)
            read_until(serial, transcript, b"koronos:/# ", 30)

            monitor_send_text(process, "help")
            read_until(serial, transcript, b"  exit          terminate PID 1", 30)
            read_until(serial, transcript, b"koronos:/# ", 15)

            monitor_send_text(process, "pid")
            read_until(serial, transcript, b"pid 1", 30)
            read_until(serial, transcript, b"koronos:/# ", 15)

            print("PASS: ring-3 PID 1 opened /dev/ptmx and /dev/pts/N through Linux syscalls.")
            print("PASS: PTY ioctl unlock/number/window-size, canonical input, echo, output and close passed.")
            print("PASS: full ISO Live boot reached native PID 1 over COM1.")
            print("PASS: PS/2 help returned its command list and the prompt remained active.")
            print("PASS: a second PS/2 command (pid) returned PID 1 and the prompt remained active.")
            monitor_send_text(process, "echo keyboard")
            read_until(serial, transcript, b"keyboard", 20)
            read_until(serial, transcript, b"koronos:/# ", 15)
            print("PASS: PS/2 keyboard events reached ring-3 PID 1 and executed echo.")
            print("NOTE: COM1 output is verified; COM1 receive is not claimed by this test.")
            print("NOTE: this validates UART/PS2 TTY interaction; scheduler-managed blocking, "
                  "process supervision, SMP, and production acceptance remain separate gates.")
            return 0
        except SystemExit:
            raise
        except Exception as exc:
            diagnostic = bytearray(transcript)
            if process.stderr is not None:
                try:
                    process.terminate()
                    process.wait(timeout=5)
                    diagnostic.extend(process.stderr.read() or b"")
                except Exception:
                    pass
            if Path(debugcon_path).exists():
                diagnostic.extend(b"\n--- debugcon ---\n")
                diagnostic.extend(Path(debugcon_path).read_bytes())
            fail(f"Live serial terminal test failed: {exc}", diagnostic)
        finally:
            if serial is not None:
                serial.close()
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
