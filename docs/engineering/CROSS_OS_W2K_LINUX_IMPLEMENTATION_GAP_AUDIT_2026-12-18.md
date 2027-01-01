# Cross-OS W2K-ASM and Linux source audit — 2026-12-18

## Scope and evidence

The three repositories in this OS tree are:

- **ChimeraIIOS** — authoritative freestanding Koronos kernel, native boot, Live, Recovery and Installer sources.
- **OctavianOS** — distribution/ISO integration and a vendored snapshot of Chimera/Koronos; it is not an independent kernel implementation.
- **LinuxKoronos** — Linux-hosted Koronos process/runtime adapter. Linux remains its kernel and supplies scheduling, VM, VFS, networking and device drivers.

This audit reads the repository source at the reviewed refs and the W2K-ASM source inventory already present in the repositories. It does not claim that every byte of the original 27,751,702-byte, 921,434-line user attachment was re-opened during this pass. The manifest records SHA-256 `58bc2023274e8c805e6c8bf55e5a8a30f255718bf64e0f50acbe7a0315abb64c`; the original attachment is not checked into any of the three repositories. Provenance/licensing review is still required. No Microsoft/IBM assembly text is copied by this audit.

## Executive findings

1. **W2K-ASM is not a complete OS implementation or a complete desktop/application source tree.** The inspected inventory describes legacy synchronization, interrupt/dispatch, context switching, x87 emulation, exception state, callbacks and Alpha/PowerPC thunk routines. It does not provide a complete modern compositor, GPU stack, USB/network/storage driver set, or installer.
2. **Linux has maintained reference implementations for many relevant mechanisms.** Those are behavioral and architecture references, not source files that can be dropped into Koronos: Linux uses its own task, memory, IRQ, DMA, locking, VFS and driver ABIs.
3. **Chimera contains prototypes and some real foundations, but several APIs are not production scheduler or driver implementations.** In particular, the cooperative callback scheduler is not a process context-switching scheduler; its parallel-run API explicitly returns zero. The separate x86 preemptive scheduler is a bounded self-test, not a general SMP scheduler.
4. **Octavian's kernel is vendored from Chimera.** The root `kernel/` directory delegates to the vendor tree. Fixes to native kernel behavior must be made in Chimera and then synced with an exact source commit and matching tests.
5. **LinuxKoronos must remain honest about its hosted boundary.** Implementing a second scheduler, PCI stack or VFS inside this Linux process would duplicate and conflict with the host kernel. Native kernel work belongs upstream in Chimera.

## Source availability and clean-room policy

| Reference | Availability in this tree | Safe use |
|---|---|---|
| W2K-ASM attachment | Manifest and audit only; original bytes not committed | Behavioral inventory, after source/provenance review; do not copy source/macros/tables |
| W2K critical-section, interlocked, event, spinlock and dispatcher examples | Described in the source inventory; no verified line-level routine ledger in the repositories | Derive API contracts and tests; do not reuse Windows LockCount, IRQL or structure layouts |
| W2K x87 emulator and exception paths | Described in the source inventory; no complete executable corpus or oracle checked in | Define instruction coverage and IEEE/architectural tests before any emulator work |
| W2K Alpha/PowerPC dynamic thunks | Described in the source inventory; ABI-specific | Replace with typed immutable dispatch tables; do not transplant register sequences or patched immediates |
| Linux mutex/futex | Upstream source available: `kernel/locking/mutex.c`, `kernel/futex/core.c` | Study fast/slow paths, waiter state, owner/lifetime rules and lost-wakeup barriers |
| Linux scheduler/context switch | Upstream source available: `kernel/sched/core.c`, architecture `switch_to` implementation | Study per-CPU run queues, wakeup, migration, address-space and register-state handoff |
| Linux IRQ handling | Upstream source available: `kernel/irq/handle.c` and architecture IRQ entry code | Study controller-independent dispatch, hardirq/threaded IRQ split and spurious handling |
| Linux x86 FPU | Upstream source available: `arch/x86/kernel/fpu/core.c` and related xstate code | Study ownership, eager/lazy policy, XSAVE state sizing and task switch integration |
| Linux PCI | Upstream source/docs available: PCI core and driver API | Follow enable → request BAR/resources → DMA mask/map → IRQ → protocol init; unwind on failure |
| Linux xHCI / NVMe / virtio | Upstream source available: `drivers/usb/host/xhci.c`, `drivers/nvme/host/`, `drivers/virtio/` | Implement protocol behind native HAL; do not import Linux kernel types or helpers |

