# Koronos hardware profiles and safe driver binding

Profiles are declarative metadata and do not load drivers by themselves.

Required fields: stable profile ID/schema version; bus type; vendor/device/subsystem/revision IDs and class code; BAR/MMIO/IO-port and IRQ/MSI/MSI-X resources; DMA width and IOMMU state; firmware name/version/hash/license; capabilities and negotiated link; current driver/version/provenance/evidence/binding; candidate drivers with exact ID matches; dependencies and limitations; last-known-good driver and rollback package.

## Binding lifecycle
unbound -> candidate -> reviewed -> approved -> staged -> active -> verified.
Failure at any stage returns to last-known-good or unbound. No automatic firmware changes or disk formatting.

## Replacement transaction
1. Snapshot current binding and preserve old package.
2. Verify signature, hash, license, device match and dependencies.
3. Stage new driver without binding it.
4. Require explicit user approval for this exact device and package.
5. Activate at controlled reboot or safe hotplug boundary.
6. Verify initialization, link, packet RX/TX, reset, errors and stability.
7. Commit only after health checks; otherwise boot safe mode and restore old binding.

## CPU architecture profiles
Distinguish physical CPU capabilities from emulated ISA and compiler target triples. A 64-bit CPU cannot be changed into an N-bit physical processor by a desktop setting. Users can select supported execution targets, emulators or cross-compilation targets, accurately labelled.
