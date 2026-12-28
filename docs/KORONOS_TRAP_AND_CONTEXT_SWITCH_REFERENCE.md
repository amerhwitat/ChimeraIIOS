# W2K dispatcher and context-switch reference map

This is a clean-room behavioral map from the user's W2K-ASM reference material to Koronos-owned interfaces. It is not a source-code transplant. Do not copy Windows structure layouts, symbols, proprietary instruction sequences, or ABI assumptions.

## Reference routines and observable invariants

| Reference routine | Behavior to preserve | Koronos-side area | Current limitation |
|---|---|---|---|
| `KiUnlockDispatcherDatabase` | Release dispatcher synchronization; inspect selected next thread; defer dispatch when IRQL/DPC state requires it; save nonvolatile state before an immediate switch | `kernel/core/scheduler.cpp`, `kernel/arch/x86_64/interrupts.asm` | Current scheduler's callback runner is not a complete dispatcher database or IRQL implementation |
| `KiSwapThread` | Select a runnable thread, unlink it from ready state, publish current/next ownership, switch saved context, deliver pending APC work on the correct return path | `kernel/core/scheduler.cpp`, `kernel/arch/x86_64/context_switch.asm` | Per-CPU run queues, AP startup and real cross-CPU ownership are not accepted |
| `KiDispatchInterrupt` | Drain deferred procedure calls at dispatch level, then reschedule if a different thread is ready | `kernel/core/dpc.cpp`, `kernel/core/interrupt.cpp` | Per-CPU DPC queues now exist; interrupt-to-DPC dispatch and IRQL discipline still need native integration |
| `SwapContext` | Save the outgoing architecture context and restore the incoming thread's context/stack at a defined boundary | `kernel/arch/x86_64/context_switch.asm`, `include/chimera/arch_context.hpp` | Existing assembly has preemption/trampoline paths but is not proof of complete process isolation, FPU ownership, or SMP correctness |
| APC delivery path | Do not conflate APC delivery with a context switch; preserve the correct prior interrupt level and pending state | `kernel/core/apc.cpp`, scheduler/interrupt exit paths | Per-thread APC/IRQL exit integration requires target-level tests |

## Changes in this revision

- Deferred procedure calls now have explicit per-CPU queues with bounded capacity.
- `chimera_dpc_init_cpus` declares the online CPU count for the DPC subsystem.
- `chimera_dpc_queue_on_cpu`, `chimera_dpc_run_on_cpu`, `chimera_dpc_pending_on_cpu`, and `chimera_dpc_cancel_on_cpu` operate on a specified online CPU.
- Legacy DPC entry points remain CPU-0 wrappers for source compatibility.
- DPC identifiers are globally unique across the configured CPU queues.
- The kernel synchronization test checks that draining CPU 0 cannot execute CPU 1's queued DPC, that CPU 1 cancellation works, and that offline CPU IDs are rejected.

The queue implementation uses a shared lock around queue metadata. This provides logical per-CPU queue isolation, not lock-free execution or independent per-CPU locking. It must not be described as a fully scalable SMP DPC implementation.

## Required next acceptance gates

1. Add a per-CPU processor control block and online/offline state tied to AP startup.
2. Add per-CPU IRQL raise/lower and interrupt-mask save/restore semantics.
3. Route hardware ISR deferral into the owning CPU's DPC queue and drain it only at the defined dispatch level.
4. Add DPC reentrancy, cancellation-race, queue-exhaustion, CPU-offline and concurrent producer/consumer tests.
5. Add preemption tests with two independent ring-3 tasks, distinct kernel stacks, address spaces, timer IRQs and immutable PID/RIP/RSP/CPU traces.
6. Add FPU/SSE/XSAVE ownership and migration tests before claiming full context preservation.
7. Prove AP startup and simultaneous execution on more than one physical/logical CPU.

## Clean-room and architecture boundaries

The W2K material includes architecture-specific x86 dispatcher and context-switch assembly. Koronos uses its own x86-64 trap frame, vector and syscall ABI. In particular, the Windows INT 2Eh convention and its register/stack layout must not be substituted for Koronos' configured syscall vector. The reference informs behavioral invariants; all Koronos structures and code remain independently designed.

## Evidence boundary

Host-compiled scheduler/DPC tests are unit tests. QEMU boot traces are emulator evidence. Neither alone proves VMware or physical-hardware SMP, native GPU acceleration, or a production desktop session. Keep each claim tied to its own test and artifact digest.
