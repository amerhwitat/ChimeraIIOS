# Cross-OS implementation roadmap and PDCA gates — 2026-12-15

## Authority and scope

ChimeraIIOS is the canonical native implementation. OctavianOS consumes reviewed, platform-appropriate adaptations. LinuxKoronos is a Linux-hosted Koronos runtime and must not be described as a freestanding kernel. This document records work and acceptance criteria; it does not imply that an open PR, browser preview, or successful compile is production acceptance.

## Phase 1 — Boot, display, artwork, recovery

- Prefer SVGA 800x600 where supported; probe firmware/framebuffer capabilities and fall back to a supported mode without blocking boot.
- Play Init.mp4 only in a capable graphical runtime. Generate/use a deterministic sequential image-frame fallback for firmware or SVGA paths that cannot decode video.
- Preserve verbose boot logs and include boot-target, framebuffer, media-decoder and fallback decisions in the trace.
- Make Live, Installer, Recovery terminal, Recovery GUI and Installed desktop explicit boot destinations. Recovery terminal must remain usable without a compositor.
- Wallpaper catalogs must reference verified repository assets; default selection is per desktop profile and runtime changes must persist safely.
- Exit gate: BIOS and UEFI boot tests reach the selected target; logs prove target selection; no "no native session claim" is accepted as success.

## Phase 2 — Windowing, input, icons, desktop shells

- Implement bounded horizontal/vertical scrolling, click/double/triple-click semantics, drag/drop, focus, keyboard navigation and viewport resizing with regression tests.
- Validate icon resources at small/large sizes and on DPI changes. Support Ctrl+wheel and documented keyboard size shortcuts; expose display resolution through desktop properties.
- Keep desktop profiles data-driven. Windows 95/98/2000/Vista/7/8/10/11/12-inspired, macOS-like and Linux-like shells must be labeled as compatibility profiles, not claims of Microsoft/Apple code or product equivalence.
- Add vertical taskbar, opacity controls, gadgets, selectable shells/terminals, Firefox and other open-source browser launchers, and the real VoiceConnect client where its platform build is available.
- Exit gate: automated interaction tests plus native compositor/session launch; browser previews are visual-only evidence.

## Phase 3 — Kernel, W2K-ASM, drivers, toolchains

- Inventory the available W2K-ASM text extraction (W2K-ASM.txt) by source file, architecture, license/provenance and routine. The referenced Notepad.txt.pdf must be supplied or located before claiming a complete PDF port.
- Port only routines whose source, calling convention, dependencies and target architecture are verified. Preserve attribution/licensing. Prefer portable C/C++ rewrites for legacy 16-bit or architecture-specific routines; add ABI tests.
- Use Linux kernel/userspace sources as references, including the user-specified https://elixir.bootlin.com/linux/v7.2.2/source, while pinning exact upstream revisions and retaining license notices. Do not wholesale copy incompatible or unlicensed code.
- Implement PCI/device enumeration and staged NIC/display/audio/peripheral drivers with hardware IDs, capability checks, safe fallback, rollback and explicit user approval for driver replacement.
- Integrate C/C++/Java/Perl/Python/.NET toolchains as optional, versioned packages; provide native shell commands only when real implementations/providers exist.
- UTF-8, Arabic shaping, BiDi and RTL support must be tested in terminals, shell commands, desktop widgets and application controls.
- System Manager: live KPI charts, process tree and safe process actions, native/compatibility status, environment and registry/config editors, and architecture/bit-width information. Bit-width UI must not imply runtime CPU mode switching unless the hardware/VM actually supports it.
- Exit gate: ABI/unit tests, driver probe tests, rollback tests, compiler smoke tests, RTL/BiDi visual tests and native process/session tests.

## Phase 4 — Node mesh, model exchange, mobile maintenance

- Use authenticated, opt-in peer connections with connect/disconnect controls, peer identity, trust state, transport status and a map/list view. Never silently expose services or share local data.
- Store model/driver metadata in a versioned JSON schema with provenance, hashes, compatibility labels, signatures where available, and rollback. Exchange model artifacts only after explicit consent and validation.
- Mobile flashing GUI must identify exact device/product/variant and firmware compatibility, verify image signatures/hashes, check battery/USB state, back up user data where supported, and require a final confirmation before writing.
- Do not bypass OEM authorization, bootloader locks, Verified Boot, FRP, or vendor security. Support only authorized unlock/flash flows and documented test devices.
- Exit gate: simulated-device tests, supported-device matrix, signed-image verification and recoverable failure tests; no real-device flashing is claimed without device evidence.

## Phase 5 — PDCA builds and runtime acceptance

For every change: Plan (scope and expected evidence) -> Do (isolated branch and implementation) -> Check (lint/unit/integration/build/QEMU) -> Act (fix failures and repeat). Record commit SHA, workflow run, artifact checksum and test logs.

Required target matrix:
- BIOS and UEFI: Live, Recovery terminal, Recovery GUI, Installer and Installed.
- Native QEMU/VM runtime: persistent PID 1, session/compositor, input, storage and network.
- Installer: real partition/filesystem operations only in disposable test disks; verify install, reboot and persistence.
- Recovery: execute a real repair/verification path and prove result.
- ISO: bootable media, manifest, checksums, BIOS/UEFI evidence and reproducible build metadata.

A successful compilation or browser preview is not a substitute for a boot test. A QEMU smoke test is not hardware certification. Do not label an artifact production-ready until all required target gates pass.

## Current audit snapshot

- Main-branch desktop compatibility, Aurora menu runtime, command manifest, Pages deployment and full-ISO/fullscreen validation workflows have successful runs recorded on 2026-12-15.
- Open candidate work includes PRs #350/#351/#399 (SVGA and Init media), #412 (standalone ISO/mobile tools), #414/#415 (smart-model audit/training), and other native integration PRs. Review/merge remains separate from this roadmap.
- Existing main head at audit: 214e1c2a2e65434be5258702a37f207bbd7e8d70.
- Local WSL, physical hardware and user-hosted QEMU state are not accessible through repository CI; collect their logs from the user's build host when those gates are required.

## Change control

Keep changes isolated in reviewable PRs. Do not merge unrelated or protected work. Never fabricate ISO images, screenshots, hardware results, driver support, command providers or production readiness.

## CI evidence update — 2026-12-15

- Structured ISO workflow run [49485994274](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49485994274) completed successfully. The job passed the builder CLI, target routing, platform registry, host hardware scanner/orchestrator, command registry, Aurora visual contract, boot/ISO tests, MBR/SF0/SF1 validation, GRUB2 ISO construction, boot-record inspection, ISO content smoke test, and Live/Installer/Recovery init ELF presence checks. The workflow uploaded artifact `chimera-structured-iso-613c940cff8774d14dd941b434339f92a44bd7cc` (653,665,687 bytes; Actions artifact digest `sha256:d1a3a1953215a25739d8ebd95d6c8e17edd65abe7227dc0c913c4ece995ee906`). Artifact is available from the workflow run's Artifacts section and remains subject to Actions retention.
- Desktop Compatibility CI run [49485994328](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/49485994328) completed successfully, including Aurora web-terminal, desktop controls/artwork, input/locale, native shell utility, C/C++ header, Python syntax and Java build checks.
- These are CI/build and ISO-content evidence only. They do not establish physical hardware compatibility, full native compositor/session acceptance, successful installation to a real disk, or a completed recovery repair. The published Live release and this workflow artifact must not be conflated.
