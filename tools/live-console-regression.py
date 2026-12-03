#!/usr/bin/env python3
"""Live-OS boot regression: drive GRUB, then exercise the Koronos PID 1 REPL.

Sequence:
  1. boot the ISO and select the default (Live) GRUB entry via PS/2 "ret"
  2. wait for the `koronos:/#` prompt (proves CPL3 handoff + console read)
  3. send `help`, expect the command list and a fresh prompt
  4. send `echo second`, expect `second` and a fresh prompt
  5. idle 5 s, measure QEMU host CPU (must stay low: HLT idle, not a spin)
  6. send `pid` after the idle, expect `pid 1` (proves no hang after idle)

GRUB only reads the PS/2 keyboard (`terminal_output serial` is set but not
`terminal_input serial`), so the Enter key is injected through the QEMU
monitor while boot diagnostics are read from the COM1 TCP socket.

Exit code 0 only if every assertion passes. Never fabricates a marker.
"""
import os
import re
import socket
import subprocess
import sys
import time

ISO = os.environ.get(
    "CHIMERA_ISO",
    "/home/moeal/chimera-build/ChimeraIIOS/build/iso/chimera-ii-os.iso",
)
SERIAL_PORT = int(os.environ.get("CHIMERA_SERIAL_PORT", "4567"))
MON = os.environ.get("CHIMERA_MONITOR_SOCK", "/tmp/chimera-live-mon.sock")
LOG = os.environ.get("CHIMERA_SERIAL_LOG", "/tmp/chimera-live-regression.serial.log")
PROMPT = b"koronos:/#"
BOOT_TIMEOUT = float(os.environ.get("CHIMERA_BOOT_TIMEOUT", "360"))
CMD_TIMEOUT = float(os.environ.get("CHIMERA_CMD_TIMEOUT", "60"))
IDLE_SECONDS = 5.0
IDLE_CPU_LIMIT = 35.0


def log(msg):
    print(f"[regress] {msg}", flush=True)


