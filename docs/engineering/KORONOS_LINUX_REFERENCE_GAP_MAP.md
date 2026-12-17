# Native Koronos userspace and handoff reference map

Status: engineering reference / implementation plan, not a claim of completed native desktop functionality.

## Source artifact provenance
The requested original `W2K-ASM.txt` (reported as 27.75 MB) was not present in the accessible attachments at the time this file was prepared. Do not treat this file as a replacement, and do not fabricate its contents or checksum. When supplied, preserve the original byte-for-byte, record SHA-256 and size, check license/provenance, and store via Git LFS if repository policy permits. Keep extracted notes separate from the original.

## Linux reference implementations (study and reimplement; do not copy incompatible licensing)
- Linux scheduler wait/wakeup and PSI wait queues: https://github.com/torvalds/linux/blob/master/kernel/sched/psi.c
- Linux memory ordering and wait queue contracts: https://github.com/torvalds/linux/blob/master/Documentation/memory-barriers.txt
- Linux futex syscall and robust-owner-death behavior: https://github.com/torvalds/linux/blob/master/kernel/futex/syscalls.c
- Linux futex PI design and locking contracts: https://github.com/torvalds/linux/blob/master/Documentation/locking/pi-futex.rst
- systemd service state and lifecycle: https://github.com/systemd/systemd/blob/main/src/core/service.c
- systemd service readiness / Type=notify contract: https://github.com/systemd/systemd/blob/main/man/systemd.service.xml
- wlroots compositor architecture and backend/input/output boundaries: https://github.com/swaywm/wlroots

These are reference points, not code imported into Koronos. Review each upstream license before any code reuse. Linux is GPL-2.0-only; systemd and wlroots have their own licensing terms. Prefer clean-room design notes and independently authored code unless compatible licensing is explicitly established.

## Required native handoff protocol
1. Kernel boot information is copied into kernel-owned memory; validate lengths, alignment, overflow, address ranges, framebuffer format, and module hashes before use.
2. Kernel starts PID 1 with a documented ABI and a bounded startup deadline. PID 1 must acknowledge its actual PID, ABI version, and initialized IPC endpoint; a ring-3 probe print is not production readiness.
3. Services use explicit states `STOPPED -> STARTING -> READY` or `FAILED`, monotonically increasing generation IDs, bounded timeouts, health checks, and supervised restart limits.
4. Readiness is dependency-specific: IPC, display backend, input backend, storage, and network each publish separate readiness. Do not infer compositor readiness from PID 1 readiness.
5. Handoffs use versioned messages, capability-checked handles, ownership transfer rules, and explicit success/failure acknowledgements. Define cancellation, timeout, peer death, duplicate messages, and stale generation behavior.
6. On display or input failure, keep PID 1 alive and return to a working text/serial console. Do not launch the desktop until display and input both acknowledge readiness.
7. No remote peer or service may execute arbitrary code by virtue of discovery or model/data exchange. Require authenticated identity, explicit capability grants, and opt-in data sharing.

## Acceptance gaps to close in all three repositories
- **Synchronization:** wait queues, wakeup races, lost-wakeup tests, memory-ordering rules, interrupt-safe wakeups, timeouts, cancellation, priority inheritance or a documented alternative, robust owner-death handling.
- **Scheduler/context:** preemption and voluntary yield ABI, full register/FPU state policy, SMP startup and per-CPU run queues, lock ordering, interrupt nesting, starvation and priority inversion tests.
- **PID 1/userspace:** real ELF init, CPL3 syscall acknowledgement, stable process identity, IPC endpoint, service supervision, mount/device setup, shutdown/reboot, crash recovery.
- **Display:** retained framebuffer mapping/reservation, supported formats, clipped renderer, font/text pipeline, terminal fallback, damage tracking, output hotplug and failure recovery.
- **Input:** PS/2 and/or virtio-input discovery, scancode/keymap handling, modifiers, event queue overflow behavior, seat/focus routing, QMP injected-input tests.
- **Compositor/session:** native compositor process, window surfaces and buffers, event loop, seat/output protocols, shell/taskbar/window manager, launch policy, readiness protocol, screenshot-based QEMU tests.
- **Installer/recovery:** independent Live/Installer/Recovery PID 1 and service graphs; verify all six BIOS/UEFI target combinations with actual userspace readiness, not a generic ring-3 probe.
- **Cross-platform hosted editions:** Windows/macOS/Linux host adapters must be labeled hosted; they are not native Koronos kernel boots.
- **Mobile maintenance:** retain OEM-authorized unlock and signed firmware verification; never bypass bootloader authorization, Verified Boot, FRP, enrollment, or carrier locks.

