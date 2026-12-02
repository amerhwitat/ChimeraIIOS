# W2K Assembly and Linux Kernel Reference Port Map

## Scope and provenance

This document records a clean-room engineering map from the user-supplied **W2K-ASM.txt - Notepad.pdf** and public Linux kernel interfaces. It is not a source-code import. Do not copy Microsoft proprietary implementation text or binary code into this repository; implement independently specified behavior and keep source/license provenance for every imported component.

## What the supplied PDF actually contains

- Pages 256–261 contain a 32-bit x86 Windows NT/2000 `SwapContext` routine and surrounding dispatcher call sites.
- The routine's documented responsibilities include changing the running thread, preserving the exception-list state, coordinating dispatcher/context-swap locks, rejecting a switch from an active DPC, accounting for thread time, handling lazy NPX/FPU state, changing kernel stacks, updating TSS ESP0 and per-thread TEB state, switching CR3 when the process changes, synchronizing TSS CR3 and I/O-map state, switching LDT state, updating context-switch counters, and handling pending APC delivery.
- Page 2506 contains a *conversion estimate*, not Notepad implementation source: Notepad is listed as 7 C files + 1 ASM file, 2,069 LOC, low difficulty, estimated at 1.0 man-week. Searches of the PDF for `notepad.c` and `notepad.asm` found no source files. Therefore this PDF alone cannot be used to compile the missing Notepad program.
- The PDF also contains assorted keyboard layout tables, Unicode mappings, console notes, driver inventories and unrelated Windows NT source excerpts. It is a mixed reference collection, not a complete buildable Windows 2000 source tree.

## Linux architectural references

Use these public interfaces as design references, not as a drop-in ABI:

- x86 context switching: `arch/x86/include/asm/switch_to.h` and `arch/x86/entry/entry_64.S`; save/restore callee-saved registers and task stack state, then complete architecture-specific thread switching.
- Scheduler architecture contract: runqueue locking and switch ordering must be explicit, especially when wakeups or SMP are involved.
- DRM/KMS: device allocation, probe, resource initialization, registration, framebuffer/memory management, vblank, fences, DMA and reverse-order teardown must have explicit lifetime rules.
- NAPI: interrupts schedule bounded polling work; the driver poll routine processes Rx/Tx queues and completes or reschedules polling.
- ALSA: sound-card/device registration and teardown must be explicit; do not report a device usable before hardware initialization succeeds.

Reference URLs:
- https://docs.kernel.org/7.2/scheduler/sched-arch.html
- https://docs.kernel.org/7.2/gpu/drm-internals.html
- https://docs.kernel.org/networking/napi.html
- https://docs.kernel.org/sound/kernel-api/alsa-driver-api.html
- https://github.com/torvalds/linux/blob/master/arch/x86/include/asm/switch_to.h
- https://github.com/torvalds/linux/blob/master/arch/x86/entry/entry_64.S

## Current Koronos implementation boundary

The existing x86-64 preemption prototype saves/restores a kernel task's GPR frame, RSP and IRETQ return frame, uses independent guarded task stacks, and tests PIT-driven interleaving under a single QEMU CPU. This is useful kernel-task evidence only.

It is **not** a production process context switch. It does not yet establish independent user address spaces, CR3/PCID isolation, TSS/RSP0 per process, I/O permission bitmap policy, LDT compatibility, FPU/XSAVE ownership across SMP migration, per-CPU runqueues, DPC/APC equivalents, thread teardown/reaping, or a production process scheduler.

The existing callback scheduler remains a separate cooperative mechanism. Do not count callback execution or one-CPU selftests as SMP or userspace acceptance.

## Clean-room implementation and acceptance sequence

1. Define a versioned architecture-neutral thread/process context and ownership rules.
2. Complete x86-64 context switch assembly with callee-saved state, interrupt/exception frame, stack alignment, per-CPU current-thread pointer and safe first-run trampoline.
3. Add per-thread kernel stacks and per-process address-space roots; switch CR3/PCID only under the address-space lifetime lock.
4. Add per-CPU TSS/RSP0 setup, syscall/interrupt entry stacks and explicit I/O permission policy.
5. Add FPU/XSAVE state ownership, migration rules and lazy/eager save policy with SMP-safe locking.
6. Add per-CPU runqueues, wakeup/preemption ordering, timer tick, reschedule IPI and idle-thread semantics.
7. Add process-owned fork/exec/wait/exit, PID 1 supervision, zombie reaping and address-space destruction.
8. Add negative tests for DPC/interrupt-context misuse, lock ordering, stale address-space references, stack guards, FPU migration and simultaneous AP startup.
9. Keep each release gate blocked until the relevant hardware/QEMU evidence is captured and reproducible.

## Status vocabulary

- **Implemented prototype**: code exists and its limited test passes.
- **Contract tested**: an ABI or state-transition contract is tested without claiming hardware/runtime completion.
- **Production accepted**: end-to-end target boot, nonzero PID 1, real CPL3 syscalls, process isolation, storage persistence, SMP and desktop readiness are demonstrated. No current prototype should be promoted to this status by documentation alone.