class Reader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b""

    def _recv(self, timeout):
        self.sock.settimeout(max(0.05, timeout))
        try:
            chunk = self.sock.recv(65536)
        except (socket.timeout, OSError):
            return False
        if chunk:
            self.buf += chunk
            return True
        return False

    def wait(self, needle, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if needle in self.buf:
                return True
            self._recv(end - time.time())
        return needle in self.buf

    def wait_count(self, needle, at_least, timeout):
        end = time.time() + timeout
        while time.time() < end:
            if self.buf.count(needle) >= at_least:
                return True
            self._recv(end - time.time())
        return self.buf.count(needle) >= at_least

    def drain(self, seconds):
        start = len(self.buf)
        end = time.time() + seconds
        while time.time() < end:
            self._recv(end - time.time())
        return self.buf[start:]

    def count(self, needle):
        return self.buf.count(needle)

    def tail(self, limit=3000):
        return self.buf[-limit:].decode("utf-8", "replace")


def qemu_cpu_ticks(pid):
    with open(f"/proc/{pid}/stat", "rb") as f:
        data = f.read().decode("ascii", "replace")
    tail = data[data.rindex(")") + 2:].split()
    return int(tail[11]) + int(tail[12])  # utime + stime


def connect_tcp(port, timeout, qemu=None):
    end = time.time() + timeout
    while time.time() < end:
        try:
            return socket.create_connection(("127.0.0.1", port), timeout=2)
        except OSError:
            if qemu is not None and qemu.poll() is not None:
                return None
            time.sleep(0.2)
    return None


def connect_unix(path, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(path)
            return sock
        except OSError:
            time.sleep(0.2)
    return None


def send_ret(monitor):
    if monitor is None:
        return False
    try:
        monitor.sendall(b"sendkey ret\n")
        return True
    except OSError:
        return False


def main():
    if not os.path.isfile(ISO):
        log(f"FAIL: ISO missing: {ISO}")
        return 2
    try:
        os.unlink(MON)
    except FileNotFoundError:
        pass

    cmd = [
        "qemu-system-x86_64", "-machine", "pc", "-m", "2048", "-smp", "1",
        "-accel", "tcg", "-display", "none", "-no-reboot",
        "-monitor", f"unix:{MON},server=on,wait=off",
        "-serial", f"tcp:127.0.0.1:{SERIAL_PORT},server=on,wait=off",
        "-boot", "d", "-cdrom", ISO,
    ]
    log("launching: " + " ".join(cmd))
    qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    sock = None
    monitor = None
    failures = []
    try:
        sock = connect_tcp(SERIAL_PORT, 90, qemu)
        if sock is None:
            log(f"FAIL: could not connect to serial TCP (qemu rc={qemu.poll()})")
            return 2
        r = Reader(sock)

        monitor = connect_unix(MON, 60)
        if monitor is None:
            log("WARN: QEMU monitor unavailable; relying on GRUB default entry")

        # 1. Boot: GRUB's default entry is the Live target. Press Enter so the
        #    300 s menu timeout is not paid, and keep pressing until the kernel
        #    console shows up (each press is harmless once boot has started).
        saw_grub = False
        deadline = time.time() + BOOT_TIMEOUT
        next_key = 0.0
        # The SVGA artwork/intro phase runs before the menu is drawn. Only press
        # Enter once the explicit marker appears, with a bounded fallback for a
        # firmware that never emits it.
        menu_deadline = None
        while time.time() < deadline and PROMPT not in r.buf:
            if not saw_grub and b"GNU GRUB" in r.buf:
                saw_grub = True
                menu_deadline = time.time() + 25.0
                log("GRUB menu seen; waiting for menu-ready marker")
            menu_ready = b"CHIMERA_MENU_READY" in r.buf
            if menu_deadline and time.time() >= menu_deadline:
                menu_ready = True
            if menu_ready and time.time() >= next_key:
                send_ret(monitor)
                next_key = time.time() + 2.0
            r._recv(0.5)
        log(f"GRUB menu seen: {saw_grub} (informational)")
        if PROMPT in r.buf:
            log("kernel console prompt observed")

        got_prompt = r.wait_count(PROMPT, 1, 15)
        log(f"first prompt: {got_prompt} (prompts={r.count(PROMPT)})")
        if not got_prompt:
            failures.append("koronos:/# prompt never appeared (no interactive PID 1)")

        if got_prompt:
            # 3. help
            before = r.count(PROMPT)
            sock.sendall(b"help\r")
            got = r.wait_count(PROMPT, before + 1, CMD_TIMEOUT)
            has_help = b"commands:" in r.buf and b"echo TEXT" in r.buf
            log(f"help: prompt_returned={got} list={has_help}")
            if not (got and has_help):
                failures.append("help did not print the command list and re-prompt")

            # 4. echo second
            before = r.count(PROMPT)
            sock.sendall(b"echo second\r")
            got = r.wait_count(PROMPT, before + 1, CMD_TIMEOUT)
            has_echo = re.search(rb"(?m)^second\r?$", r.buf) is not None
            log(f"echo: prompt_returned={got} output={has_echo}")
            if not (got and has_echo):
                failures.append("echo second did not produce 'second' and re-prompt")

            # 5. idle CPU while PID 1 is blocked in read(0)
            r.drain(0.5)
            t0 = qemu_cpu_ticks(qemu.pid)
            w0 = time.time()
            idle_chunk = r.drain(IDLE_SECONDS)
            elapsed = time.time() - w0
            t1 = qemu_cpu_ticks(qemu.pid)
            hz = os.sysconf("SC_CLK_TCK")
            pct = (t1 - t0) / hz / elapsed * 100.0
            idle_prompts = idle_chunk.count(PROMPT)
            log(f"idle: host_cpu={pct:.1f}% elapsed={elapsed:.1f}s idle_prompts={idle_prompts}")
            if pct > IDLE_CPU_LIMIT:
                failures.append(f"idle burns host CPU ({pct:.1f}% > {IDLE_CPU_LIMIT:.0f}%)")
            if idle_prompts > 0:
                failures.append("prompt re-appeared while idle (PID 1 spinning, not blocked)")

            # 6. responsiveness after idle
            before = r.count(PROMPT)
            sock.sendall(b"pid\r")
            got = r.wait_count(PROMPT, before + 1, CMD_TIMEOUT)
            has_pid = re.search(rb"(?m)^pid 1\r?$", r.buf) is not None
            log(f"pid after idle: prompt_returned={got} output={has_pid}")
            if not (got and has_pid):
                failures.append("no response to pid after idle (console hung)")

        try:
            with open(LOG, "wb") as f:
                f.write(r.buf)
            log(f"serial log: {LOG} ({len(r.buf)} bytes)")
        except OSError:
            pass

        if failures:
            log("RESULT: FAIL")
            for item in failures:
                log(f"  - {item}")
            log("--- serial tail ---")
            sys.stdout.write(r.tail() + "\n")
            sys.stdout.flush()
            return 1
        log("RESULT: PASS - interactive Live console verified")
        return 0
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
            os.unlink(MON)
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    sys.exit(main())
