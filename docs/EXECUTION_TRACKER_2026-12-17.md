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


## Evidence refresh — 2026-12-17

### Koronos CPL3 smoke acceptance

OctavianOS run [50016031053](https://github.com/amerhwitat/OctavianOS/actions/runs/50016031053) completed successfully for all six BIOS/UEFI × Live/Installer/Recovery smoke-init combinations. The logs prove a kernel-owned nonzero PID 1, CPL3-originated INT 0x80 acknowledgement, the target-specific userspace-ready write, syscall return to ring 3, and persistent PID 1. The hostile no-syscall timeout-abort probe passed in the three BIOS jobs; it was skipped in the three UEFI jobs. This is kernel smoke-init acceptance, not production desktop, installer transaction, or recovery/repair acceptance.

The OctavianOS native ISO candidate workflow [50016030866](https://github.com/amerhwitat/OctavianOS/actions/runs/50016030866) succeeded. The artifact includes a BIOS/UEFI-capable candidate ISO, SHA-256 file, boot report and E1000/VirtIO packet-I/O evidence. ISO SHA-256: `1974ca68d80516fcad0a7238122587d8f095b07c0c7046107f78bf3e7e6041ff`. The artifact is a candidate, not a production release.

### ChimeraIIOS

ChimeraIIOS run [50012272323](https://github.com/amerhwitat/ChimeraIIOS/actions/runs/50012272323) successfully built and uploaded the large Live/Installer ISO artifact. However, the production-readiness manifest gate explicitly rejected Live, Installer and Recovery as probe-only or carrying unresolved limitations. The separate canonical clean-state build job was interrupted by a runner shutdown (exit 143) and is being retried. The uploaded ISO must not be labelled a production-certified three-target release.

### LinuxKoronos

The latest Linux builder run [50008288557](https://github.com/amerhwitat/LinuxKoronos/actions/runs/50008288557) passed CMake, CTest, host-runtime smoke, desktop GUI contract, browser preview, and package creation. It produces a Linux-hosted runtime package and host executable, not a freestanding Koronos OS ISO. A prior hosted-runtime live-media artifact exists, but it does not change this repository's declared Linux-kernel-hosted architecture boundary.

### Website deployment

The Chimera GitHub Pages workflow validates the static web tree, but its deploy job is skipped when GitHub Pages is not enabled for the repository. The PR bot reports a Vercel preview deployment as Ready at `https://chimera-iios-git-execution-cross-os-deliver-7b8891-chimera-iios.vercel.app/`; the Netlify preview was still processing when checked. These are preview deployments, not proof of a production website repair, and the preview URL was not accessible through the available browser fetch. No connected WordPress site is available in WPWriter, and the external demo source snapshots listed in `docs/DEMO_SITES.md` were not available for inspection. Production website repair/verification therefore still needs the actual site URL/source and a production deployment target.

### Remaining release blockers

- Real AP startup, per-CPU state/stacks, cross-CPU dispatch and concurrent SMP tests remain unimplemented; Koronos deliberately reports one scheduler CPU.
- Production Live desktop/session, Installer disk-write/reboot, and Recovery/repair behavior remain unaccepted.
- The requested W2K-ASM corpus is still not present in the accessible library/repository; do not claim W2K-derived integration.
- Complete desktop/driver integration and three independently verified OS release images remain outstanding.
- Website repairs need the exact production URL/source and a working deployment target.
