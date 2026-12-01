# Chimera II OS — Recovery Terminal

## Native Koronos Recovery target

The main GRUB menu routes **Repair Terminal / Recovery** to `/boot/jasper/recovery.cfg`. The canonical menu stages all three required native target inputs:

- `/boot/targets/target-init-recovery.elf` — freestanding ring-3 Recovery PID 1.
- `/boot/recovery/chimera-recovery-initramfs.cpio` — bounded newc archive used as the read-only RAM root namespace.
- `/boot/recovery/recovery-manifest.json` — target metadata and integrity contract.

Koronos validates the archive and `/init` entry, maps the RAM namespace and reserves bounded writable `/tmp`. It does **not** yet provide a general VFS or execute the archive's BusyBox `/init` as a second process. The native Recovery prompt is the freestanding ring-3 ELF in `kernel/targets/recovery_init.c`, not the separate BusyBox script described below.

### Native Recovery prompt commands

- `help` — show the native command list.
- `status` — report PID 1 and diagnostic-only state.
- `pid` — report the active PID.
- `yield` — invoke the current yield syscall.
- `repair` — explicitly refuse; no filesystem repair backend is accepted.
- `rollback` — explicitly refuse; no verified rollback transaction is available.
- `boot-normal` — explicitly refuse; installed-root handoff is not implemented.

The prompt uses the kernel's line-oriented ring-3 `read(0)` path. PS/2 set-1 keyboard input is polled from the 8042 output buffer; IRQ1 remains masked. The full-ISO workflow exercises `help` and `status` through QEMU monitor-injected PS/2 events in `tests/boot/test_native_target_keyboard.py`. That QEMU acceptance is pending on the latest ISO build; source presence alone is not a keyboard pass.

## Separate BusyBox recovery helper

`tools/boot/chimera-recovery-console.sh` is a separate early-userspace shell helper staged into the recovery initramfs. It contains commands for disk discovery, read-only mounts, filesystem checks, explicit repair confirmation, logs, and target inspection. Those commands are **not** exposed by the native Koronos Recovery ELF today, because Koronos does not yet exec the initramfs `/init` or provide the filesystem/process interfaces they require. Do not present the BusyBox command set as available from the native Koronos prompt.

The helper is intended to remain non-destructive by default. Its repair helper requires an explicit `REPAIR` confirmation; this source-level guard is not evidence of a production recovery transaction.

## Current limits

- No general persistent VFS or verified installed-root mount.
- No native disk filesystem repair, rollback or installed-root boot.
- No child-process spawn/exec to launch BusyBox as a separate native process.
- No durable installer writes or reboot-persistence acceptance.
- No native graphical compositor or pointer stack.

Recovery is currently a diagnostic terminal, not a production repair environment. The production release gate remains closed until real disk fixtures, immutable before/after hashes, reboot persistence and recovery postconditions pass.

## Build artifacts

The live boot build produces:

```text
build/live-boot/boot/recovery/chimera-recovery-initramfs.cpio
build/live-boot/boot/recovery/chimera-recovery-initramfs.img
build/live-boot/boot/recovery/recovery-manifest.json
```

The ISO stages the canonical files at:

```text
/boot/targets/target-init-recovery.elf
/boot/recovery/chimera-recovery-initramfs.cpio
/boot/recovery/recovery-manifest.json
/boot/jasper/recovery.cfg
```

The structured ISO layout generator and the full ISO builder both preserve the canonical Recovery menu. Regression coverage lives in `tests/boot/test_iso_target_routing_artwork.py`; the end-to-end keyboard test is `tests/boot/test_native_target_keyboard.py`.
