# W2K-ASM reference audit and native-port plan

Source: user-provided `W2K-ASM.txt` (27,751,702 bytes; 921,434 lines; SHA-256 `58bc2023274e8c805e6c8bf55e5a8a30f255718bf64e0f50acbe7a0315abb64c` (recorded in `docs/reference/W2K-ASM.txt.manifest`)). This file is a heterogeneous legacy source collection, not a buildable OS or a complete desktop/userspace implementation. It contains Microsoft/IBM-era code and documentation with architecture-specific assumptions. Treat it as a behavioral/specification reference only. Do not copy source verbatim without a licensing/provenance review.

## Source inventory observed

The opening portion includes:
- Alpha dynamic vtable and tear-off thunk code (`DynLinkFunc`, `CallTornOffMethod`), with hard-coded structure offsets and runtime-patched instruction immediates.
- PowerPC dynamic vtable/tear-off thunks, including TOC/transition-vector assumptions, fixed thunk arrays, mask-based object adjustment, and a comment explicitly noting the table is not truly dynamic or optimized.
- x86 user-mode critical-section entry/leave/try-enter routines, including owner identity, recursion, spin-count path, wait/unwait helpers, and debug accounting.
- x87 emulator arithmetic, tag/special-value handling, opcode dispatch tables, instruction decoding, and exception delivery/context restore.
- Other surfaced modules include interlocked list/sequence operations, event-pair synchronization, fast mutexes, kernel spinlocks, processor/context switching, user-mode callbacks, V86 instruction emulation, interrupt dispatch, processor state save/restore, and system startup.

The file contains explicit `TODO`, `UNDONE`, and `BUGBUG` markers, including: PowerPC thunk arithmetic marked BUGBUG; MASM dispatch-table workaround; unresolved NaN equal-mantissa sign behavior; reserved x87 opcode assumptions; ambiguous FFREE/stack-pop behavior; temporary condition-code preservation hack; unresolved IDT/FP handling; FWAIT test omission; MASM-specific arithmetic workarounds; APIC/cache-ordering questions; and placeholder/unimplemented areas. These markers must be triaged individually against actual call sites and architecture manuals, not mechanically translated.

## Native implementation requirements (all three OSes)

1. **ABI-safe interface dispatch**: replace code patching and fixed thunk slots with typed interface descriptors and immutable dispatch tables. Validate method index, object/interface lifetime, pointer bounds, and reference ownership. Preserve the correct `this` adjustment semantics. No executable-memory patching is required for the initial implementation.
2. **Synchronization**: define distinct sleepable mutex, recursive user mutex (only if API compatibility requires it), spinlock, rwlock, event, semaphore, and futex-like wait/wake contracts. Use atomics with acquire/release semantics, explicit wait queues, owner validation, cancellation/timeout rules, and robust owner-death handling where process-shared locks are supported. Never spin in a context that can sleep or where the owner cannot run.
3. **Scheduler/context handoff**: document and test the state machine from runnable -> running -> blocked -> woken -> runnable, run-queue ownership, CPU migration, preemption/interrupt state, address-space switch, TLS/TEB equivalent, FPU/SIMD state, stack, and return-to-user frame. A wakeup is not proof that a task owns a lock; the waiter must recheck the predicate under the synchronization protocol.
4. **PID 1/userspace handshake**: kernel publishes a versioned boot contract and stable init task identity; init acknowledges syscall ABI, rootfs mount, device manager, IPC, and service-manager readiness independently. Each phase has a timeout, diagnostic reason, and fail-closed recovery. Never equate “process created” with “userspace ready.”
5. **Exceptions/FPU**: define architecture-neutral exception records and context structures, precise faulting instruction address, signal/exception mapping, lazy/eager FPU policy, state ownership on context switch, and safe user-context return. Prefer hardware FP; if emulation is needed, use a separately tested implementation with complete instruction coverage and IEEE edge-case tests.
6. **Desktop/userspace**: build on stable kernel primitives rather than importing Windows-era GUI assumptions. Define compositor/display protocol, input event ABI, window lifecycle, IPC, service supervision, crash restart, logging, font shaping/RTL, accessibility, and session readiness. The ASM attachment itself does not contain a complete compositor, desktop shell, modern GPU/display stack, or application suite.

