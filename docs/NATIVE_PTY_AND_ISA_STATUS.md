# Koronos native PTY, process-FD and ISA/command audit

## Implemented source layers

The PTY work is now layered across the stacked changes:

1. **Transport:** 16 generation-tagged PTY pairs, each with independent 4096-byte directional rings, endpoint PID ownership, nonblocking partial reads/writes, peer-close semantics and window-size metadata.
2. **TTY line discipline:** raw/canonical input, canonical buffering until EOL, echo, erase, kill, EOF handling and a retrievable SIGINT event. The SIGINT event is not delivered to a process signal queue.
3. **Process descriptors:** per-PID descriptor tables with PTY FDs 16–31, master/slave ownership, PTY lock/unlock, stable PTY number, descriptor reuse and close-all cleanup.
4. **Syscall integration:** Linux x86-64 `open`, `read`, `write`, `close` and `ioctl` paths for `/dev/ptmx` and `/dev/pts/N`; supported ioctls are `TIOCGPTN`, `TIOCSPTLCK`, `TIOCGWINSZ` and `TIOCSWINSZ`. Linux syscall-number translation tests cover x86-64 and i386 ioctl mappings.
5. **Ring-3 integration probe:** Live PID 1 opens a PTY master, queries/unlocks it, opens the slave, exercises canonical input/echo and slave output, changes window size, and closes both descriptors through the actual syscall ABI.

The host suite covers transport, line discipline, process ownership/isolation, descriptor cleanup and syscall translation. The kernel build compiles the process-FD and syscall integration code. The full-ISO serial transcript must show `[PTY] PTY_FD_SELFTEST PASS`; current interactive commands are injected through QEMU's PS/2 keyboard path, not COM1 receive.

## Explicit PTY/process limitations

- PTY reads are nonblocking; empty reads return `-EAGAIN`. There are no scheduler wait queues, poll/select wakeups or blocking TTY reads.
- There is still one active native userspace target process. The current process table/ELF loader does not yet create independently scheduled child contexts.
- No native `fork`/`execve`/`spawn`/wait/reap lifecycle, inherited descriptor table, `dup`/`dup2`, pipelines or shell job control.
- No controlling sessions, process groups, foreground job ownership or delivery of terminal-generated signals to a process.
- No complete devpts filesystem/permissions or full POSIX `termios` ABI (`TCGETS/TCSETS`, flow control, output post-processing and complete control-character semantics).
- The current Live REPL is a ring-3 interactive command loop, not a POSIX shell and not a process supervisor.
- Alacritty and Rio are not yet ported, built or runnable as native Koronos GUI applications.

## Current catalogue audit

The checked-in canonical database contains 104 architecture rows and 154 instruction forms: 57 CISC, 92 RISC, and 5 project-defined custom forms. Only 14 architecture rows have any instruction forms; 90 are catalog-only. The generated encoding registry contains 154 templates and 54 worked samples. These are catalog figures, not proof of a complete encoder, decoder, interpreter, JIT, or hardware implementation.

The command/ISA coverage manifest declares 853 unique command names and 104 architecture rows. It declares 15 native command-source handlers: `pwd`, `echo`, `ls`, `cp`, `mv`, `touch`, `mkdir`, `rm`, `cat`, `clear`, `whoami`, `hostname`, `date`, `true`, and `false`. Those are source handlers, not 853 built command binaries. The Linux command registry has 111 entries across eight command groups before cross-platform aliases and deduplication.

The report script computes counts from canonical files instead of trusting a stale summary. It fails on an inconsistent declared native-source command count.

## Executable identification and compatibility

- `tools/binary/inspect_binary.py` passively identifies ELF, PE/COFF, Mach-O (including universal binaries) and WebAssembly headers, architecture and selected format metadata. It never executes the inspected file.
- `tools/commands/chimera-run` searches PATH, identifies scripts and binary formats, runs native host-compatible ELF/scripts, and routes foreign ELF/PE/Mach-O/WASM/DOS payloads only when an explicitly configured provider is installed.
- The dispatcher fails closed when a compatibility provider is missing. Format detection is not ABI compatibility: PE imports/relocations/TLS/SEH, Mach-O dyld/runtime, WASM WASI, foreign ELF sysroots and OS service APIs still require actual implementations.
- The native command multicall source has 15 handlers. Cross-built x86-64, AArch64 and RISC-V64 artifacts target GNU/Linux ABI; they are not independent Koronos-native binaries and have not been proven to execute under Koronos.
- 853 catalogue names do not mean 853 executable artifacts exist. Candidate-only commands remain blocked until an actual native or compatibility provider is built, staged and tested.

## Architecture boundary

- Current bootable Koronos target: x86-64 (CISC).
- RISC-V64: first RISC target to implement and validate; the current kernel Makefile rejects all non-x86_64 ARCH values.
- AArch64 and RISC-V64 configuration symbols are experimental declarations, not built kernels.
- C8192/R8192 are project-defined research profiles; they are not currently a physical CPU backend. The ISA database lists five C8192 forms and zero R8192 forms.

