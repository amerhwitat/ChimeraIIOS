# Koronos native PTY and ISA/command audit

## What this change implements

This change adds a kernel-resident, bounded PTY byte-stream pair API. Each pair has generation-tagged master/slave handles, per-endpoint owner checks, 4096-byte directional rings, partial reads/writes, peer-close semantics, and terminal window-size metadata. Operations are deliberately nonblocking: an empty live stream returns -EAGAIN. The code does not pretend to provide canonical TTY editing, blocking wait queues, process groups, session leadership, foreground job control, signal delivery, or syscall FD integration.

The host unit test exercises directionality, ownership transfer, buffer-full behavior, window sizing, peer-close behavior, and stale handles. The kernel build includes the same source.

## Current catalogue audit

The checked-in canonical database currently contains 104 architecture rows and 154 instruction forms: 57 CISC, 92 RISC, and 5 project-defined custom forms. Only 14 architecture rows have any instruction forms; 90 are catalog-only. The generated encoding registry contains 154 templates and 54 worked samples. These are catalog figures, not proof of a complete encoder, decoder, interpreter, JIT, or hardware implementation.

The command/ISA coverage manifest declares 853 unique command names and 104 architecture rows. It declares 15 native command-source handlers: `pwd`, `echo`, `ls`, `cp`, `mv`, `touch`, `mkdir`, `rm`, `cat`, `clear`, `whoami`, `hostname`, `date`, `true`, and `false`. Those are source handlers, not 853 built command binaries. The Linux command registry has 111 entries across eight command groups before cross-platform aliases and deduplication.

The report script computes counts from canonical files instead of trusting a stale summary. It fails on an inconsistent declared native-source command count.

## Architecture boundary

- Current bootable Koronos target: x86-64 (CISC).
- RISC-V64: first RISC target to implement and validate; the current kernel Makefile rejects all non-x86_64 ARCH values.
- AArch64 and RISC-V64 configuration symbols are experimental declarations, not built kernels.
- C8192/R8192 are project-defined research profiles; they are not currently a physical CPU backend. The ISA database lists five C8192 forms and zero R8192 forms.

The 104-row ISA database is an inventory. It is not a universal native implementation. Each enabled target needs a versioned profile, complete instruction/extension scope, encoder/decoder, semantic backend, privilege/exception model, ABI, linker/loader support, toolchain, emulator/hardware target and conformance suite. Never mark a target native based only on catalog presence.

## Remaining work, explicitly blocked

1. Integrate PTY handles into per-process file descriptors and syscall read/write/ioctl/poll.
2. Add scheduler wait queues and wakeups so blocking reads consume no CPU; add process-group/session/foreground-job control and signal delivery.
3. Add canonical/raw TTY line discipline, echo, control characters, UTF-8, resize propagation and controlling-terminal ownership.
4. Replace the shell's hosted `popen()` with native spawn/exec, pipes, environment, wait/reap and signals; add a command provider registry that requires actual built artifacts.
5. Port the POSIX shell baseline and run command acceptance against native syscalls.
6. Port and build Alacritty and Rio only after native graphics, input, font, GPU/software-rendering, PTY and runtime contracts exist. Their presence in the terminal registry is not an installed-app claim.
7. Implement and verify x86-64 CISC first, then add a separate RV64GC/RISC-V64 boot target with its own entry, interrupt/trap, page-table, timer, SMP, syscall, ELF ABI and QEMU acceptance.
8. Add sourced, license-reviewed ISA tables and instruction semantics per architecture and extension; build assembler/disassembler/encoder/decoder artifacts per target; run differential conformance against trusted reference implementations.

## Validation

`tests/kernel/run-pty-tests.sh` is run by the Koronos build script. `tools/audit_native_command_isa.py` reports canonical counts and source-backed command claims. Neither tool upgrades runtime certification or the production release manifest.
