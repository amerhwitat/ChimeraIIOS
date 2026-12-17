# Cross-OS execution tracker — 2026-12-17

## Scope

This tracker coordinates delivery across ChimeraIIOS, OctavianOS/Koronos, and LinuxKoronos. It is an execution ledger, not a claim that the listed features are complete.

## W2K-ASM source gate

The repository manifest identifies the requested library source as `Library /code/W2K-ASM.txt`. The current checked repository tree contains the import guide and importer, but not `W2K-ASM.txt` or `Notepad.txt.pdf`. The current conversation file search also found only the pasted requirements document, not the assembly corpus or PDF.

Do not claim a complete source review or port until the exact library artifact is made available to the build workspace. Once supplied:
1. inventory files/routines, architecture, provenance and licence;
2. separate historical/proprietary material from independently implementable engineering concepts;
3. implement clean-room equivalents only where permitted and technically justified;
4. add architecture-specific tests and record source-to-test traceability.

## Workstreams and acceptance evidence

| Workstream | Required evidence |
|---|---|
| Kernel/userspace | Real ring-3 init, process lifecycle, syscall return, PID 1 supervision, SMP and memory-safety tests |
| Drivers | Hardware identification, driver binding, generic fallback, device tests and rollback |
| Desktop | Native session claim, compositor/input/window tests, six named profiles, RTL/BiDi tests |
| Applications | System Manager, VoiceConnect P2P, terminals/toolchains and ISO/mobile tools with integration tests |
| Mobile maintenance | Device identification, backup/restore and OEM-authorized flashing; never bypass device security |
| Release | Reproducible BIOS/UEFI builds, Live/Installer/Recovery/Installed acceptance, hashes and artifacts |
| Websites | Preview smoke tests, broken-route checks, asset validation and deployment evidence |

## Current verified blockers

- OctavianOS userspace acceptance run `49989921258` built the kernel, initramfs payloads and target ISO, but all target/firmware jobs failed at the user-originated init acknowledgement/readiness gate. The log reaches kernel readiness and bootstrap task registration but does not establish a genuine CPL3 PID 1.
- The OctavianOS init source includes a CPL3 acknowledgement routine, but the acceptance workflow's actual target ELF is built from the freestanding `kernel/tests/user_init_smoke.c` payload. The end-to-end admission/entry/INT 0x80/syscall path must be traced and fixed; do not insert synthetic markers.
- Native desktop parity, production device drivers, full VoiceConnect P2P, complete compiler suite, Arabic shaping/BiDi, and fresh target-specific release evidence remain unverified.

## Plan / Do / Check / Act

1. Reproduce the failing CI matrix and preserve boot logs.
2. Trace the selected init ELF from Multiboot2 module classification through ELF mapping, CR3 switch, ring-3 entry, DPL3 acknowledgement and syscall return.
3. Fix the earliest demonstrated fault; add focused unit/QEMU regression coverage.
4. Repeat BIOS and UEFI tests for Live, Installer and Recovery.
5. Integrate only evidence-backed features into the three repositories.
6. Build release artifacts only after all required gates pass; publish checksums and test reports alongside artifacts.

## Security boundary

The mobile tool may identify devices, back up data, construct vendor-compatible packages, and flash only through supported OEM-authorized paths. It must not bypass bootloader authorization, Verified Boot, FRP, or other anti-theft controls.
