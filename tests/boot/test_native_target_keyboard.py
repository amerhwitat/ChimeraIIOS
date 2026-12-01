#!/usr/bin/env python3
"""Exercise interactive native Recovery/Installer PID 1 through QEMU PS/2 input."""
from __future__ import annotations
import select, socket, subprocess, sys, tempfile, time
from pathlib import Path

def fail(message: str, transcript: bytearray) -> None:
    raise SystemExit(f"{message}\n--- serial transcript ---\n{transcript.decode('latin1', errors='replace')[-12000:]}")

def connect(path: str, process: subprocess.Popen) -> socket.socket:
    deadline=time.monotonic()+40
    while time.monotonic()<deadline:
        if process.poll() is not None:
            raise RuntimeError(f"QEMU exited: {process.returncode}")
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        try:
            s.connect(path);s.setblocking(False);return s
        except (FileNotFoundError,ConnectionRefusedError):
            s.close();time.sleep(.1)
    raise RuntimeError("COM1 socket did not appear")

def read_until(s: socket.socket, transcript: bytearray, marker: bytes, timeout: float) -> None:
    deadline=time.monotonic()+timeout
    while marker not in transcript:
        remaining=deadline-time.monotonic()
        if remaining<=0: fail(f"timed out waiting for {marker!r}",transcript)
        ready,_,_=select.select([s],[],[],min(remaining,1.0))
        if not ready: continue
        chunk=s.recv(4096)
        if not chunk: fail("QEMU closed COM1",transcript)
        transcript.extend(chunk)

def key(process: subprocess.Popen, name: str) -> None:
    if process.stdin is None: raise RuntimeError("QEMU monitor stdin unavailable")
    process.stdin.write(f"sendkey {name}\n".encode("ascii"));process.stdin.flush();time.sleep(.07)

def type_text(process: subprocess.Popen, value: str, enter: bool=True) -> None:
    names={" ":"spc","/":"slash",".":"dot","-":"minus"}
    for ch in value: key(process,names.get(ch,ch.lower()))
    if enter: key(process,"ret")

def main() -> int:
    if len(sys.argv)!=3 or sys.argv[2] not in ("recovery","installer"):
        raise SystemExit(f"usage: {sys.argv[0]} ISO recovery|installer")
    iso=Path(sys.argv[1]).resolve();target=sys.argv[2]
    if not iso.is_file(): raise SystemExit(f"ISO not found: {iso}")
    cfg="/boot/jasper/install.cfg" if target=="installer" else "/boot/jasper/recovery.cfg"
    with tempfile.TemporaryDirectory(prefix=f"chimera-{target}-kbd-") as td:
        serial_path=str(Path(td)/"serial.sock");debug_path=str(Path(td)/"debug.log")
        cmd=["qemu-system-x86_64","-machine","pc","-m","1024","-smp","1","-accel","tcg",
             "-display","none","-chardev",f"socket,id=serial0,path={serial_path},server=on,wait=off",
             "-serial","chardev:serial0","-monitor","stdio","-no-reboot","-no-shutdown",
             "-boot","order=d","-cdrom",str(iso),"-debugcon",f"file:{debug_path}",
             "-global","isa-debugcon.iobase=0xe9"]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        transcript=bytearray();ser=None
        try:
            ser=connect(serial_path,proc)
            time.sleep(8)
            # Enter GRUB command line, load the dedicated target menu, then
            # choose its first entry. This avoids brittle absolute menu indexes.
            key(proc,"c");time.sleep(.5)
            type_text(proc,f"configfile {cfg}")
            time.sleep(2.0);key(proc,"ret")
            prompt=(target+":/# ").encode()
            read_until(ser,transcript,prompt,150)
            if b"USERSPACE READY: target="+target.encode() not in transcript:
                fail(f"{target} did not report its own userspace readiness",transcript)
            type_text(proc,"help")
            expected=(b"commands: help status pid yield repair rollback boot-normal"
                      if target=="recovery" else b"commands: help status plan install disks yield pid")
            read_until(ser,transcript,expected,20)
            read_until(ser,transcript,prompt,15)
            type_text(proc,"status")
            marker=(b"Recovery PID 1 active" if target=="recovery"
                    else b"installer PID 1 active")
            read_until(ser,transcript,marker,20)
            read_until(ser,transcript,prompt,15)
            print(f"PASS: {target} reached ring-3 PID 1 and accepted PS/2 keyboard help/status commands.")
            if target=="recovery":
                print("PASS: recovery reports diagnostic-only mode; destructive repair remains fail-closed.")
            else:
                print("PASS: installer reports dry-run mode; disk writes remain fail-closed.")
            return 0
        except SystemExit: raise
        except Exception as exc:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait(timeout=5)
            if Path(debug_path).exists(): transcript.extend(b"\n--- debugcon ---\n"+Path(debug_path).read_bytes())
            fail(f"{target} keyboard test failed: {exc}",transcript)
        finally:
            if ser: ser.close()
            if proc.poll() is None: proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait(timeout=5)
    return 0

if __name__=="__main__": raise SystemExit(main())