The 104-row ISA database is an inventory. It is not a universal native implementation. Each enabled target needs a versioned profile, complete instruction/extension scope, encoder/decoder, semantic backend, privilege/exception model, ABI, linker/loader support, toolchain, emulator/hardware target and conformance suite. Never mark a target native based only on catalog presence.

## Remaining implementation priorities

1. Add scheduler-owned resumable process/thread contexts and safe context-switch integration; replace the synchronous single-process target handoff with a scheduled PID 1.
2. Add native spawn/exec, wait/reap, address-space lifecycle, per-process descriptor inheritance, pipes and signal delivery.
3. Add scheduler wait queues and wakeups; convert PTY reads to blocking/pollable operations and complete session/process-group/foreground-job control.
4. Add the full POSIX TTY ABI, controlling-terminal ownership, terminal signal delivery and a devpts namespace.
5. Port and test a POSIX shell baseline against the native process, filesystem, syscall and PTY contracts. Replace any hosted `popen()` path with native execution.
6. Port and build Alacritty/Rio only after native graphics, input, font, GPU/software-rendering, PTY and runtime contracts exist.
7. Implement and verify x86-64 CISC first, then add a separate RV64GC/RISC-V64 boot target with its own entry, interrupt/trap, page-table, timer, SMP, syscall, ELF ABI and QEMU acceptance.
8. Add sourced, license-reviewed ISA tables and instruction semantics per architecture and extension; build assembler/disassembler/encoder/decoder artifacts per target; run differential conformance against trusted reference implementations.
9. Expand the command provider set only when each command has an executable artifact, target ABI declaration, provider provenance and native/compatibility acceptance test.

## Reference material and clean-room use

- `W2K-ASM.txt - Notepad.pdf` is used as a historical x86 kernel-architecture reference for trap-frame layout, system-service entry/dispatch, `KiSwapThread`/`SwapContext`, interrupt dispatch, DPC/APC sequencing and per-processor context ownership. These are design concepts to re-implement, not Windows source to copy.
- Linux v7.2.2 is pinned as a reproducible GPL-2.0-only reference snapshot at commit `52c36105f76e96b638152a42e735f2e7767ed946`. Relevant architectural areas include `drivers/tty/pty.c`, `drivers/tty/tty_io.c`, `drivers/tty/n_tty.c`, `kernel/sched/core.c`, `kernel/fork.c` and `fs/exec.c`. The Koronos implementation is clean-room and retains separate provenance/licensing; no GPL Linux implementation code is copied into the native Koronos kernel.
- The requested v7.2.2 pin is intentionally historical and reproducible, not the newest upstream stable release. Refreshing to a newer kernel requires a deliberate pin and compatibility review rather than silently floating the source reference.

## Validation and evidence rules

`tests/kernel/run-pty-tests.sh` covers host PTY transport, line discipline, process descriptors and syscall-number translation. `tools/audit_native_command_isa.py` reports canonical counts and source-backed command claims. Kernel/ISO CI must separately prove compilation and ring-3 execution.

A successful kernel build, host test, ISO composition or boot smoke test does not establish production userspace acceptance. The Live/Installer/Recovery target manifests remain probe-only until the actual filesystem, process, service, desktop and install/recovery postconditions are demonstrated. Production release certification stays fail-closed.


## 2026-12-01 — latest build and runtime evidence

The following results are tied to immutable commit heads and must not be conflated:

- Full ISO run `46605547090` on head `54d87176fd5cb576c3391d5942ae411fce43bff3` composed the ISO, validated target payloads/artwork and passed the initial headless QEMU boot smoke. It reached ring-3 Live PID 1 and emitted `[PTY] PTY_FD_SELFTEST PASS`, then timed out waiting for the Live `help` response after the harness sent input over COM1. Recovery/Installer PS/2 steps were skipped. The uploaded artifact was only 276 bytes of metadata/checksum data, not a usable ISO.
- The harness now injects Live commands through QEMU's PS/2 keyboard while retaining COM1 as the output transcript. Latest full ISO run `46608503148` on head `435eba71d8e2f11d1038d0b793de67d2472b4c8e` is pending; no new full-ISO Live/Recovery/Installer keyboard pass is claimed.
- Immutable boot/handoff matrix `46605547287` passed its six Live/Installer/Recovery × BIOS/UEFI PID-1 handoff probes on the preceding head. Its workflow is explicitly not production certification; it does not prove filesystem, install persistence, recovery repair, installed-root boot, or desktop acceptance.
- Separate native CPU-gate jobs on the preceding head reported preemption, AP/SMP and native-stack test passes. These targeted tests do not establish the complete production scheduler or six-case release acceptance.

### Packaging defects found by trace inspection

