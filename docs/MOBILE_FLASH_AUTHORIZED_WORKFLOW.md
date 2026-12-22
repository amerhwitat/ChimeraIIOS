# Mobile firmware maintenance and data-preserving upgrade boundary

The desktop flash utility is an owner-authorized maintenance tool. It may enumerate a connected device through supported ADB/Fastboot or vendor transports, read model/product/build/bootloader facts, match an exact-device manifest, verify image hashes and approved signatures, construct a device-specific image only when all required source inputs are available, and prepare a data-preserving upgrade plan.

## Required safety gates

- Require an explicit device serial and exact product/codename match.
- Require exact hardware revision and partition-layout compatibility.
- Verify every image SHA-256 and the applicable OEM/vendor signature.
- Preserve userdata, metadata, persist and FRP partitions; never write them as part of an OS upgrade.
- Require an owner-authorized bootloader state and vendor-supported transport.
- Make backups and verify their contents before any operation that may erase user data.
- Show a dry-run plan, partition diff and rollback/recovery path before writing.
- Stop safely when the OEM authorization, secure boot or bootloader policy does not permit the requested operation.

## Not supported

The tool does not bypass OEM authorization, bootloader locks, Android Verified Boot, FRP, device-owner controls or anti-theft protections. It does not guess partition layouts or flash a generic image to an unverified device. A locked device remains locked until its owner completes the OEM-supported unlock/authorization procedure.

## Contacts and application preservation

A data-preserving upgrade is only possible when the device's supported upgrade path permits it. Contacts should be exported or synchronized using the device's supported account/contact export mechanisms. App packages and app-private data are not universally portable across Android versions, vendors, signing keys or ABI changes; the tool must not promise their preservation. It should back up accessible shared storage and supported application exports, report items it cannot back up, and require explicit user acceptance before an operation that may erase data.

## Build and packaging

ChimeraIIOS provides a separate mobile GUI/build pipeline under tools/mobile and mobile/flash. OctavianOS carries the same tool in its vendored Chimera source. LinuxKoronos provides a hosted Tk GUI under mobile-maintenance and a separate build-gui.sh. These are buildable source paths; a release artifact or successful device flash must be evidenced by the relevant workflow and a physical-device test, not inferred from source presence.
