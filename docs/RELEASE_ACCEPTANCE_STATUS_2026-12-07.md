# Release acceptance status — 2026-12-07

This is an evidence ledger, not a release certification. A CI pass, hosted runtime, browser preview, or build artifact does not establish native Koronos production acceptance.

## Source and build evidence

- Inspected source commit: `4a0e8d2ae5ce663d880a7e137cde674713ac1904`.
- All-editions workflow run [47876819528](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876819528): completed successfully. Six edition artifacts were published (CVEL, Edge, Mobile, IoT, Server, Desktop). These are edition build artifacts, not proof of native Koronos boot or installation.
- Full ISO workflow run [47876818893](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876818893): still in progress at inspection. A target-userspace-traces artifact exists; no completed full-ISO acceptance result or release checksum was verified.
- Native desktop suite, repository validation, UI control contract, Arabic desktop compatibility and full compile checks passed on the inspected commit.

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

Do not mark production-ready, publish a certified ISO, or infer hardware support from these CI results. Close each blocker only with reproducible logs, immutable artifact hashes, relevant boot/install traces, and physical-device evidence.

## Build invocation

The documented Docker-skip mode must remain available for ISO-only workflows. A Docker image build is not a prerequisite when the required builder image already exists; missing prerequisites must fail clearly rather than silently changing the build path.
