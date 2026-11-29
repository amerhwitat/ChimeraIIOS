# Koronos architecture map against Linux v7.2.2

## Pinned upstream reference

- Requested source browser: https://elixir.bootlin.com/linux/v7.2.2/source
- Stable source tag: `v7.2.2`
- Tag commit prefix: `52c36105f76e` (the reference-build workflow verifies this prefix)
- Kernel source repository: https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git
- Upstream release archive: https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.2.2.tar.xz
- Release date: 2026-08-28
- License: GPL-2.0-only for the Linux kernel source.

The Linux source is a behavioral and architectural reference for Koronos. The reference-build workflow compiles a separate Linux x86_64 `bzImage`, builds static BusyBox 1.37.0, assembles a minimal initramfs, and boots that pair in QEMU. Those Linux artifacts are reference evidence; they are not silently copied into the Koronos kernel or the Chimera ISO.

## Source-to-subsystem map

| Concern | Linux v7.2.2 source paths | Koronos implementation area | Required contract to preserve |
|---|---|---|---|
| Boot and PID 1 | `init/main.c`, `kernel/fork.c`, `kernel/exit.c` | `kernel/core/koronos.cpp`, `kernel/core/target_launch.cpp`, `kernel/targets/*_init.c` | Kernel creates a real process context, launches init, retains PID 1, and supervises its descendants. |
| Scheduler and run queues | `kernel/sched/core.c`, `kernel/sched/fair.c`, `include/linux/sched.h` | `kernel/core/scheduler.cpp`, `kernel/core/thread.cpp`, `kernel/core/preemptive_sched.cpp` | Ready/runnable state, wakeups, blocking, priority, CPU ownership, run-queue locking, and a real dispatch path must be integrated—not just callback invocation. |
| x86-64 entry and context | `arch/x86/entry/entry_64.S`, `arch/x86/kernel/process_64.c`, `arch/x86/include/asm/switch_to.h` | `kernel/arch/x86_64/interrupts.asm`, `kernel/arch/x86_64/context_switch.asm`, `kernel/core/preemptive_sched.cpp` | Preserve the complete architectural register frame, stack alignment, privilege transition, per-task kernel stack, address-space switch, and correct IRET/sysret return path. |
| Syscall ABI | `arch/x86/entry/syscalls/syscall_64.tbl`, `arch/x86/entry/common.c`, `kernel/sys.c` | `kernel/core/syscall.cpp`, `kernel/include/chimera/koronos_abi.h`, `kernel/core/target_launch.cpp` | Validate syscall number and user pointers, preserve ABI registers, check CPL/CR3 ownership, and return errors without corrupting task state. |
| Page faults and VM | `arch/x86/mm/fault.c`, `mm/memory.c`, `mm/mmap.c`, `mm/page_alloc.c` | `kernel/core/address_space.cpp`, `kernel/core/process_loader.cpp`, `kernel/core/frame_allocator.cpp` | Resolve only valid mappings, enforce user/supervisor and W^X permissions, handle COW/demand faults if supported, and roll back partial map operations. |
| VFS and pathname lookup | `fs/namei.c`, `fs/open.c`, `fs/read_write.c`, `fs/file_table.c`, `fs/dcache.c`, `include/linux/fs.h` | `kernel/core/initramfs_fs.cpp`, `kernel/core/native_stack.cpp` | Separate mount, dentry/path, inode, file-description, descriptor, permissions, lifetime, and block-cache semantics. A marker-sector test is not a general VFS. |
| SMP and CPU lifecycle | `arch/x86/kernel/smpboot.c`, `kernel/smp.c`, `kernel/sched/core.c` | `kernel/core/smp.cpp`, `kernel/core/scheduler.cpp` | AP startup is only the first gate; production SMP also needs per-CPU scheduler state, remote wakeup/IPI handling, migration, locking, and race-safe task ownership. |
| Storage and block layer | `block/blk-core.c`, `drivers/block/virtio_blk.c`, `drivers/virtio/virtio_pci_modern.c` | `kernel/core/native_stack.cpp`, `kernel/core/install_recovery.cpp` | Queue ownership, request completion, timeouts, DMA constraints, flush/barrier semantics, partition discovery, and a real filesystem implementation. |
| Desktop display/input | `drivers/gpu/drm/*`, `drivers/input/*`, `drivers/hid/*`, `drivers/tty/*` | `desktop/aurora/*`, `kernel/core/device.cpp`, display/input drivers | Kernel display/input device support must feed a compositor; artwork and component profiles are not a running desktop session. |

