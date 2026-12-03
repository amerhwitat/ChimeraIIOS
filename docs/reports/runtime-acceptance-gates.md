# Runtime acceptance gates: SMP, installer/recovery, and ISO chain

This report records real QEMU runtime evidence produced by the in-tree gates.
It is not a roadmap: every token below was read from a retained debugcon or
serial log, and every image hash identifies the artifact that was booted.

Base revision: `f02e606` plus the SMP xAPIC fallback and gate changes in the
same change set as this report. Host: WSL2 Ubuntu, QEMU `qemu-system-x86_64`,
`isa-debugcon.iobase=0xe9`.

## 1. Real AP startup and two-CPU overlap

Gate: `tools/runtime/check-koronos-smp.sh`

Two QEMU CPU models were exercised to cover both local-APIC paths:

| CPU model | APIC path | Result | Artifact |
| --- | --- | --- | --- |
| `max` | x2APIC MSR | PASS | `build/koronos-smp/result.txt` |
| `qemu64` | xAPIC MMIO fallback after x2APIC AP timeout | PASS | `build/koronos-smp/result.txt` |

The `qemu64` run is the regression that matters for the fallback: the kernel
first advertises `[SMP ] using x2APIC MSR interface`, the AP never comes
online, and the retry prints `[SMP ] using xAPIC MMIO fallback` before the
same gate passes.

Recorded `result.txt` (qemu64 run):

    PASS: Koronos x86_64 real-AP startup/two-CPU overlap gate
    QEMU_EXIT=124
    ISO_SHA256=0b160b8456a90316264734e239c5be0090a2faf3d10059505345158da6bd38ed
    BSP_APIC_ID=0
    AP_APIC_ID=1
    AP_ONLINE=1
    OVERLAP_SAMPLES=256
    AP_SAW_BSP_ROUNDS=256
    TSC_OVERLAP=1

Interpretation: the BSP starts the AP through real INIT/SIPI IPIs, both CPUs
report distinct local-APIC IDs, the AP observes all 256 BSP rounds while its
TSC advances, and `[SMP ] SELFTEST PASS` is emitted. `QEMU_EXIT=124` is the
intentional timeout after the PASS tokens; the gate treats it as success.

Not yet proven for SMP promotion: a dedicated lock/atomic stress suite and a
cross-CPU wakeup/IPI conformance test. `real-smp` therefore remains
`not-verified` in `docs/validation/capability-evidence.json`, with this report
attached as AP-startup evidence.

## 2. Installer, installed root, recovery and verify

Gate: `tools/runtime/check-koronos-install-recovery.sh`

Four boots share one 8 MiB virtio-blk disk (`build/koronos-install-recovery/disk.raw`).
Each boot is selected by the Multiboot2 module cmdline
`koronos-install-stack mode=<phase>` and runs the real
`kernel/core/install_recovery.cpp` backend, not a report-only payload.

| Boot | Phase | QEMU exit | Required tokens (all present) |
| --- | --- | --- | --- |
| 1 | installer | 0 | journal write, journal commit, installed root written, handoff next=installed, reboot |
| 2 | installed | 0 | installed-root handoff, root mounted, root marker, crash simulation, handoff next=recovery, reboot |
| 3 | recovery | 0 | journal rollback, superblock repair, filesystem repair, handoff next=verify, reboot |
| 4 | verify | 124 (intentional) | root verify, rollback verify, repair verify, final gate pass |

Recorded `build/koronos-install-recovery/result.txt`:

    PASS: Koronos x86_64 native installer/installed-root/recovery gate
    INSTALLER_QEMU_EXIT=0
    INSTALLED_QEMU_EXIT=0
    RECOVERY_QEMU_EXIT=0
    VERIFY_QEMU_EXIT=124
    JOURNAL_WRITE=1
    JOURNAL_COMMIT=1
    INSTALLED_HANDOFF=1
    ROLLBACK=1
    FILESYSTEM_REPAIR=1
    FINAL_VERIFY=1

The three reset phases exit by themselves because QEMU runs with
`-no-reboot`; the verify phase intentionally stays resident after printing the
final token and is stopped by the 300 s timeout.

## 3. Production ISO matrix and install-stack chain

Two harnesses consume one immutable production ISO and bind every result to
its SHA-256:

- `tools/runtime/iso-six-case-matrix.py` boots the Live, Installer
  Environment and Recovery menu entries on BIOS and UEFI with real PS/2 key
  events and requires target readiness markers.
- `tools/runtime/iso-install-stack-chain.py` boots the four native install
  entries (`native-installer`, `native-installed`, `native-recovery`,
  `native-verify`) from the same ISO with one persistent virtio-blk disk, so
  installer writes, installed-root handoff, rollback and repair are proven
  against the published image rather than four per-phase gate ISOs.

The production GRUB menu now declares those four entries after the existing
targets, and `boot/iso/build-iso.sh` stages the four phase selectors under
`/boot/koronos/`. The Installer/Recovery matrix entries remain the
contract-checked report environments; the chain entries are the real
disk-writing path. The distinction is intentional and is never collapsed in
acceptance reporting.

Results for the exact rebuilt ISO are appended below by the ISO run that
produced `build/iso/chimera-ii-os.iso`. A case that is skipped (for example
UEFI without OVMF) is reported as `SKIPPED`, never as `PASS`.