## Known porting hazards from the source

- Fixed offsets (`offsetof_pvObject`, `offsetof_apfn`, `offsetof_Mask`) must never be copied into new structures without compile-time layout assertions.
- Alpha and PowerPC snippets use different calling conventions/registers and cannot be shared with x86_64/AArch64/RISC-V.
- PowerPC TOC/transition-vector assumptions and thunk descriptors are ABI-specific.
- x86 code relies on TEB/PCR segment registers, MASM macros, NT trap frames, and 32-bit stack layout.
- Legacy x87 emulator dispatch tables include reserved/undefined forms and unresolved edge cases; passing only common arithmetic tests is insufficient.
- LockCount encodings and owner/recursion bookkeeping are coupled to a particular Windows critical-section ABI. Do not expose them as a generic kernel lock representation.
- Interrupt-level/IRQL assumptions, preemption disabling, cache/TLB flushes, and APIC details must be re-derived for each target architecture.

## Linux open-source behavioral references

Use upstream Linux as a design and testing reference, not as code to transplant blindly:
- Mutex fast/slow paths, owner tracking, wait queues, adaptive spinning, wakeup/handoff: https://github.com/torvalds/linux/blob/master/kernel/locking/mutex.c
- Mutex design and sleepable-lock constraints: https://kernel.org/doc/html/latest/locking/mutex-design.html
- Robust futex owner-death behavior and recovery contract: https://github.com/torvalds/linux/blob/master/Documentation/locking/robust-futexes.rst
- Atomic operations and memory-ordering APIs: https://docs.kernel.org/core-api/wrappers/atomic_t.html
- Scheduler and task-state contracts: https://docs.kernel.org/scheduler/
- x86 FPU state management reference: https://github.com/torvalds/linux/tree/master/arch/x86/kernel/fpu

## Required acceptance matrix

Run on the exact candidate commit for each OS and target architecture:
- Lock tests: uncontended/contended, recursion policy, try-lock, owner death, timeout, cancellation, priority inversion, waiter fairness, SMP stress, lockdep/deadlock diagnostics.
- Dispatch tests: method-index bounds, interface identity, object lifetime/refcounts, adjusted-this correctness, concurrent registration/unregistration, malformed descriptor rejection.
- Scheduler tests: preemption at each handoff boundary, wake-before-sleep, lost-wakeup stress, CPU migration, AP online/offline, nested interrupts, FPU/SIMD preservation, address-space/TLS switch.
- Exception tests: all supported fault classes, nested faults, user/kernel boundary, context modification and return, x87 special values and rounding modes if emulation exists.
- Boot/userspace tests: BIOS and UEFI where supported; kernel-to-init syscall handshake; init identity; rootfs; device manager; service manager; compositor; input injection; recovery; shutdown/reboot. Capture serial logs and assert readiness markers rather than relying on screenshots alone.
- Desktop tests: display hotplug/modesetting, input devices, window lifecycle, focus/grab, compositor restart, service crash recovery, font shaping/RTL, clipboard/IPC, accessibility, and multi-session isolation.

## Repo-specific implementation tracking

This audit is a shared reference baseline only. It does not claim that any of the above is already implemented or that a full desktop/userspace is complete. For each repository, map every requirement to source paths, owners, tests, and CI gates. Keep failed acceptance tests visible; do not weaken assertions to make CI green. Merge only after exact-head builds and all mandatory gates pass.

## Original attachment preservation

The original upload is 27,751,702 bytes. This Markdown audit is not a replacement for the original source. Preserve the original file as a versioned Git LFS artifact or release asset after checking repository LFS policy, storage quota, licensing/provenance, and checksum. Do not silently substitute this audit for the source attachment.


## Repository availability clarification

The original attachment is not checked into this repository. The SHA-256/size/line-count manifest records the user-provided artifact, and this audit records observations from the previously surfaced excerpts; it is not a substitute for re-opening and tracing the complete original bytes. No W2K-ASM source has been copied into this repository, and no routine is claimed as a direct port. See `docs/engineering/CROSS_OS_W2K_LINUX_IMPLEMENTATION_GAP_AUDIT_2026-12-18.md` for the current source-to-code gap matrix and Linux reference paths.