Linux references:
- PCI driver lifecycle and resource/DMA/IRQ requirements: https://www.kernel.org/doc/html/latest/PCI/pci.html
- Mutex fast/slow path and owner/waiter rules: https://github.com/torvalds/linux/blob/master/kernel/locking/mutex.c
- Futex wait/wake ordering and robust owner recovery: https://github.com/torvalds/linux/blob/master/kernel/futex/core.c
- Scheduler and real context-switch integration: https://github.com/torvalds/linux/blob/master/kernel/sched/core.c
- Generic IRQ dispatch and threaded IRQ wakeup: https://github.com/torvalds/linux/blob/master/kernel/irq/handle.c
- x86 FPU/XSTATE management: https://github.com/torvalds/linux/blob/master/arch/x86/kernel/fpu/core.c
- xHCI host controller: https://github.com/torvalds/linux/blob/master/drivers/usb/host/xhci.c
- NVMe host PCI driver: https://github.com/torvalds/linux/tree/master/drivers/nvme/host
- Virtio transport/device separation: https://docs.kernel.org/driver-api/virtio/virtio.html

## Audited code gaps

### 1. Synchronization and dispatcher primitives

**Present in Chimera:** `kernel/core/sync.cpp` and `kernel/include/chimera/sync.h` provide events, recursive owner-tracked mutexes, semaphores, a fixed 32-waiter array and timer-driven wakeups. The implementation uses one global spin loop for all wait objects. The current scheduler callback model returns from `chimera_thread_block()`; it does not suspend and resume an arbitrary call stack. Therefore `CHIMERA_WAIT_BLOCKED` is a registration/status result, not proof of a production blocking wait with a preserved continuation. There is no demonstrated IRQ-save lock protocol around the global lock, robust owner-death recovery, priority inheritance, or general process-shared futex ABI. Waiter lifetime and timeout/wakeup races need stress tests under real preemption.

**Further implementation:** split raw IRQ-safe spinlocks from sleepable mutexes; define lock context restrictions; add wait queues with predicate recheck under a documented memory-ordering protocol; implement lost-wakeup-safe enqueue/sleep/wake; define cancellation, timeout, destruction and owner-death semantics; add lockdep-style ownership/order diagnostics. Do not call a sleeping lock from hard IRQ context.

**Linux reference available:** mutex and futex implementations above. W2K inventory has corresponding critical-section, fast-mutex, spinlock, event-pair and interlocked examples, but Windows lock encodings are not portable.

### 2. Scheduler, context switch, SMP and FPU state

**Present in Chimera:** `kernel/core/scheduler.cpp` is a cooperative callback dispatcher with fixed task slots. `chimera_sched_run_parallel()` explicitly returns zero; AP startup and independent per-CPU workers are not implemented there. `kernel/core/preemptive_sched.cpp` contains a bounded x86_64 timer-preemption/context-switch self-test with four test tasks and fixed stacks. It is not a general process scheduler, has no demonstrated CPU hotplug/migration or per-CPU runqueue implementation, and is not equivalent to Linux scheduling. Process code validates/adopts ELF metadata and tracks lifecycle states, but admission is not proof of mapped, scheduled and executed user processes. No general task-owned FPU/XSTATE save/restore path was identified in the audited kernel files.

**Further implementation:** one production task/thread model; real per-CPU run queues; scheduler lock and IRQ/preemption rules; stack/context ownership; wakeup and migration; AP bring-up and IPI reschedule; idle task; address-space switch; TLS; syscall return frame; XSAVE/FXSAVE feature sizing and per-task state; kill/reap/wait semantics; scheduler stress tests on 1, 2 and many vCPUs. Keep the existing preemptive self-test as a test, not as the production scheduler claim.

**Linux reference available:** `kernel/sched/core.c`, architecture `switch_to`, and `arch/x86/kernel/fpu/core.c`. W2K inventory describes context switching, processor-state save/restore and dispatcher handoff, but not a portable implementation.

### 3. Interrupts, DPC/APC and callbacks

**Present in Chimera:** x86_64 IDT setup, vector counters, syscall-gate checks, a serial IRQ input path, and APC/DPC queue interfaces exist. The audited dispatch path is not a complete controller-independent IRQ subsystem with PCI MSI/MSI-X routing, shared IRQ registration, threaded handlers, device masking/acknowledgement lifecycle, affinity and deferred-work guarantees.

