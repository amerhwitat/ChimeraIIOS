# Signed driver catalog and rollback contract

Catalog records must include PCI/USB IDs and revisions, driver/version, Koronos HAL ABI range, upstream immutable commit, source SHA-256, SPDX license, firmware dependencies and licenses, build-recipe digest, test report, architectures, detached signature and trusted-key fingerprint, OS minimum, incompatibilities and security advisories.

## Online ingestion
1. HTTPS allowlist only; reject unapproved redirects.
2. Pin immutable upstream commits; floating branches are not releases.
3. Verify archive hash and detached signature against an out-of-band trusted key.
4. Validate source provenance, SPDX license and firmware redistribution rights.
5. Build in a disposable sandbox; run static analysis, ABI checks, emulator and hardware tests.
6. Publish a signed catalog snapshot. The RNN/LLM may summarize and rank entries but cannot set trust, execute packages or approve installation.

## User approval and rollback
Show exact hardware IDs, current and candidate versions, origin, license, signing fingerprint, test evidence, downtime and rollback target. Require per-device confirmation. Preserve previous binding and a recovery path. If link, packet, DMA or interrupt health checks fail, restore the previous binding and record the failure. Never silently replace a driver or fall back to unsigned code.

Status values: host-driver (not native Koronos), candidate (unqualified), built (compiled but not hardware-qualified), qualified (passed named hardware/VM tests), active (selected by the driver manager).

Linux modules, Windows NDIS binaries and macOS DriverKit extensions are not binary-compatible with Koronos. Port documented behavior under the source license; do not copy proprietary source or binaries.
