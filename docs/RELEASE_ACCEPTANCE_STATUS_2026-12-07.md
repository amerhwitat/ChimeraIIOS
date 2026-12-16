# Release acceptance status — 2026-12-07

This is an evidence ledger, not a release certification. A CI pass, hosted runtime, browser preview, or build artifact does not establish native Koronos production acceptance.

## Source and build evidence

- Inspected source commit: `4a0e8d2ae5ce663d880a7e137cde674713ac1904`.
- All-editions workflow run [47876819528](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876819528): completed successfully. Six edition artifacts were published (CVEL, Edge, Mobile, IoT, Server, Desktop). These are edition build artifacts, not proof of native Koronos boot or installation.
- Earlier full ISO workflow run [47876818893](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47876818893): ISO SHA-256 `dc369686d22e59e3e834625ddac89c3887c7c67dedb9c74ca95e4a23c725b6ae`.
- Latest PR validation/structured ISO run [47880598632](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47880598632): completed successfully and published artifact [16087437061](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/47880598632/artifacts/16087437061).
- **Latest ISO SHA-256:** `f2a60365491ab0aa93d8e3824ae254641583b6baa5c8eaf5f2bf925e9531a3c7`. The same workflow ran `sha256sum -c` and reported `OK`.
- **Latest uploaded artifact ZIP SHA-256:** `cfc4b95504b7e4630cf15f8c533ae88e6cfda9ee6e695f5cf85e1f40ea593156`. This is the Actions archive digest, not the ISO image digest.
- Latest target manifest hashes: Live `a5fcfb66eae1063d5c14e6aa8f762342cdba33f64fec012925ba2a0d2f1eb1c7`; Installer `80a2197404e68052cb17a863ea2c73da0b8d83512daa9e91e560c99bc7146611`; Recovery `2028d5906fe954706367d9ae5d989fb548a461c688560989efce24e037332445`. All three explicitly report `production_ready=false`; their staged ELF checks are probe-only.
- Latest structured ISO workflow passed its build, checksum and artifact upload steps. This is not six-case BIOS/UEFI production acceptance.
- Native desktop suite, repository validation, UI control contract, Arabic desktop compatibility and full compile checks passed on the inspected source baseline.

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
