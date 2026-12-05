# Windows 2000 x86 assembly reference mapping for Koronos

## Source reviewed

Library source: `W2K-ASM.txt - Notepad.pdf`. The extracted source includes the Windows NT x86 kernel assembly modules `ctxswap.asm` and `int.asm`, plus processor startup, interrupt, synchronization and VDM routines.

This is an architectural reference only. It is Microsoft-copyrighted source, not a license grant. Do not copy source blocks, tables or macros into Koronos. Implement clean-room equivalents behind Koronos-owned interfaces and review every dependency and license.

## Observed architectural patterns

### Context switching and dispatch

The `ctxswap.asm` material describes the dispatch interrupt and kernel-initiated context switching. The routines coordinate the dispatcher lock, ready/wait lists, thread selection, per-processor state, APC/DPC work, and the idle path. The trap frame is the boundary that preserves machine state across exception/interrupt return and thread changes.

Koronos mapping:
- Keep a single, explicit trap-frame ABI for user/kernel entry and interrupt return.
- Add per-CPU state and an idle thread before enabling SMP scheduling.
- Make the scheduler's ready queues, wait queues, priority/quantum rules and context-switch path real kernel operations, not callback counters.
- Save/restore callee-saved registers, stack pointer, instruction pointer, flags and architecture-required extended state with defined ownership.
- Do not report preemption or SMP until timer/dispatch interrupts can switch between independent runnable contexts on more than one CPU.

### Interrupt entry and exit

The `int.asm` material defines IDT gate attributes, interrupt/trap entry, trap-frame construction, interrupt dispatch, IRQL transitions, ISR synchronization, spurious interrupt handling, and a common interrupt-exit path. The ISR path raises the execution level, acquires the interrupt's synchronization lock, calls the service routine, releases the lock and performs a controlled exit.

Koronos mapping:
- Own the IDT, vector allocation and exception/IRQ frame layout.
- Define interrupt priority/IRQL semantics and a HAL boundary for controller-specific EOI/masking.
- Keep top-half handlers bounded; defer work to a bottom-half/DPC queue.
- Handle spurious, unhandled, nested and storming interrupts explicitly.
- Add fault-injection tests for missing handlers, repeated interrupts, lock contention and return-frame corruption.

### Processor startup and idle

The reviewed startup path initializes per-processor control data and the idle thread, calls kernel initialization with loader/HAL state, then enters the idle loop. Multiprocessor startup uses a barrier so secondary processors do not run arbitrary work before global initialization is complete.

Koronos mapping:
- Bring up the boot CPU first; keep secondary CPUs parked until memory, scheduler, interrupt routing and per-CPU state are ready.
- Use a bounded idle loop with interrupt-aware halt/power policy.
- Make CPU online/offline state observable and reversible.
- Do not expose an N-bit/CPU selector as functional until the architecture and scheduler can safely online/offline supported CPUs.

### Synchronization

The source shows interrupt-level synchronization and spin-lock ordering. These are coupled to processor priority and interrupt semantics, not just generic mutexes.

Koronos mapping:
- Define lock classes, ownership and lock-order rules.
- Prevent blocking operations at interrupt context.
- Test lock contention and interrupt reentrancy.
- Separate scheduler locks from device/driver locks.

## Acceptance sequence

1. Unit-test trap-frame layout and register preservation in a controlled emulator.
2. Boot one CPU, install exception and IRQ gates, and prove timer interrupt entry/exit.
3. Run two independent kernel threads and demonstrate a timer-driven context switch with stack canaries and register checks.
4. Add wait/wake, priority/quantum and idle-thread transitions.
5. Add a second CPU only after per-CPU state, IPI delivery and scheduler handoff are verified.
6. Run stress/fault injection and publish immutable logs and hashes.

## Current release boundary

This mapping is a design/review artifact, not an implementation claim. The current Koronos native scheduler, PID 1, VFS, interrupt controller and production boot handoff still require independent native acceptance. The hosted LinuxKoronos adapter is not evidence of a freestanding kernel.