Linux's `Documentation/core-api/entry.rst` is particularly useful for the ordering of entry/exit state transitions (lockdep, RCU/context tracking, tracing, preemption accounting) and its `noinstr` restrictions. The VFS documentation in `Documentation/filesystems/vfs.rst` describes the separation between superblocks, inodes, dentries, files, and mount/path state.

## Current Koronos source facts that shape the implementation

These are deliberate boundaries, not claims of parity with Linux:

1. `kernel/core/scheduler.cpp` remains a callback scheduler. `chimera_sched_run_once()` executes callbacks synchronously, and `chimera_sched_run_parallel()` returns zero. The separate x86-64 kernel-task preemption self-test does not yet make this the public process scheduler.
2. `kernel/core/process.cpp` admits and tracks ELF image metadata/state. It does not yet provide a complete scheduler-owned process lifecycle with context save/restore, parent/child wait, signal/fault exit, address-space switch, and resource reclamation.
3. `kernel/core/target_launch.cpp` enters a ring-3 init payload synchronously. Its own comments correctly state that PID 1 remains in the occupied entry and does not yet provide scheduling or child supervision.
4. `kernel/core/native_stack.cpp` contains real legacy virtio-blk I/O and a custom Koronos test-volume mount/persistence check. Its child exit/reap model is a synchronous callback test, not a scheduled child process. The destructive disk test is now opt-in via a dedicated Multiboot2 module; ordinary boots must leave disks untouched.
5. `kernel/core/install_recovery.cpp` exercises a four-phase journal/rollback/metadata-restore state machine on a tiny synthetic Koronos test volume. It does not partition arbitrary disks, mount ext4/FAT, or provide a general user-facing installer/recovery application.
6. `kernel/targets/live_init.c` is a ring-3 text console; `installer_init.c` is a dry-run report; `recovery_init.c` is diagnostics-only. None is a complete graphical desktop session.

## Windows reference handling

`W2K-ASM Notepad.txt.pdf` is used only to compare high-level mechanisms:

- Pages 248–261: dispatcher/ready-queue selection, `KiSwapThread`, `SwapContext`, kernel stack and address-space switching.
- Pages 417–418: system-service table selection, bounds checking, and syscall argument handling.
- Pages 472–474: page-fault address capture and access/privilege validation.

This is architectural study material, not a source-code donor. Do not copy proprietary Windows implementation code. Implement original Koronos C/C++/ASM with independent provenance and tests.

## Linux licensing and provenance

Linux kernel source is GPL-2.0-only. This project uses its algorithms, contracts, and public interfaces as design references and writes original Koronos code. If any Linux source is copied or adapted directly, record the exact upstream path, commit, copyright/license notices, and comply with GPL-2.0 obligations before distributing the derivative. Do not mix Linux code into a differently licensed component without a deliberate license review.

## Current Aurora/Wayland implementation gap

A source-tree check found that `desktop/aurora/wayland/aurora_wayland_backend.hpp` exists, but its included `aurora_desktop.hpp` and the referenced `aurora_wayland_backend.cpp` implementation are absent from the source tree. The Developer Guide contains an old illustrative implementation, but it is not production-safe to copy as-is: it loses the distinction between backend and surface user data, does not retain surface ownership in the backend map, leaves pointer/keyboard resources unbound, and has no usable shared-memory buffer/output/xdg-shell pipeline. It is a design note, not a compilable compositor.

`desktop/native/chimera-desktop-shell.cpp` is a GTK host shell client. It is not a Wayland compositor and cannot run directly on Koronos. The current `kernel/targets/live_init.c` is a ring-3 text console. A real native Aurora session still requires:
- A compilable compositor core and a retained surface/resource lifetime model.
- `wl_shm` or DMA-BUF buffer import, damage tracking, output globals, frame callbacks, and xdg-shell roles.
- Seat/pointer/keyboard resource ownership and real input-event delivery.
- DRM/KMS or framebuffer presentation, modesetting, synchronization, and fallback.
- Kernel process scheduling and graphics/input service APIs so the compositor and shell can run as ordinary user processes.
- A session manager, launcher, terminal, file manager, and logout/shutdown lifecycle.

The desktop compatibility workflow's GTK/OpenGL/OpenCV tests are host/component checks; they do not close these native compositor or Koronos runtime gates.

