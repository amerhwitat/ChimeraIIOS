# ChimeraIIOS — complete feature scaffold and acceptance map

Date: 2026-12-22

## Execution boundary

Native Koronos is the target runtime. Keep host-side previews, hosted adapters, cooperative callback dispatchers, and kernel-task self-tests distinct from production ring-3 process scheduling and native GUI acceptance.

Runtime target: **freestanding x86_64 Koronos with Spit Fire → Jasper/GRUB → Koronos ELF → HAL → Live/Installer/Recovery → Aurora/Marine**

Desktop profiles: Aurora, Marine, FreeXP, FreeWin11.

This document and the companion JSON create a traceable scaffold for legacy and newly requested features. They do not claim that listed modules are implemented or production-ready. Existing code must be mapped to each contract and reused where sound; missing code is implemented in the owning subsystem rather than duplicated as disconnected placeholders.

## Feature contracts

### 1. boot firmware

- Scope: Spit Fire/firmware handoff; BIOS and UEFI; Jasper/GRUB; ELF admission; boot menu timeout; recovery selection; signed/hashed artifacts.
- Acceptance: Boot matrix: BIOS+UEFI, cold boot, reboot, timeout, corrupt payload fallback..
- Current status: `scaffolded_contract_not_implementation`

### 2. kernel process

- Scope: PID lifecycle; ring-3 entry/return; saved user contexts; scheduler/preemption; blocking/wakeup; signals; exit/reap; supervisor readiness.
- Acceptance: QEMU tests prove two independently resumable CPL3 tasks, timer preemption, syscall return, kill/reap..
- Current status: `scaffolded_contract_not_implementation`

### 3. memory

- Scope: physical/virtual allocators; page tables; CR3 ownership; guard pages; mmap; COW; heap; DMA-safe memory.
- Acceptance: Allocator stress, page-fault isolation, CR3/TLB and leak tests..
- Current status: `scaffolded_contract_not_implementation`

### 4. syscalls abi

- Scope: versioned syscall table; x86-64 vector 0xEE ABI; compat ABI; usercopy validation; errno contract.
- Acceptance: ABI golden tests, invalid-pointer and privilege-boundary tests..
- Current status: `scaffolded_contract_not_implementation`

### 5. vfs storage

- Scope: VFS; mount namespace; initramfs; block-device discovery; GPT/MBR; ext4/FAT read/write; journaling; fsck; rollback.
- Acceptance: Disposable-disk QEMU tests; power-loss and no-format-without-consent tests..
- Current status: `scaffolded_contract_not_implementation`

### 6. installer recovery

- Scope: NIC-first inventory; partition/filesystem/boot-manager detection; dual/multi-boot plan; confirm/cancel; rollback; recovery tools.
- Acceptance: Snapshot disk before/after; verify cancel is non-destructive and rollback restores bootability..
- Current status: `scaffolded_contract_not_implementation`

### 7. drivers

- Scope: PCI/ACPI; framebuffer/GOP; GPU/display; keyboard/mouse/touch; audio; NIC/Wi-Fi; USB; storage; power/thermal.
- Acceptance: Per-driver capability manifest, hardware IDs, QEMU device matrix, real-hardware status separated..
- Current status: `scaffolded_contract_not_implementation`

### 8. desktop sessions

- Scope: Aurora Wayland Glass; Marine; FreeXP; FreeWin11; session manager; compositor; windows; taskbar; panels; notifications; workspaces.
- Acceptance: Native compositor session, process-backed apps, focus/input, resize/move, multi-monitor where supported..
- Current status: `scaffolded_contract_not_implementation`

### 9. input i18n accessibility

- Scope: Arabic/English fonts; shaping; BiDi; RTL layout/input; IME; keymaps; screen reader hooks; contrast; keyboard navigation.
- Acceptance: Arabic/English mixed-script UI snapshots and input round-trip tests..
- Current status: `scaffolded_contract_not_implementation`

### 10. apps runtime

