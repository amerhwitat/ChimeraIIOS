# ChimeraIIOS — Native Production Acceptance Backlog
Date: 2026-12-12
Status: planning and acceptance contract; **no unfinished capability is certified by this document**.

## Release rule
A feature is complete only when its implementation is committed, reproducible build succeeds, tests pass on the declared target, evidence is retained, and a reviewer can reproduce the result. CI catalogue entries, hosted-runtime adapters, mocks, browser previews, and source-level tests are not native production acceptance.

## Workstreams and exit criteria

### KRN-01 — Freestanding native compositor and GPU
- Define the native display ABI, framebuffer ownership, modesetting lifecycle, damage regions, surfaces, input routing, compositor scheduling, and crash recovery.
- Implement a software-rendered reference backend first; add hardware acceleration only behind capability-detected driver interfaces.
- Add a deterministic headless compositor test suite and hardware matrix for supported GPUs.
- Exit: native Koronos boot reaches a usable graphical session without hosted Linux/Windows display services; mode changes, redraw, window lifecycle, and fallback rendering pass.

### KRN-02 — VFS, filesystems, and process lifecycle
- Specify VFS mount, inode/dentry, file descriptor, permissions, path resolution, block-device, and error semantics.
- Implement process creation/exec/exit/wait, PID 1, address-space ownership, signals/events, descriptor inheritance, and scheduler integration.
- Add crash-safe filesystem tests and mount/unmount fault injection.
- Exit: native init launches, supervises, restarts and reaps processes; read/write/seek/open/close and persistence tests pass on real target storage.

### KRN-03 — Native device drivers
- Build driver contracts for PCI discovery, interrupt routing, DMA/IOMMU policy, NIC, display, audio, USB/input, storage, and power.
- Require safe capability probing and explicit unsupported-device reporting; never claim a driver from a catalogue entry.
- Exit: each supported device has hardware-backed probe, I/O, error and recovery evidence.

### KRN-04 — Installer, persistence, and recovery
- Keep inventory and planning read-only until a separately reviewed transaction engine exists.
- Implement explicit disk selection, partition plan, boot-entry preservation, destructive-operation confirmation, journaling, rollback/recovery, and post-install verification.
- Exit: disposable-disk install/upgrade/failure-injection/recovery matrix passes; existing disks are not modified without explicit confirmation.

### KRN-05 — Native desktop profiles
- Implement aurora, marine, freexp, freewin11, and the remaining defined profiles as native sessions sharing a documented shell/window/input contract.
- Replace browser previews with native launchable sessions; maintain per-profile smoke tests.
- Exit: every profile starts from native PID 1, opens/manages windows, supports input and shutdown, and has retained screenshots/logs from target execution.

### KRN-06 — Arabic shaping and BiDi
- Define Unicode text pipeline, font discovery/fallback, shaping, glyph caching, BiDi paragraph resolution, cursor movement, selection, clipboard, and mixed-script layout.
- Test Arabic, Persian, Latin, numerals, punctuation, combining marks, ligatures, and mixed-direction UI across all native apps.
- Exit: conformance suite passes in shell, editor, dialogs, browser and desktop widgets.

### KRN-07 — Commands, ISA providers, and binary coverage
- Generate a provider inventory from actual binaries and executable tests, not declared command catalogues.
- Prioritize core POSIX utilities, shell builtins, diagnostics, package/runtime tools, and ISA/disassembly providers.
- Each command must expose provenance, architecture, dependencies, exit-code and stdout/stderr tests.
- Exit: all release-promised commands have a verified native or explicitly documented compatibility provider; unsupported commands are reported honestly.

### KRN-08 — Compiler and runtime suite
- Build isolated, reproducible toolchains for C, C++, Java, Perl, Python, and .NET/runtime support.
- Define target triples, sysroot, linker, libc/runtime, package provenance, cross-build and execution tests.
- Exit: compile, link, execute, debug/symbol, and package tests pass for each claimed language/runtime.

### KRN-09 — W2K-ASM compatibility research
- Treat the supplied W2K corpus as historical reference material, not a unified source tree.
- Separate DIB raster/dithering, VGA bank switching, VDM/legacy-device emulation, and 32-to-16-bit thunking into distinct compatibility specifications.
- Keep 16-bit thunks and segmented-memory translation outside the native kernel ABI; use isolated compatibility services with explicit marshalling, pointer validation, bounds, and lifecycle.
- Exit: each target has a documented scope, threat model, test fixtures, and an independently buildable prototype before integration is considered.

### KRN-10 — Process manager, KPI telemetry, settings
- Implement process tree, state, CPU/memory/I/O metrics, kill/restart permissions, event-backed refresh, and settings persistence.
- KPI data must identify source, units, sampling interval, and unavailable metrics.
- Exit: native UI can inspect and safely manage real native processes; settings survive reboot and malformed settings recover safely.

### KRN-11 — Installer/Recovery and six-target boot matrix
- Run BIOS/UEFI and VM/hardware boot tests for all six declared targets, recording firmware, machine type, image digest, boot trace and outcome.
- Exit: six independent target results pass; no extrapolation from one VM configuration.

## Definition of done
- Code and tests merged through reviewed PRs.
- Reproducible build with pinned toolchain and recorded commit SHA.
- Hardware/VM target, firmware and image SHA-256 recorded.
- Logs, screenshots, test results and failure artifacts attached.
- No "production-ready" label while any required gate is skipped, mocked, or merely catalogued.

## Current status carried forward
Freestanding compositor/GPU, complete VFS/process lifecycle, full native drivers, installer persistence/recovery, all native desktop profiles, Arabic shaping/BiDi, complete command/provider coverage, compiler suite, W2K-ASM ports, process/KPI/settings UI, and six-target production acceptance remain **outstanding until evidence proves otherwise**.