## Desktop source references

For compositor and protocol work, use the upstream [Wayland](https://gitlab.freedesktop.org/wayland/wayland), [wayland-protocols](https://gitlab.freedesktop.org/wayland/wayland-protocols), and [Weston](https://gitlab.freedesktop.org/wayland/weston) source trees. For the Linux-side device contracts, trace DRM/KMS and evdev/input in the pinned kernel source. A successful OpenGL/OpenCV component build or an Aurora artwork/media check is not evidence that a native compositor, shell, session manager, and applications have started.

## Build evidence boundaries

The Linux reference workflow is expected to prove:

- Pinned Linux v7.2.2 source checkout and x86_64 kernel `bzImage` build.
- Static BusyBox 1.37.0 build and initramfs creation.
- QEMU boot reaching Linux PID 1 and a working BusyBox shell.

It does **not** claim a complete Linux distribution, graphical Linux desktop, or Linux payload shipped in ChimeraIIOS. Koronos and Chimera acceptance remain separate gates, and the release manifest must not be promoted until production userspace and desktop gates pass.


## Verification snapshot — 2026-11-29 (PR #337 head `68dac8db1aea259dcc044ee067c71cd753286f9e`)

This section records the actual CI artifacts inspected for this source revision. These results supersede older run numbers in earlier notes, but do not change the production limitations above.

| Evidence | Workflow run | Observed result | Boundary |
|---|---:|---|---|
| Full Chimera ISO build + BIOS/QEMU boot | [46245092749](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092749) | ISO composed and uploaded; full boot reached x86 entry, long mode, Koronos readiness, timer-preemption PASS, and AP/two-CPU overlap PASS; Live, Installer, Recovery isolated ring-3 target probes each reached PID 1 and passed their AP handshake | Target payloads are still `ring3-readiness-probe`; all three production target manifests remain `production_ready=false`. This is a bootable development candidate, not a production release. |
| Native CPU gates | [46245092823](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092823) | Preemption and AP/SMP self-tests passed. SMP trace: BSP APIC ID 0, AP APIC ID 1, AP online, 256 overlap samples, 256 BSP rounds observed, AP stopped cleanly | AP handshake is not integration of APs into the public scheduler. `chimera_sched_run_parallel()` still returns zero. |
| Native block/VFS/PID1 self-test | [46245092823](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092823) | Opt-in virtio-blk test-volume write/read across reset passed; ordinary boot left the test disk SHA-256 unchanged | Filesystem is a small custom test volume. Child/reap is synchronous callback simulation, not a scheduler-owned process. |
| Installer/recovery test-volume phases | [46245092823](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092823) | Synthetic journal, metadata-state, interrupted-write rollback and verification phases passed | Does not partition arbitrary disks, mount production ext4/FAT, install a root OS, or repair arbitrary filesystems. |
| Immutable BIOS/UEFI matrix | [46245092795](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092795) | Six Live/Installer/Recovery × BIOS/UEFI CPL3 handoff probes passed against one ISO (SHA-256 `98ecd6b4a3f291bd5c579105fe866f45cfdbbfc9d6bbdea69578de21d6e7148a`) | Each matrix case uses one vCPU and validates target handoff/PID readiness, not production SMP or installed-disk behavior. |
| Linux v7.2.2 + BusyBox reference | [46245092786](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092786) | Pinned source commit `52c36105f76e96b638152a42e735f2e7767ed946`; x86_64 `bzImage`, `vmlinux`, BusyBox 1.37.0 and initramfs built; QEMU log shows Linux 7.2.2 executing `/init`, PID1 marker, BusyBox shell marker and interactive shell prompt | Separate Linux reference artifact; no Linux graphical desktop was built and no Linux binaries were merged into Koronos. |
| Desktop compatibility | [46245092902](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46245092902) | Host-side compatibility checks passed | Not evidence of a native Koronos compositor, input stack, shell, or desktop session. |

### Remaining production gates after this snapshot

1. Replace the callback scheduler with scheduler-owned task contexts and complete save/restore, ready queues, blocking/wakeup, wait/reap, fault/exit cleanup, and address-space switching.
2. Integrate AP startup with per-CPU scheduler state, idle tasks/run queues, remote wakeups/IPIs, locking and measured concurrent task execution. The AP overlap test alone does not satisfy this.
3. Turn the small custom test filesystem into a general VFS with mount/path/dentry/inode/file/descriptor semantics, real block queues, filesystem drivers, and durable storage.
4. Implement actual Live, Installer and Recovery userspace programs; the current target ELFs are explicitly probe payloads.
5. Implement the native Aurora compositor/backend, DRM/KMS or framebuffer presentation, input/seat handling, Wayland protocol object lifetimes, session manager, shell and applications. Host GTK/OpenGL/OpenCV success is component evidence only.
6. Produce immutable installed-disk and recovery evidence, then create a production acceptance manifest only after independent tests pass.

Do not promote the release manifest or change any `production_ready` field based on these probe/self-test results. The full ISO build is useful and bootable, but production release remains blocked.


### W2K-ASM cross-check expanded — dispatcher, service entry, and page faults

The following are design constraints distilled from the supplied W2K-ASM notes. They are not copied implementation code.

- **Dispatcher selection and switch (PDF pp. 248–261):** choose a runnable thread under a defined run-queue/dispatcher synchronization protocol; maintain per-CPU current/next thread identity; respect affinity; remove the selected thread from exactly one ready queue; preserve the outgoing kernel stack and nonvolatile register state; install the incoming stack; switch address-space roots only when the process changes; update per-thread and per-CPU switch accounting. Koronos must also define the lock handoff and interrupt/preemption state around the switch. The current callback scheduler has none of the required saved-task-context or CR3-switch behavior.
- **System-service dispatch (PDF pp. 417–418):** validate the service-table index before dereferencing a service entry; derive the exact argument byte count from the ABI metadata; validate the user stack range and copy arguments into kernel-owned storage before calling a service; distinguish user-originated access faults from kernel faults; return a defined error without continuing with partially captured arguments. Koronos syscall dispatch must apply the same rules to its own syscall ABI, not Windows service numbers or layouts.
- **Page-fault entry (PDF pp. 472–474):** capture CR2 before enabling interrupts or allowing code to overwrite the fault address; preserve the architectural error code and saved privilege context; distinguish not-present faults from protection violations and read from write; validate the faulting address against the current process's mappings and access rights; treat faults during syscall argument capture as user-originated failures rather than blindly resuming a kernel copy. Koronos's page-fault path must be tied to the active address-space owner and terminate/fault the offending process when resolution is invalid.
- **Required Koronos regression tests:** competing ready tasks with affinity constraints; a task blocked while another is woken; repeated switch-out/switch-in with stack canaries; same-process and cross-process address-space switches; user syscall number out of range; invalid/overflowing user argument spans; unmapped read, read-only write, supervisor-only access, and CR2 stability under interrupt pressure.

These notes refine the implementation/test sequence. They do not establish that the corresponding Koronos mechanisms exist today.


## Verification rerun — 2026-11-29 (PR #337 head `8e0521112da4ec544a7588b7f0eb025bc0ae98d4`)

The documentation-only head was re-tested by GitHub Actions. All 19 workflow runs completed successfully. The full ISO, native gates, firmware matrix, Linux reference build, and compatibility checks produced the following evidence:

| Evidence | Workflow run | Observed result | Boundary |
|---|---:|---|---|
| Full Chimera ISO build and QEMU target probes | [46249915720](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915720) | Full ISO artifact uploaded (compressed ISO 1,242,134,146 bytes); kernel reached `[KRN ] KORONOS READY`; AP/two-CPU overlap marker verified; Live, Installer and Recovery each passed kernel-verified ring-3 resident PID 1 readiness probes. Target manifest hashes: Live `f9f67d11c9ee988273c30bb60e62b26c0bfc0773af590c85fb858099d833a7a8`, Installer `80a2197404e68052cb17a863ea2c73da0b8d83512daa9e91e560c99bc7146611`, Recovery `2028d5906fe954706367d9ae5d989fb548a461c688560989efce24e037332445`. | Each target manifest remains `production_ready=false`; the job explicitly reports production release blocked. |
| Native preemption and AP/SMP | [46249915853](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915853) | Preemption self-test: TASK_A=8, TASK_B=8, TIMER_PREEMPTIONS=272, CONTEXT_SWITCHES=275, INTERLEAVINGS=13, GUARD_FAILURES=0. AP/SMP self-test: BSP APIC ID 0, AP APIC ID 1, AP online, 256 overlap samples, 256 BSP rounds observed, AP stopped cleanly. | Isolated kernel-task and AP overlap self-tests. They do not integrate APs into the callback-based production process scheduler. |
| Native block/VFS/PID1 test | [46249915853](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915853) | Opt-in test volume mounted and persistence read passed; ordinary boot disk safety preflight; child progress/exit/reap assertions passed. | Child model explicitly reports `synchronous-callback`; it is not a scheduler-owned child process. Filesystem remains a bounded custom test-volume implementation, not a general VFS. |
| Installer/recovery test volume | [46249915853](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915853) | Synthetic journal write/commit, installed handoff, rollback, metadata repair and final verification passed. | Test-volume state machine only; no arbitrary disk partitioning, production filesystem mounting, complete installation, or general recovery utility. |
| Immutable BIOS/UEFI matrix | [46249915849](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915849) | Six Live/Installer/Recovery × BIOS/UEFI handoff cases passed; each reported kernel-ready, init syscall and userspace-ready. | Matrix cases are single-vCPU handoff probes; not installed-disk or production SMP evidence. |
| Linux v7.2.2 + BusyBox reference | [46249915758](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915758) | Pinned Linux source, x86_64 `vmlinux`/`bzImage`, BusyBox 1.37.0 and initramfs built; QEMU reached Linux PID 1 and BusyBox shell. | Explicitly `LINUX_DESKTOP=not_built_by_this_reference_job`; separate from Koronos and not merged into the Chimera ISO. |
| Desktop compatibility | [46249915880](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915880) | Portable host-side compatibility job passed. | Does not prove a native Koronos compositor, graphics/input stack, or desktop session. |

Artifacts:
- [Full ISO and target traces](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915720/artifacts/15305938905)
- [Target userspace traces](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915720/artifacts/15306572813)
- [Immutable six-case matrix](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915849/artifacts/15305891044)
- [Native CPU, block/VFS and recovery diagnostics](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915853)
- [Linux v7.2.2 reference build](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/46249915758/artifacts/15306337221)

The run set validates the corrected build-and-boot loop. It does not close the production gaps listed above. The public scheduler remains callback-based and BSP-only; `chimera_sched_run_parallel()` returns zero. The ring-3 PID1 checks establish target handoff/readiness, not a fully supervised multi-process userspace. Production release remains blocked, and this PR remains draft/unmerged.


## Architecture source audit and next implementation contract — 2026-11-29

This audit was performed against source at `68dea6e20b5b1012f1be5eabed35c4e93f335639`. It is deliberately a source assessment, not a claim that the following runtime features have been implemented.

### Koronos source findings

- `kernel/core/scheduler.cpp` is a bounded callback dispatcher. It selects a callback, marks it running, unlocks, calls `fn(arg)` synchronously on the caller's stack, then records yield/block/exit after the callback returns. This is cooperative callback dispatch, not saved task contexts.
- `kernel/core/preemptive_sched.cpp` owns a separate four-task, fixed-stack timer-preemption self-test. Its context frame and assembly trampoline demonstrate a useful x86-64 mechanism, but it is not wired into the public process table, PID lifecycle, wait queues, or production AP runqueues.
- `kernel/core/process.cpp` validates and admits ELF metadata into a fixed slot table and updates process state. It does not allocate/own runnable kernel stacks, construct a scheduler context, perform an exec handoff, or supervise children.
- `kernel/core/target_launch.cpp` establishes the selected ring-3 target and verifies a DPL3 syscall acknowledgement. That is a real user-mode handoff/readiness signal, but it does not establish general process scheduling or long-lived supervision.
- `kernel/core/syscall.cpp` contains compatibility dispatch and a bounded initramfs/tmpfs descriptor path. The compatibility dispatcher explicitly rejects GETPID/EXIT when it lacks a process context. The current file path does not amount to a mountable, multi-filesystem VFS.
- `kernel/core/native_stack.cpp` discovers a legacy virtio-blk device and exercises a custom superblock/data-sector test format. Its test child/reap evidence remains synchronous-callback, not scheduler-owned process execution.
- `kernel/core/smp.cpp` starts an AP and proves concurrent overlap in a dedicated test loop. It does not enqueue work on the public task scheduler or provide production per-CPU idle/current/runqueue state.

### Linux design references and constraints

The requested Bootlin v7.2.2 source browser is blocked to the current retrieval client by robots policy. The repository's pinned Linux v7.2.2 reference build remains the version-specific build/boot evidence; the following kernel documentation provides the design cross-check, not copied Linux implementation code:

- Linux CFS documentation describes per-runqueue runnable entities, enqueue/dequeue, pick-next, tick accounting, wakeup preemption and scheduling classes. A Koronos scheduler needs equivalent explicit runnable ownership and scheduling transitions before a self-test can be treated as production scheduling.
- Linux architecture scheduler guidance highlights runqueue lock ordering, interrupt/preemption state, idle-thread reschedule rules and the need to avoid lost wakeups.
- Linux VFS documentation separates pathname/dentry lookup, inode identity, file objects and per-process descriptor tables. Koronos needs those interfaces and lifetime rules before its initramfs/tmpfs helpers can be called a general VFS.
- Linux boot/init documentation and kernel source illustrate that PID 1 is a persistent process launched by the kernel's init handoff, not merely a userspace marker emitted by a short-lived probe.

### W2K-ASM cross-reference

The supplied W2K-ASM PDF's dispatcher material (pp. 248–261) reinforces a locked ready-queue selection, processor affinity checks, exactly-once removal from ready lists, current/next thread ownership, preservation of nonvolatile state, stack installation, address-space switch only when process identity changes, and switch accounting. The system-service entry material (pp. 417–418) reinforces validating the service index, deriving argument size from the service table, and copying user arguments into kernel-owned storage with a fault-safe path. The page-fault material (pp. 472–474) explicitly requires capturing CR2 before enabling interrupts and retaining fault address, error code, access type and privilege context.

### Required implementation sequence (do not skip gates)

1. Define a single kernel-owned task object shared by process admission, scheduler, syscall dispatch, and exit/reap. Include immutable PID, parent PID, lifecycle state, saved register context, kernel stack bounds/canaries, address-space root, file table, CPU affinity, exit status and reference/lifetime ownership.
2. Implement architecture context-switch entry/exit for x86-64 with a documented assembly/C ABI. Preserve callee-saved registers and interrupt frame, switch kernel stack, update per-CPU current task, switch CR3 only when required, and make first-run user entry distinct from resumed kernel continuation.
3. Replace callback dispatch as the production path with per-CPU runqueues and idle tasks. Enqueue/dequeue must be exactly-once under defined locks; timer interrupt only requests reschedule; actual scheduling occurs at a safe interrupt-return/preemption point. Add IPI reschedule and AP per-CPU initialization before allowing APs to run general tasks.
4. Implement blocking/wakeup and parent-child wait/reap with race-safe state transitions, zombie ownership and no reuse until references are dropped. Syscalls must use current task identity and validated user buffers/paths; GETPID/EXIT must not use global target PID state.
5. Introduce VFS interfaces (mount, dentry/path lookup, inode operations, file object, per-task fd table) and implement initramfs plus writable RAM tmpfs first. Add block-backed filesystem as a distinct driver/filesystem implementation; preserve read-only root and RAM fallback semantics.
6. Convert installer/recovery to a disk-backed transaction with explicit device/partition/filesystem selection, durable journal and reboot verification. Never format without an explicit user-selected target and destructive confirmation.
7. Build native graphics stack in layers: framebuffer/KMS or virtio-gpu driver, modesetting/presentation, input events, compositor/window protocol, session manager, then desktop shell/apps. Host GTK/OpenGL/OpenCV checks remain separate compatibility evidence.

### Required regression gates

- Two or more real kernel tasks alternate through timer-driven context switches while retaining independent stacks and register canaries; voluntary yield and blocking/wakeup are separately tested.
- PID creation, parent-child exit, wait/reap, invalid syscall number, invalid/cross-page user argument, invalid pointer, and process fault/termination are tested with kernel-owned task records.
- Per-CPU runqueue stress covers affinity, concurrent enqueue/dequeue, wakeup races, reschedule IPIs, idle wakeup and no double-running of one task.
- CR3/address-space isolation tests prove one task cannot read/write another task's mappings; page-fault tests capture CR2 and decode present/write/user/reserved/instruction-fetch bits before any interrupt enable.
- VFS tests cover path traversal, directory lookup, open/read/write/seek/close, descriptor ownership, tmpfs quota, mount failure and RAM fallback.
- Installer/recovery tests use disposable virtual disks, verify pre/post SHA and reboot persistence, and prove the normal boot disk is unchanged.
- Native desktop acceptance requires actual framebuffer/compositor/input session logs and screenshots from the target ISO, not host-only package/profile tests.

No runtime code was changed by this source audit. Do not promote the ISO to production acceptance until these gates are exercised by the actual target binaries and immutable artifacts.