## Merge/release policy
Keep all existing acceptance assertions. A source-level grep or successful kernel compile is not runtime proof. Required evidence includes exact commit SHA, clean build, QEMU BIOS and UEFI traces, real CPL3 PID 1 handshake, SMP/preemption tests, QMP input injection, graphical screenshot assertions, forced service-failure fallback, and six target-specific userspace readiness reports. Merge only when repository-required checks pass on the exact PR head and review is complete.


## Refined synchronization and handoff requirements from Linux kernel documentation

The current Linux kernel memory-barrier guide (https://docs.kernel.org/core-api/wrappers/memory-barriers.html) makes an important implementation point: setting a task's sleeping state and testing the event must be ordered, and the waker must publish the event before changing the task to runnable. A naive "check condition, enqueue, sleep" sequence can lose a wakeup. Koronos must implement the equivalent under its own lock/atomic model, not assume x86 ordering is sufficient.

Required Koronos primitive contract:
- Waiter acquires the wait-queue lock, checks the predicate while protected, links itself, publishes its blocked state with the required release ordering, then rechecks the predicate before scheduling.
- Waker publishes payload/state before acquiring the queue lock and marking eligible waiters runnable; the lock/atomic protocol must provide the matching acquire ordering.
- The scheduler transition must be atomic with respect to wakeup: a task may not become permanently blocked after its event has already been published.
- Define interrupt-context wake semantics separately from sleepable operations; IRQ handlers may only use bounded, IRQ-safe wake paths.
- A timeout, signal/cancel, task exit, and queue teardown must remove waiter nodes exactly once and hold task references until wake processing completes.
- SMP tests must force both interleavings (wake-before-enqueue and wake-after-block-publication), plus repeated wake, spurious wake, timeout-vs-wake, cancellation-vs-wake and waiter-exit races.
- Use explicit acquire/release or stronger ordering at the shared event/payload boundary; interrupt masking alone is not a substitute for SMP/device memory barriers.

This section is an implementation specification derived from Linux's documented behavioral contract. It does not assert that Koronos currently implements these primitives. Verify architecture-specific ordering for x86-64 and any future target independently; DMA/device ordering requires the relevant I/O/DMA barrier contract as well.

## Handoff state machine and trace format

Every kernel-to-PID1 and service-to-service handoff should emit structured trace fields: `boot_id`, `target`, `service`, `generation`, `sender_pid`, `receiver_pid`, `abi_version`, `capability_set`, `state`, `deadline_ns`, `ack_status`, and `failure_reason`. Do not log secrets or raw capability tokens.

Legal transition graph: `CREATED -> OFFERED -> ACCEPTED -> READY`; terminal failures are `REJECTED`, `TIMED_OUT`, `PEER_EXITED`, and `CANCELLED`. Reject duplicate or stale generations, unknown ABI versions, unowned handles, and acknowledgements from a PID other than the expected receiver. Readiness is only true after the receiver completes its own initialization and returns a matching acknowledgement. Keep the serial/text console available when graphical services fail.

Reference: Linux memory-barrier and wait/wakeup documentation above; systemd's service readiness contract (https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) is a useful user-space lifecycle comparison. Do not copy Linux/systemd ABI or claim binary compatibility.