- Scope: App catalog; launchers; process manager; settings; file manager; terminal; browser integration; package manager; permissions.
- Acceptance: Catalog entries resolve to installed executables; launch/exit and permission tests..
- Current status: `scaffolded_contract_not_implementation`

### 11. network services

- Scope: IPv4/IPv6; DHCP/DNS; sockets; TLS; firewall; SSH/VNC; service manager; discovery; offline behavior.
- Acceptance: Loopback + isolated network integration tests; no claims based only on host browser preview..
- Current status: `scaffolded_contract_not_implementation`

### 12. voiceconnect

- Scope: Shared trust/room/discovery schemas; peer approval; public-IP lookup consent; globe peer map; chat/groups; audio/video; screen share; files; TURN/ICE; encryption; background calls; APK/IPA/desktop packaging.
- Acceptance: Unit tests plus two-device direct ICE and forced TURN; signing/device acceptance tracked separately..
- Current status: `scaffolded_contract_not_implementation`

### 13. security updates

- Scope: Secure boot boundary; code signing; identity/keys; secrets; sandbox; capabilities; audit logs; updates; rollback.
- Acceptance: Threat-model tests, signature verification, least-privilege and update rollback tests..
- Current status: `scaffolded_contract_not_implementation`

### 14. isa toolchain

- Scope: x86/x86-64, ARM/AArch64, RISC-V, MIPS, PowerPC catalogs; ISA.csv with English/Arabic aliases; assembler/disassembler; cross toolchains.
- Acceptance: Generated ISA data has source/version/license provenance and parser/schema validation..
- Current status: `scaffolded_contract_not_implementation`

### 15. ai knowledge

- Scope: Local JSON knowledge/model registry; RNN/LLM adapters; retrieval; user-approved learning; bounded internet ingestion; provenance; delete/retention controls.
- Acceptance: Deterministic corpus tests, poisoning filters, provenance and privacy controls; training never implies runtime intelligence..
- Current status: `scaffolded_contract_not_implementation`

### 16. developer diagnostics

- Scope: SDK/sysroot; debugger; logs; crash dumps; tracing; telemetry opt-in; system monitor; diagnostics bundle.
- Acceptance: Reproducible builds, symbolized crash test, bounded logs, opt-in telemetry test..
- Current status: `scaffolded_contract_not_implementation`

### 17. release acceptance

- Scope: Reproducible ISO; manifests; checksums; SBOM; artifact retention; release notes; upgrade/install/rollback.
- Acceptance: Immutable hashes, fresh VM install and boot, target-specific acceptance evidence..
- Current status: `scaffolded_contract_not_implementation`

## Required implementation rules

1. Preserve existing public APIs and on-disk formats unless a versioned migration is supplied.
2. Do not silently format, repartition, overwrite, or remove user data.
3. Keep kernel, host-adapter, browser-preview, and emulator evidence in separate result classes.
4. Do not advertise Aurora as a native desktop until a real compositor session and process-backed applications are running.
5. Do not advertise multi-process ring-3 scheduling until independent saved contexts, preemption, blocking/wakeup, exit/reap, and BIOS/UEFI QEMU tests pass.
6. VoiceConnect must require explicit peer approval and separate consent for model/knowledge exchange; public-IP discovery must be opt-in and rate-limited.
7. Arabic shaping, BiDi, and RTL are end-to-end text-layout/input requirements, not font-installation checkboxes.
8. Every generated catalog, ISA row, model record, and downloaded source must carry provenance and licensing metadata.
9. Mark features blocked by external infrastructure (TURN, signing keys/profiles, physical devices) rather than fabricating test evidence.
10. Each feature moves through the status vocabulary in the companion JSON only when its evidence is attached to the PR/release.

## Release gate

A release candidate is accepted only with reproducible build instructions, immutable SHA256 manifest, SBOM, fresh install/upgrade test, target-specific boot/runtime logs, recovery/rollback evidence, and a limitations report. For ChimeraIIOS, use the execution boundary above when interpreting those results.
