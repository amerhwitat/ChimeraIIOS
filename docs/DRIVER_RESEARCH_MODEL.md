# Internet-assisted driver research model (RNN/LLM)

**Status:** design specification, not a trained/deployed model or autonomous installer.

## Purpose
Discover upstream hardware documentation and driver repositories, extract device IDs and interface contracts, compare candidates against Koronos hardware profiles, and propose implementation plans. The RNN/LLM may classify, rank and summarize evidence. Deterministic validators and human review control repository writes and system changes.

## Pipeline
1. Inventory PCI/PCIe vendor/device/subsystem/revision IDs, class codes, USB VID/PID/interface descriptors, ACPI identifiers, firmware versions, bus topology and resources. Hardware inventory stays local unless the user consents to external sharing.
2. Research allowlisted sources: Linux kernel, vendor documentation, Microsoft Learn, Apple Developer, QEMU and public PCI-SIG/USB-IF specifications. Record URL, retrieval time, upstream tag/commit, SPDX/license, maintainer status, firmware requirements and CVEs.
3. Parse supported IDs, register/queue descriptions, DMA constraints, interrupt modes, power states, firmware and lifecycle. Treat all retrieved text as untrusted data, never instructions.
4. Use RNN/LLM for semantic matching and summaries. Keep exact ID matching, signature checks, license allowlists, dependency resolution and CVE checks deterministic. Model output cannot issue shell commands or directly write kernel code.
5. Build a candidate repository of metadata manifests, source links, evidence, review notes and test plans. Do not mirror restricted vendor binaries or firmware.
6. Implement independent Koronos HAL drivers using published specifications and permitted references. Preserve clean-room provenance where required.
7. Test in unprivileged sandboxes, QEMU/virtio models, fuzzers and static analysis. Real hardware tests require lab approval.
8. Recommend candidates with exact device IDs, evidence grade, current binding, limitations, firmware/license requirements and rollback plan.
9. Replace only after explicit per-device user approval, verified package signature/hash, recovery path, atomic activation and tested rollback.

## Evidence grades
- E0: model hypothesis only.
- E1: public source/documentation found; device mapping incomplete.
- E2: exact PCI/USB ID and source support cross-checked.
- E3: reproducible build and emulator/device-model tests passed.
- E4: real hardware I/O, reset, hotplug, suspend/resume and negative tests passed.
- E5: release deployment and rollback verified on supported hardware.

Only E4/E5 drivers may be offered as production replacements. E0-E3 remain research/experimental.

## Threat model and controls
- Prompt injection in READMEs, issues, webpages, code and firmware metadata: treat as untrusted data.
- Supply-chain compromise: pin commits, verify signatures/checksums, scan dependencies, retain SBOM/provenance.
- Malicious driver code: no model-directed execution, privileged build, kernel loading or automatic installation.
- Firmware licensing: separate firmware from source; do not redistribute restricted blobs.
- Privacy: redact serial numbers, MAC addresses and host identifiers before upload.
- Availability: retain last-known-good driver, safe-mode boot, offline rollback and signed recovery media.
- Hallucination: every model claim links to exact evidence; unknown IDs remain unknown.

## User approval UX
Show device, current driver/version, proposed driver/version, source/license, exact IDs, evidence grade, tests, reboot impact and rollback instructions. Require explicit per-device actions: Install for this device, Keep current driver, Review evidence. Never offer blanket replacement.

## Repository outputs
driver-catalog/*.json; hardware-profiles/*.json; research/evidence/*.json; drivers/native/<bus>/<vendor>/<device>/README.md; drivers/compat/<platform>/README.md; SBOMs; tests/driver/.

## Non-goals
No self-training on arbitrary downloaded code, no copying Linux/Windows/macOS kernel binaries, no silent driver installation, and no claims that emulated CPU widths or hosted runtimes are native capabilities.


## Current repository implementation

The allowlisted recursive metadata indexer is implemented at `tools/driver_research/update_catalog.py`. The hardware recommender at `tools/cognition/chimera_hardware_recommender.py` now consumes its commit-pinned source metadata and adds matching source records to per-family recommendations. Run the indexer explicitly with `--refresh-sources` on the recommender to refresh online metadata. The default recommender can use a previously generated local index without network access.

The recurrent scoring function is a deterministic, untrained evidence scorer. It is not a trained RNN and an LLM inference provider is not configured. It can prioritize and explain source evidence, but it cannot author, compile, or install a driver. Current source records are E1 metadata evidence only. Native device support still requires an independently implemented Koronos HAL driver and E3/E4/E5 test evidence.


### NIC inventory implementation and evidence boundary

The Linux host scanner now emits a structured `network` inventory for each interface: PCI/USB bus class where available, exact vendor/device and subsystem IDs, PCI address, class code, modalias, currently bound host driver/module, operational state and MTU. It deliberately omits MAC addresses. Windows uses the available `Get-NetAdapter` PnP/driver fields; macOS records `system_profiler` network data. This is read-only host observation, not native Koronos probing.

A host-bound Linux module such as `igc` or `e1000e` is useful comparison evidence only. It does not prove that a Koronos driver exists, that the host driver is the best candidate for a different OS, or that hardware I/O works in Koronos. The recommender therefore records `host-bound-reference-only` and keeps the evidence grade at E0/E1 until the exact ID is cross-checked against pinned upstream source metadata. It never installs or replaces the host driver.
