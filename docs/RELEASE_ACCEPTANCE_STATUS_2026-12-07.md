# Release acceptance status — 2026-12-07

This is an evidence ledger, not a release certification. A CI pass, hosted runtime, browser preview, or build artifact does not establish native Koronos production acceptance.

## Source and build evidence

- Inspected source commit: `4a0e8d2ae5ce663d880a7e137cde674713ac1904`.
- All-editions workflow run [47876819528](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876819528): completed successfully. Six edition artifacts were published (CVEL, Edge, Mobile, IoT, Server, Desktop). These are edition build artifacts, not proof of native Koronos boot or installation.
- Full ISO workflow run [47876818893](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876818893): completed successfully. It produced a bootable ISO 9660 image, approximately 3.1 GiB, and published the `chimera-ii-os-live-installer` artifact (1,255,273,322 bytes).
- **ISO SHA-256:** `dc369686d22e59e3e834625ddac89c3887c7c67dedb9c74ca95e4a23c725b6ae`. The workflow ran `sha256sum -c` against the generated ISO checksum file and reported `OK`.
- **Uploaded artifact ZIP SHA-256:** `c1bcf7103d9cf2a1168fb3d951e95939037752db2daf6ad070fa9c4b5a8424a9`. This is the Actions artifact archive digest, not the ISO image digest.
- Native desktop suite, repository validation, UI control contract, Arabic desktop compatibility and full compile checks passed on the inspected commit.
- The ISO workflow extracted and checked required target files, but the Live, Installer and Recovery target manifests each reported `production_ready=false`. The workflow explicitly reported: production release blocked. Production certification evidence was absent.

## Acceptance blockers — not accepted

- Native Koronos PID 1 residency, production scheduler/context switching, preemption, SMP and process lifecycle.
- Production VFS, persistent storage and filesystem acceptance.
- Native BIOS/UEFI boot-to-Live, Installer, Recovery and installed-OS desktop handoff.
- Captured native Koronos graphical-session screenshot.
- Arabic/English font binaries plus native shaping, bidi rendering and taskbar language switching; browser RTL preview is not acceptance.
- Native NIC, display and audio drivers validated on physical hardware, including safe rollback.
- Complete compiler/runtime integration for Java, C/C++, Perl, Python and .NET.
- System-manager live KPI/process-tree controls, shared RNN/LLM node exchange and full application integration.
- Transactional dual-/multi-boot installation, preservation and rollback.
- Physical VoiceConnect peers and TURN-only acceptance are separate tests.

## Release gate

The ISO build is successful, but the ISO is **not production-certified**. Do not publish it as a production release or infer hardware support from CI. Close each blocker only with reproducible logs, immutable artifact hashes, relevant BIOS/UEFI boot and install traces, and physical-device evidence.

## Build invocation

The documented Docker-skip mode must remain available for ISO-only workflows. A Docker image build is not a prerequisite when the required builder image already exists; missing prerequisites must fail clearly rather than silently changing the build path.