**Further implementation:** controller abstraction (PIC fallback, IOAPIC, x2APIC), IRQ registration/lifetime, MSI/MSI-X, EOI and spurious handling, interrupt affinity, bounded hardirq, threaded/deferred work queue, cancellation and shutdown barriers. Define callback context and reentrancy rules. Do not perform allocation, disk I/O, arbitrary logging or sleeping in hard IRQ context.

**Linux reference available:** `kernel/irq/handle.c`, generic IRQ docs, softirq and workqueue code. W2K inventory describes interrupt-object dispatch, chained dispatch, APC/DPC-like mechanisms and event pairs.

### 4. ABI-safe interface dispatch and object lifetime

**Present:** object/process/service abstractions exist, but no verified general W2K-compatible tear-off/thunk layer was found. The legacy source's Alpha and PowerPC snippets depend on different calling conventions, TOC/transition-vector rules, fixed structure offsets and writable instruction patching.

**Further implementation:** typed interface descriptors, immutable vtables, explicit interface/object lifetime and reference ownership, method-index bounds checks, safe `this` adjustment, versioned ABI, and architecture-neutral tests. Avoid writable executable memory and do not claim COM/Windows binary compatibility.

**Linux reference availability:** Linux has object/interface patterns (file operations, device ops, bus ops), but no direct generic equivalent of Windows tear-off thunks. This is a native Koronos design task, not a code-copy task.

### 5. Device and storage foundation

**Present:** PCI/device inventory and a DMA manager abstraction/test exist. The driver registry correctly requires an actual probe callback before binding. Generic PCI descriptors and the listed virtio descriptors are metadata-only; they do not initialize hardware. A limited VGA framebuffer fallback is not DRM/KMS or acceleration. Native E1000-family/legacy virtio-net code exists in separate work, but the complete NIC set is not qualified.

**Further implementation:** PCI config-space enumeration and capability walking; BAR allocation/validation and bridge windows; DMA mask/coherent allocation, IOMMU mapping and cache coherency; interrupt routing; USB xHCI rings/contexts/ports; USB HID; production block queue and flush semantics; AHCI/NVMe; GPT/MBR; ESP/FAT read-only discovery; VFS/mount; filesystem journal and crash recovery; virtio block/net/gpu; HDA audio; Wi-Fi firmware/802.11 stack; Bluetooth; display modesetting/compositor. Unknown or proprietary devices without public specifications must remain inventoried and unbound.

**Linux reference available:** PCI driver lifecycle docs, `drivers/usb/host/xhci.c`, `drivers/nvme/host/`, `drivers/ata/ahci.c`, `drivers/virtio/`, `drivers/gpu/drm/`, `sound/pci/hda/`, `drivers/net/wireless/`. The Linux code can be studied; its GPL licensing and internal ABI prevent blind transplantation.

### 6. Boot, installed OS discovery, installer and recovery

**Present:** GRUB/Multiboot2 routing, UEFI firmware-entry listing/chain-load work, boot target manifests, and an installer/recovery target skeleton exist. The UEFI menu only reads firmware `BootOrder/Boot####`; it does not discover arbitrary OS installations that have no firmware entry or legacy BIOS installations. The registration helper expects the EFI loader already on the ESP. The native installer is not a production partition/copy/filesystem/bootloader transaction. Recovery is diagnostic-only, not a general filesystem repair or rollback environment.

**Further implementation:** read-only GPT/MBR/ESP and filesystem discovery; OS signature and loader identification with confidence/provenance; safe chainload adapters; installer plan review; explicit destructive confirmation; partition and filesystem creation; verified payload copy; bootloader installation; append-only boot-order update and backup; power-loss journal/rollback; installed-root boot validation; Recovery mount/repair/rollback/boot-control with read-only default. Preserve all pre-existing boot entries.

### 7. Native Live desktop and applications

**Present:** native Live/Recovery can start ring-3 diagnostic/text consoles, and Octavian includes desktop payloads and session routing contracts. This does not demonstrate a freestanding native compositor, window manager, accelerated GPU stack, audio stack, application framework or fully running application suite. Octavian's own boot audit documents that userspace init readiness and target runtime acceptance remain gates.

**Further implementation:** production process execution and supervision; IPC; VFS; device manager; input event ABI; framebuffer/DRM/KMS provider; compositor and window lifecycle; fonts/text shaping/RTL/accessibility; audio; network configuration; package manager; app sandbox/permissions; crash recovery; service manager; explicit Live and installed-session readiness markers. Linux-hosted GUI packages in LinuxKoronos are not evidence of native desktop support.

### 8. x87 emulation and legacy execution

