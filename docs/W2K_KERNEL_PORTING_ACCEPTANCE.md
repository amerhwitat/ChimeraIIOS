# W2K-ASM-derived kernel acceptance contract

Status: design and test contract only. This document does not claim that the listed kernel features are implemented or VM-accepted.

## Source handling

The user supplied a 27.75 MB, 921,435-line W2K-ASM text corpus. It contains Microsoft-authored Windows kernel and runtime source. The full corpus is retained as the supplied reference input, not copied into this public repository. This avoids republishing a large proprietary source dump. The port below records behavioral contracts in original wording; it does not transplant Windows structures, symbols, assembly, or implementation text.

## Reference patterns extracted from W2K-ASM

- Per-processor DPC retirement: the reference uses a processor-local DPC list and lock, detaches work before invoking callbacks, and keeps interrupt-disabled/lock-held entry and exit invariants explicit.
- Interrupt dispatch: chained handlers are invoked under the interrupt object's synchronization IRQL and service lock; the dispatcher tracks whether an interrupt was claimed and performs the platform interrupt completion path.
- Floating-point ownership: the reference tracks the processor's resident FP owner and thread state, saves state before switching ownership, and prevents a thread's state from being silently overwritten.
- Critical sections and spin locks: ownership, recursion, waiter state, and atomic lock transitions are distinct from interrupt-priority management.
- Assembly thunks: dynamic thunks encode method identity and adapt the receiver pointer before dispatch. The source contains architecture-specific register/TOC assumptions; those are not portable ABI definitions.

## Required implementation contracts

### IRQL and interrupt masking

1. Define a per-CPU current-IRQL value and a platform priority-to-mask mapping. Never use a single global IRQL on SMP.
2. raise_irql(new) returns the prior level, rejects lowering through the raise path, and applies the architecture interrupt mask before publishing the new level.
3. lower_irql(old) validates monotonicity and restores the prior interrupt mask in a defined order.
4. ISR entry records vector, interrupted context, old priority, and acknowledgement state. The top half acknowledges/masks the source according to the controller contract, does bounded work, and returns handled/not-handled.
5. Deferred work is queued to the owning CPU (or explicitly targeted CPU); callbacks run only at the documented dispatch level, never at device DIRQL.
6. DPC cancellation/removal must be serialized with dequeue and dispatch. A successful cancel means the callback cannot subsequently begin; a callback already running cannot be reported as cancelled.
7. Teardown masks the source, synchronizes against in-flight ISR/DPC work, drains/cancels queued work, then releases handler and device storage.

### FP/SIMD context

1. Detect FPU, FXSR, XSAVE, and each enabled xstate component per CPU; validate that online CPUs support the system-wide enabled feature set.
2. If XSAVE is used, derive the save-area size and enabled-feature mask from CPUID leaf 0xD and XCR0; do not hard-code a modern XSAVE size. Validate alignment and buffer bounds.
3. Keep a per-thread owned state image and per-CPU resident-owner pointer. Migration must save on the source CPU before restore on the destination CPU.
4. Select FXSAVE/FXRSTOR only when FXSR is available; select XSAVE/XRSTOR only after OSXSAVE and XCR0 are configured; preserve a safe legacy/no-FPU fallback or reject unsupported CPUs explicitly.
5. Kernel FP use must have an explicit begin/end critical section that prevents preemption and unsafe interrupt use, and restores the interrupted task's ownership state.
6. Test x87, MXCSR, XMM, enabled extended components, first-use trap/lazy ownership if used, migration, nested kernel use rejection, and feature-mask mismatch.

### ABI and thunk boundaries

Each architecture must have a separate ABI document and test binary. Define argument registers/stack slots, return registers, caller/callee-saved registers, stack alignment, red-zone policy, unwind metadata, error/exception propagation, and symbol decoration. A thunk may adapt only an explicitly versioned interface. Test register sentinels, stack canaries/alignment, nested calls, variadic calls where supported, and cross-ABI rejection. Never reuse Alpha, PowerPC, x86, or x86-64 thunk instruction sequences as if they shared a convention.

## Required automated tests

- IRQL: valid raise/lower nesting, invalid transitions, interrupt-mask restoration, per-CPU isolation, and preemption/interrupt interleavings.
- ISR: spurious interrupt, claimed/unclaimed shared source, acknowledgement exactly once, handler removal while firing, and lock contention.
- DPC: FIFO/order contract, enqueue during dispatch, cancel-before-run, cancel-race-with-dispatch, self-requeue, CPU targeting, shutdown drain, and SMP stress.
- FP: CPUID feature matrix, computed XSAVE size, alignment/overflow rejection, x87/MXCSR/XMM round trips, extended state round trips, task migration, and simultaneous CPU ownership.
- ABI: per-architecture register/stack tests and negative tests for mismatched conventions.
- Evidence: every test report records source commit, build ID, binary/ISO SHA-256, CPU model/features, hypervisor/version/configuration, test seed, and raw serial/input trace.

## VM and graphical acceptance

A passing compile or QEMU boot smoke test is not display acceptance. Each required VM case must record immutable ISO and commit hashes, hypervisor configuration, PCI inventory, IRQ routing, NIC packet capture with TX/RX counters, display mode-set and framebuffer-present result, disk write/readback hash, boot log, and input trace. Bochs and VMware must be tested separately. Capture a screenshot only from the actual guest framebuffer and bind it to the same run manifest; never synthesize a screenshot or infer present success from framebuffer allocation.

## Linux reference implementation points

Use Linux as a behavior reference, not as an ABI to copy:
- x86 FP save/restore and task ownership: arch/x86/kernel/fpu/core.c
- XSAVE feature enumeration, XCR0, xstate sizing and validation: arch/x86/kernel/fpu/xstate.c
- IRQ core and descriptor flow: kernel/irq/
- softirq and tasklet/deferred execution: kernel/softirq.c
- architecture entry/exit and calling convention: the relevant arch/<arch>/entry/ and toolchain ABI documents.

Upstream sources: https://github.com/torvalds/linux/tree/master/arch/x86/kernel/fpu ; https://github.com/torvalds/linux/tree/master/kernel/irq ; https://github.com/torvalds/linux/blob/master/kernel/softirq.c

## Gate rule

Do not mark a subsystem accepted from source inspection, static tests, a readiness probe, or an artifact upload alone. The six-case device matrix and three hash-bound graphical captures remain external evidence gates until produced by real VM runs.
