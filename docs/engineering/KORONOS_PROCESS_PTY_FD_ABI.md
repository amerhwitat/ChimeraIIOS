# Koronos process-owned PTY file descriptors

This document describes the first syscall-facing PTY integration slice. It is intentionally narrower than a complete POSIX process/session/TTY implementation.

## Descriptor model

- PTY descriptors occupy process-local FD numbers 16–31. Existing initramfs file descriptors remain in the 3–15 range.
- A fixed process table stores PTY endpoint handles per PID; PTY pair slots are global and bounded to 16.
- A process opening `/dev/ptmx` receives a master FD. The pair starts locked.
- `TIOCGPTN` returns the PTY slot number. `TIOCSPTLCK` with integer zero unlocks it.
- Opening `/dev/pts/N` then returns the slave FD for that same PID. A second slave open is rejected.
- New pairs default to canonical input, echo and ISIG enabled. Raw/canonical settings are configurable through the kernel TTY API; Linux `TCGETS/TCSETS` user ABI translation is not yet implemented.
- Closing a master before opening its slave closes the hidden slave endpoint too. Process exit closes all PTY FDs for that PID.

## Syscall routing

Linux x86-64 syscall numbers used by the ring-3 Live self-test:
- `open=2`, `close=3`, `read=0`, `write=1`, `ioctl=16`.

Linux i386 `ioctl=54`; `brk` remains unsupported (x86-64 syscall 12 and i386 syscall 45). The x86-64 `munmap=11` mapping remains unchanged.

Implemented PTY ioctl requests:
- `TIOCGPTN=0x80045430`
- `TIOCSPTLCK=0x40045431`
- `TIOCGWINSZ=0x5413`
- `TIOCSWINSZ=0x5414`

User pointers are validated against the active address-space root before the kernel copies data.

## Acceptance

Host tests cover process isolation, descriptor allocation/reuse, master/slave data direction, canonical buffering and echo, window-size access, endpoint close and cleanup of an unclaimed slave. The Live PID 1 ring-3 self-test exercises the same open/ioctl/read/write/close syscall path and emits `[PTY] PTY_FD_SELFTEST PASS`; the full ISO QEMU COM1 test requires this marker.

## Known limitations

- There is still one active native user process. There is no fork, exec, spawn, wait or scheduler-owned child.
- PTY reads are currently nonblocking and return `-EAGAIN`; there are no scheduler wait queues, blocking reads or poll/select.
- There is no devpts filesystem, permission model, controlling session, foreground process group, job control or process signal delivery.
- `TIOCSCTTY`, `TCGETS/TCSETS`, `dup/dup2`, `O_NONBLOCK` and close-on-exec semantics are not implemented. `O_NOCTTY` is accepted but no controlling-terminal state exists yet.
- The SIGINT event is a kernel API event, not delivery to a foreground process.
- This does not yet provide a POSIX shell or make Alacritty/Rio runnable.
