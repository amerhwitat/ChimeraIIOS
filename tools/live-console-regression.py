#!/usr/bin/env python3
"""Live-OS boot regression: drive GRUB, then exercise the Koronos PID 1 REPL.

Sequence:
  1. boot the ISO and select the default (Live) GRUB entry via PS/2 "ret"
  2. wait for the `koronos:/#` prompt (proves CPL3 handoff + console read)
  3. send `help`, expect the command list and a fresh prompt
  4. send `echo second`, expect `second` and a fresh prompt
  5. idle 5 s, measure QEMU host CPU (must stay low: HLT idle, not a spin)
  6. send `pid` after the idle, expect `pid 1` (proves no hang after idle)

Exit code 0 only if every assertion passes. Never fabricates a marker.
"""
import os
import re
import socket
import subprocess
import sys
import time

ISO = "/home/moeal/chimera-build/ChimeraIIOS/build/iso/chimera-ii-os.iso"
SERIAL_PORT = 4567
MON = "/tmp/chimera-live-mon.sock"
LOG = "/tmp/chimera-live-regression.serial.log"
PROMPT = b"koronos:/#"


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
        except socket.timeout:
            return False
        except OSError:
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


def qemu_cpu_ticks(pid):
    with open(f"/proc/{pid}/stat", "rb") as f:
        data = f.read().decode("ascii", "replace")
    tail = data[data.rindex(")") + 2:].split()
    return int(tail[11]) + int(tail[12])  # utime + stime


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
    failures = []
    try:
        for _ in range(150):
            try:
                sock = socket.create_connection(("127.0.0.1", SERIAL_PORT), timeout=2)
                break
            except OSError:
                if qemu.poll() is not None:
                    log(f"FAIL: qemu exited early rc={qemu.returncode}")
                    return 2
                time.sleep(0.2)
        if sock is None:
            log("FAIL: could not connect to serial TCP")
            return 2

        r = Reader(sock)

        # 1. GRUB: wait for the menu, then press the PS/2 Enter key.
        saw_grub = r.wait(b"GNU GRUB", 60)
        log(f"GRUB menu seen: {saw_grub}")
        if not saw_grub and not r.wait(PROMPT, 5):
            failures.append("GRUB menu never appeared")
        if PROMPT not in r.buf:
            # Send both a PS/2 Enter (GRUB keyboard) and a serial CR (harmless
            # if GRUB ignores serial; discarded before the ring goes live).
            try:
                sock.sendall(b"\r")
            except OSError:
                pass
            try:
                mon = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                mon.connect(MON)
                time.sleep(1.0)
                mon.sendall(b"sendkey ret\n")
                time.sleep(0.5)
                mon.sendall(b"sendkey ret\n")
                mon.close()
                log("sent PS/2 Enter to GRUB")
            except OSError as exc:
                log(f"WARN: monitor sendkey failed: {exc}")

        # 2. Wait for the first PID 1 prompt.
        got_prompt = r.wait_count(PROMPT, 1, 150)
        log(f"first prompt: {got_prompt} (prompts={r.count(PROMPT)})")
        if not got_prompt:
            failures.append("koronos:/# prompt never appeared (no interactive PID 1)")

        if got_prompt:
            # 3. help
            before = r.count(PROMPT)
            sock.sendall(b"help\r")
            got = r.wait_count(PROMPT, before + 1, 30)
            has_help = b"commands:" in r.buf and b"echo TEXT" in r.buf
            log(f"help: prompt_returned={got} list={has_help}")
            if not (got and has_help):
                failures.append("help did not print the command list and re-prompt")

            # 4. echo second
            before = r.count(PROMPT)
            sock.sendall(b"echo second\r")
            got = r.wait_count(PROMPT, before + 1, 30)
            has_echo = re.search(rb"(?m)^second\r?$", r.buf) is not None
            log(f"echo: prompt_returned={got} output={has_echo}")
            if not (got and has_echo):
                failures.append("echo second did not produce 'second' and re-prompt")

            # 5. idle CPU while PID 1 is blocked in read(0)
            r.drain(0.5)
            t0 = qemu_cpu_ticks(qemu.pid)
            w0 = time.time()
            idle_chunk = r.drain(5.0)
            elapsed = time.time() - w0
            t1 = qemu_cpu_ticks(qemu.pid)
            hz = os.sysconf("SC_CLK_TCK")
            pct = (t1 - t0) / hz / elapsed * 100.0
            idle_prompts = idle_chunk.count(PROMPT)
            log(f"idle: host_cpu={pct:.1f}% elapsed={elapsed:.1f}s idle_prompts={idle_prompts}")
            if pct > 35.0:
                failures.append(f"idle burns host CPU ({pct:.1f}% > 35%)")
            if idle_prompts > 0:
                failures.append("prompt re-appeared while idle (PID 1 spinning, not blocked)")

            # 6. responsiveness after idle
            before = r.count(PROMPT)
            sock.sendall(b"pid\r")
            got = r.wait_count(PROMPT, before + 1, 30)
            has_pid = b"pid 1" in r.buf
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
            return 1
        log("RESULT: PASS - interactive Live console verified")
        return 0
    finally:
        if sock is not None:
            try:
                sock.close()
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
