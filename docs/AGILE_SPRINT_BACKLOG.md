# Agile implementation backlog — ChimeraIIOS

**Operating loop:** Plan → Do → Check → Act. Each sprint is a reviewable PR-sized increment. Never mark a capability complete from a catalogue entry, source scan, hosted preview, or compile-only result.

## Release invariants

- No production release until the same immutable ISO SHA passes the BIOS/UEFI matrix and the Live, Installer, Recovery and Installed boot targets.
- Preserve fail-closed native-init behavior and existing release approval controls.
- Distinguish source implementation, host tests, cross-build, QEMU boot, physical hardware, and production acceptance.
- Mobile maintenance must use exact-device profiles, signed images, OEM-authorized unlock/flash, backup verification and rollback. Never bypass OEM authorization, bootloader locks, Verified Boot or FRP.

## Sprint 0 — baseline and reproducibility (P0)

**Plan:** inventory branch heads, workflows, toolchain availability, required firmware images, artifacts and known blockers. Record source SHAs and tool versions.

**Do:** run existing unit/contract tests; repair only reproducible failures. Make the canonical ISO builder report missing tools and preserve build logs, hashes and manifests. Provide an explicit Docker-skip path.

**Check:** clean build from a clean checkout; artifact SHA-256; workflow job logs; no stale run attributed to a newer commit.

**Act / exit:** publish a baseline evidence report and a prioritized defect list. No release claim if QEMU/OVMF or cross-compiler prerequisites are missing.

## Sprint 1 — boot chain, SVGA and init animation (P0)

- Prefer 800×600 SVGA for boot, target chooser, recovery and installer; retain safe fallback modes.
- Keep verbose boot diagnostics selectable and preserve serial/console logs.
- Play Init.mp4 when supported; otherwise play the generated 12-frame sequence with bounded frame timing and no missing-frame success.
- Keep target selection explicit; no implicit automatic activation after a timeout.

**Acceptance:** validate firmware mode selection, video capability detection, 12-frame sequence ordering, frame existence/dimensions/hash, keyboard selection, timeout behavior and boot logs. QEMU/OVMF evidence must identify firmware and ISO SHA.

## Sprint 2 — desktop interaction and icon system (P0)

- Viewport-safe horizontal/vertical scrolling for desktop surfaces, windows, panels and taskbars.
- Deterministic single/double/triple-click behavior with configurable bounded timing.
- Drag/drop icons and shortcuts, window-to-desktop shortcuts, context menu and resolution controls.
- Large/medium/small icon sizes; validate every manifest entry against PNG signature, pixel dimensions and SHA-256.
- Six desktop profiles: Aurora, Marine, FreeXP, FreeWin11 and the remaining catalogued profiles; reuse licensed/original assets only.

**Acceptance:** browser contract tests at SVGA, common laptop and narrow/mobile viewport sizes; pointer/keyboard tests; image-manifest audit. Browser preview is not native compositor acceptance.

## Sprint 3 — Koronos kernel and userspace (P0)

- AP trampoline, AP startup, APIC discovery, TLB/IPI, per-CPU stacks and measured simultaneous execution.
- Real scheduler context switch/preemption, PID1, process creation/exit/reap and syscall provenance.
- VFS mount/open/read/write/seek/close, initramfs, writable Live/Recovery overlay and persistent installer filesystem.
- Driver model and safe PCI enumeration; begin with explicitly supported NIC/display/audio devices and fail-safe fallback.

**Acceptance:** architecture-specific cross-build; AP-originated acknowledgements and distinct nonzero APIC IDs; overlap measured from AP execution; real CPL3 syscall evidence; VFS/process lifecycle tests; physical device matrix before production driver claims.

## Sprint 4 — localization, commands and toolchains (P1)

- UTF-8 end-to-end; Arabic shaping, BiDi and RTL in compositor, terminal, installer and apps.
- Arabic command aliases must dispatch to the same verified binary/provider as canonical commands.
- Build native command providers from source; track unsupported commands explicitly.
- Port W2K-ASM routines individually: classify calling convention, IRQL/interrupt semantics, data structures, ABI and licensing; reimplement against Koronos APIs rather than copying Windows kernel internals.
- Stage compiler toolchains (C/C++, Java, Python, Perl, .NET) as optional reproducible packages.

**Acceptance:** Unicode/BiDi fixtures; command exit/status conformance; ELF/ABI checks; per-routine W2K compatibility tests; compiler smoke builds.

## Sprint 5 — system manager, hardware and drivers (P1)

- Hardware inventory with PCI IDs, firmware, kernel driver binding and capability status.
- Signed driver repository metadata, provenance and compatibility checks; staged install and rollback.
- Process tree, status, stop/restart/kill with privilege checks; environment-variable editor; OS-specific settings adapter instead of pretending Windows registry semantics exist on every OS.
- KPI charts sourced from real counters; clearly mark unavailable metrics.

**Acceptance:** mock and hardware tests; rollback to previous known-good driver; privilege tests; metrics source validation; no network driver auto-install without user confirmation.

## Sprint 6 — installer/recovery and immutable release (P0)

- NIC-first setup; disk/partition inventory; explicit destructive-operation summary and confirmation.
- Transactional partition/write operations with rollback and recovery media.
- Live, Installer, Recovery and Installed boot traces on BIOS/UEFI.
- Build one immutable ISO and use that exact SHA for all six target traces.

**Release gate:** native PID1 and userspace; compositor/input/GPU evidence; NIC/audio/display driver evidence; persistence and recovery repair; six target traces; complete logs, hashes, SBOM and approval.

## Sprint cadence and reporting

Every sprint PR must include: goal, changed paths, tests run, exact commit SHA, workflow URLs, artifacts and hashes, known failures, hardware/firmware coverage, acceptance status, rollback plan and next sprint. Failed checks create backlog defects; they do not get waived by renaming a workflow or changing a status label.