**Present:** hardware CPU feature detection exists. The audit did not find a complete native x87 emulator with validated architectural state/exception behavior. Most supported x86_64 CPUs provide hardware x87/SSE; a software emulator is a separate compatibility requirement.

**Further implementation:** only if the product explicitly requires emulation: define exact opcode subset, 80-bit extended precision, tag/status/control words, rounding, denormals, NaN/signalling NaNs, exceptions, FWAIT and context save/restore. Differential-test against a licensed independent oracle. Do not port unresolved TODO/BUGBUG behavior from the legacy listing as if it were correct.

**Linux reference availability:** Linux x86 FPU management is available, but this is hardware FPU context management, not a complete drop-in x87 software emulator.

## Repository-by-repository responsibility

| Repository | Correct scope | Must not claim |
|---|---|---|
| ChimeraIIOS | Implement the freestanding kernel/HAL, native scheduler, IRQ, storage, filesystem, installer, recovery, desktop and drivers | That inventory descriptors, boot menu labels, ELF admission, or a scheduler self-test are full implementations |
| OctavianOS | Sync exact Chimera source revisions; integrate ISO/GRUB payloads, apps, installer UX and target acceptance | That vendoring or a successful ISO build independently implements or validates kernel behavior |
| LinuxKoronos | Improve Linux-hosted CLI/GUI, package, integration and Linux-driver discovery; use Linux APIs safely | That it is a bare-metal OS or should reimplement Linux kernel drivers/scheduler/VFS |

## Ordered implementation backlog

| Priority | Work package | Primary owner | Linux reference availability | W2K-ASM reference availability |
|---|---|---|---|---|
| P0 | Real scheduler/context switch, wait queues, IRQ-safe locks, lost-wakeup and timeout semantics | Chimera → Octavian sync | Strong: mutex/futex/sched core/IRQ | Described in source inventory; full original not checked in |
| P0 | Per-task FPU/XSTATE and exception return | Chimera → Octavian sync | Strong: x86 FPU/XSTATE | Described x87/trap examples; unresolved legacy TODOs |
| P0 | PCI BAR/resource/DMA/IOMMU and IRQ foundation | Chimera → Octavian sync | Strong: PCI core/API | Limited low-level examples; no modern PCI driver suite |
| P1 | xHCI + USB HID, block layer, AHCI/NVMe, GPT/ESP/FAT discovery | Chimera → Octavian sync | Strong: xHCI/AHCI/NVMe/virtio | Not a meaningful source for modern bus drivers |
| P1 | VFS/QFS, journal, mount, crash recovery and installer transaction | Chimera → Octavian sync | Strong: Linux VFS/block/filesystem patterns | No complete installer/filesystem implementation |
| P1 | OS discovery, UEFI/BIOS chainload, boot-order backup/restore | Chimera → Octavian sync | Linux boot/efivar/GRUB references | No modern OS discovery implementation identified |
| P1 | Native PID 1/service manager, IPC and actual process execution | Chimera → Octavian sync | Strong: Linux init/sched/process patterns | Startup/dispatch examples, not modern service manager |
| P2 | GPU/display compositor, input, audio, Wi-Fi/Bluetooth | Chimera → Octavian sync | Strong driver references | No modern driver or compositor stack |
| P2 | Typed dispatch/object lifetime, optional x87 emulator and legacy ABI adapters | Chimera; host wrappers in LinuxKoronos only where useful | Partial: generic object ops/FPU | Described; architecture-specific and not reusable verbatim |
| P2 | Hosted app packaging and hardware reporting | LinuxKoronos | Native Linux APIs | Not required for hosted kernel behavior |

## Acceptance and merge rules

- Every driver must have a real probe/init callback, resource acquisition/unwind, I/O path, error handling and device-specific tests. Metadata is not a driver.
- Every blocking primitive must preserve execution state, close the lost-wakeup race, recheck its predicate after wake, and have timeout/cancel/destruction tests under preemption.
- Scheduler acceptance must prove two or more independent stacks actually execute concurrently on two or more vCPUs; serial callback iteration is not SMP.
- FPU acceptance must prove task-state isolation across context switches and exception return.
- Installer acceptance must run disposable-disk QEMU tests for BIOS and UEFI, preserving a second OS and boot order through install, reboot, rollback and power-loss injection.
- Desktop acceptance must show actual native PID 1, compositor, input, window lifecycle, app launch and readiness markers, not merely an ISO or menu.
- Run all required workflows on the exact final PR head. Do not merge a PR with pending/failing CI or missing runtime acceptance.

This audit is a code-gap map and implementation plan. It does not claim that the listed P0–P2 work packages have been completed.
