# 2026-12-03 Live boot screen diagnosis

## Observed behavior

The supplied boot screenshot reaches the native Koronos Live init ELF and remains at
`koronos:/#`. The visible trace includes Multiboot2 module discovery, validated
read-only CPIO root setup, ring-3 entry, a user-originated syscall, userspace readiness,
and the PID 1 active marker.

This is not a kernel boot hang at the displayed point. The process is waiting in its
interactive text-console loop.

## Exact source cause

- `kernel/targets/live_init.c` prints the text-console banner and enters a REPL.
- `boot/jasper/live.cfg` loads `/boot/koronos/koronos.elf` with the freestanding
  `target-init-live.elf`; it does not load a Linux kernel.
- `boot/loader-menu.cfg` routes the default Aurora-named entry into that native
  Koronos path.
- The native Koronos target does not yet have a production exec/session manager,
  graphics device stack, compositor, or desktop-session handoff.
- The separate `live-image/build.sh chimera` path builds a Debian/Linux-hosted
  Aurora desktop image. It is a different boot architecture and must not be
  described as a native Koronos desktop.

## Changes in this commit

- The native Live init banner now states that this is a text-only ring-3 console
  and that the graphical session is unavailable.
- The REPL `help` output and `desktop` command explicitly report the missing
  native graphical handoff rather than leaving the user to infer a frozen boot.
- Jasper and top-level GRUB labels now identify the native Live target as
  text-only and no longer advertise it as an Aurora desktop.

These are honesty and boot-menu clarity fixes. They do **not** implement the
missing compositor/session manager and do not claim the screenshot's requested
graphical desktop has been fixed.

## Required implementation before native desktop acceptance

1. Complete a persistent process model with exec, wait/reap, signals and safe
   process/address-space teardown.
2. Unpack and mount the live rootfs with VFS-backed /dev, /proc, /sys and /tmp.
3. Bring up framebuffer/GOP or a supported graphics device, input, fonts and
   display modes in the native path.
4. Implement or port a native compositor/window manager and session manager.
5. Launch Aurora as a real userspace session from PID 1; supervise and restart
   the compositor/panel/session clients.
6. Test desktop launch, keyboard/mouse, resolution changes, application launch,
   shutdown/reboot and recovery under BIOS and UEFI from the same immutable ISO.
7. Keep the release gate blocked until fresh runtime traces and screenshots
   demonstrate the actual native session.

## Verification boundary

The source edits are committed to the integration branches. They have not yet
been rebuilt or boot-tested in this change. CI results and new ISO digests must
be checked before claiming even the text-console messaging change is present in
a new ISO. The previously produced ISO artifacts are unchanged.
