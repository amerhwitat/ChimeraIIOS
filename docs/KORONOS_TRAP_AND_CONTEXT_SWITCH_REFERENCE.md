# Koronos trap-frame and context-switch reference notes

Purpose: clean-room architecture guidance for Koronos kernel work, informed by the user's W2K-ASM Notepad PDF and Linux kernel architecture conventions. This document is not a code port and does not authorize copying proprietary Windows implementation.

## System-service entry

The reference material demonstrates a disciplined entry path:

1. Validate the syscall/service number against a bounded service descriptor table.
2. Capture the user return address, user stack/argument pointer, flags and privilege selectors in a defined trap frame.
3. Switch to a trusted per-thread kernel stack before touching kernel-only state.
4. Save general registers and segment/CPU state before dispatch.
5. Copy user arguments into validated kernel-owned storage; do not trust raw user pointers after privilege transition.
6. Dispatch only to a registered service with an explicit argument count and return contract.
7. Restore the previous trap-frame pointer and return through one common exit path.

Koronos should preserve the same invariants while using its own syscall ABI, data structures and vector 0xEE. The reference's INT 2Eh/EAX/EDX calling convention is not Koronos' ABI.

## Context switching

The reference context-switch path highlights these requirements:

- The scheduler must distinguish the currently running thread from the selected next thread.
- Save the outgoing thread's nonvolatile registers and stack pointer before updating the processor's current-thread pointer.
- Publish the next-thread pointer atomically under the scheduler/dispatcher lock.
- Switch address-space state and kernel stack in a defined architecture-specific routine.
- Restore the incoming thread's saved state and return at its previously saved instruction boundary.
- Keep interrupt priority/IRQL and APC delivery invariants explicit; pending APC work is not equivalent to a context switch.
- Preserve debugger-visible saved frame information for non-running threads.

A callback that invokes a function synchronously is not a context switch. A scheduler self-test is not proof of preemption, SMP concurrency or PID 1.

## Required Koronos implementation gates

- Trap-frame layout and privilege-transition tests for each supported CPU mode.
- Invalid syscall number, malformed pointer, bad stack, and argument-count tests.
- Per-thread kernel stack canaries and guard-page checks.
- Real switch-out/switch-in with two independent ring-3 tasks and distinct stacks.
- Timer-driven preemption with interrupt state restored correctly.
- SMP run-queue locking, current/next-thread ownership and cross-CPU wakeup tests.
- Exception/continue tests that restore a validated context and reject privileged selectors.
- Immutable trace evidence showing distinct PIDs, instruction pointers, stack pointers, CPU IDs and overlapping execution intervals.

## Clean-room boundary

Use the PDF as a behavioral/architectural reference only. Do not copy Windows source, names, structure layouts, tables, or instruction sequences. Implement and test Koronos-owned structures and algorithms. Linux v7.2.2 can be consulted for generic kernel design patterns under its own license; Linux implementation code must not be transplanted into a differently licensed Koronos component without an explicit license review.

## Source note

Reference sections reviewed include system-service entry and bounded dispatch, trap-frame restoration through context continuation, and dispatcher context switching with current/next thread bookkeeping and APC/IRQL handling.