Installer GRUB output exposed missing `/boot/ai/knowledge-db.json` and `/boot/visual/aurora-installer.png` module references. The Live ISO staging path had not copied the knowledge database, and the referenced installer PNG did not exist in the source artwork directory. The repair now:
- stages `config/ai/knowledge-db.json` at `/boot/ai/knowledge-db.json` and writes a SHA-256 sidecar;
- points the installer background module at the already-staged `/boot/grub/aurora-wayland-glass.jpg`;
- adds regression checks for those module paths and requires the full ISO workflow to extract/parse the embedded knowledge database;
- makes the immutable boot matrix fail on GRUB missing-file errors and labels its result as boot/PID-1 handoff only.

### SMP APIC compatibility repair

Commit `addeebabef8cea52e79214a2ae1e8f77d05fefb7` adds a legacy xAPIC MMIO fallback when CPUID does not advertise x2APIC. It programs the local APIC through the architected APIC-base MSR and MMIO ICR registers, checks IPI delivery status, and retains x2APIC MSR dispatch when supported. The new kernel build and two-CPU overlap gate are pending; do not count this code change as proof of AP startup.

### Production disposition remains unchanged

The target init manifests still declare `payload_kind=ring3-readiness-probe` and `production_ready=false`. No complete native installer transaction, persistent installed-root reboot, recovery repair/rollback postcondition, full filesystem semantics, process lifecycle, or native Aurora desktop boot has been demonstrated. Do not publish or label the ISO production-ready until those tests and manifests change with corresponding immutable runtime evidence.


## Interactive console keyboard and target selection — 2026-12-01

The native console's PS/2 set-1 path is polled by the ring-3 read(0) consumer; IRQ1 remains masked because there is no dedicated keyboard interrupt handler. Shift/Caps, printable US keys, Enter, Backspace and Tab are translated. The source also wires COM1 receive IRQ4 into the console ring, but the latest full-ISO test did not obtain a command response from COM1 input. COM1 receive is therefore not end-to-end accepted. The corrected QEMU harness sends Live commands through monitor-injected PS/2 events and uses COM1 for the serial transcript.

Recovery PID 1 runs a ring-3 interactive diagnostic prompt, and Installer PID 1 runs a ring-3 interactive planning prompt. Their PS/2 help/status round trips are included in the full-ISO workflow but were skipped in run `46605547090`; the latest run `46608503148` is pending. Repair, rollback and disk-install commands explicitly refuse work until real filesystem/block backends and persistence postconditions exist; these prompts do not imply production recovery or installation.

The full ISO workflow now builds the separate Debian Trixie/Aurora Linux live image and embeds its kernel, initrd and SquashFS payload. GRUB offers the hosted Aurora/Jasper/Gates/Classic GUI targets when all three files are present, with the GUI as the default. Native Koronos Live Terminal, Installer and Recovery remain selectable. The hosted desktop is **not** a native Koronos compositor/session, and the shipped Linux kernel is still Debian's package kernel, not the pinned Linux v7.2.2 source build.


## Reference traceability: Windows 2000 x86 kernel assembly and Linux v7.2.2

The W2K-ASM Notepad PDF was reviewed as a historical x86 kernel reference, not as source to copy. The relevant dispatcher passages around PDF pages 254–255 show the ordering constraints in KiSwapThread/KiDispatchInterrupt: choose a ready thread, unlink it from its ready queue, update per-processor current/next thread ownership, save the required nonvolatile register frame, switch context, restore the resumed frame, lower interrupt level, and account for pending APC delivery. The system-service/exception passages additionally emphasize preserving a complete trap/context frame and validating user-versus-kernel return state before restoring execution.

Those behaviors are design constraints for Koronos, not an implementation claim. The current Koronos scheduler still does not perform a production-grade resumable per-thread context switch; the present keyboard polling fix does not alter scheduler state or pretend otherwise. Before introducing a real keyboard IRQ handler, the same interrupt-frame discipline must be followed: save/restore every clobbered register, acknowledge the interrupt controller, preserve interrupt-enable state, and never return to user mode with a corrupted frame.

The pinned Linux v7.2.2 review supplies complementary TTY behavior references:
- `drivers/tty/pty.c`: PTY pair creation, lock/unlock, resize and peer lifecycle.
- `drivers/tty/n_tty.c`: canonical buffering, line editing, EOF and read behavior.
- `drivers/tty/tty_io.c`: TTY open/read/write/ioctl dispatch.
- `include/linux/tty.h`: TTY object/operation and wait-state ownership.

Koronos currently implements a deliberately smaller console contract: a source-wired COM1 IRQ4 receive path (not yet end-to-end accepted), polled 8042 PS/2 set-1 keyboard input, basic US key translation and a line-oriented ring-3 read(0). It does not yet provide a Linux-equivalent TTY line discipline, IRQ1 handler, wait queues, poll/select, full termios ABI, process groups, foreground job control, or signal delivery. The Linux references define the missing behavioral checklist; they are not represented as already ported.

The source pin remains Linux v7.2.2 commit `52c36105f76e96b638152a42e735f2e7767ed946`. The hosted GUI ISO currently uses Debian's packaged kernel; a reproducible build/install/boot of this pinned kernel remains a separate integration task.
