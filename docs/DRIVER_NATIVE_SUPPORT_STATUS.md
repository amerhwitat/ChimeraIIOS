# Native Koronos driver support status

Audit date: 2026-12-15. This is a source-level status matrix, not a physical-hardware certification.

| Area | What is present in source | What is not yet accepted |
|---|---|---|
| PCI / hardware discovery | Native networking code contains PCI configuration-space discovery; the driver registry calls the hardware enumeration interface. The host scanner separately inventories PCI/USB devices on Linux, Windows and macOS. | The host scanner is not a Koronos kernel driver. A complete native PCI inventory test across physical hardware is not recorded. |
| Ethernet | `kernel/core/native_net.cpp` contains freestanding E1000-family and legacy virtio-net paths plus Ethernet/ARP/IPv4/UDP, DHCP and DNS logic. | This does not establish support for arbitrary physical NICs, modern virtio feature sets, Wi-Fi, Bluetooth or all DMA/IOMMU configurations. The QEMU network test matrix is narrower than a physical-device qualification matrix. |
| Generic PCI / virtio descriptors | `kernel/drivers/builtin/pci-generic.cpp` and `virtio.cpp` declare device-family metadata. | `kernel/core/driver.cpp` deliberately refuses to bind a descriptor without a real `probe` callback. The generic and virtio metadata entries are not proof of a bound driver. |
| Display | GRUB's SVGA 800×600 mode and staged PNG frame sequence provide a boot-visual fallback. `pc-display.cpp` registers a generic VGA descriptor. | The generic VGA descriptor has no hardware probe callback; no production Koronos DRM/KMS, GPU acceleration, multi-monitor or runtime display-mode driver is certified. GRUB artwork is not a runtime display driver. |
| Audio | `drivers/audio-driver-manifest.json` catalogs Linux audio modules and userspace packages. | It is a Linux compatibility/reference catalog, not a native Koronos HDA/USB-audio driver. No native audio playback/capture acceptance is recorded. |
| USB / HID / peripherals | The host scanner can inventory USB devices; existing boot input work includes a bounded PS/2 keyboard path. | No general native USB host controller, USB HID, touchpad, Bluetooth, webcam or audio-peripheral driver set is certified. |
| Driver rollback | `drivers/python/driver_rollback.py` stores atomic known-good metadata, verifies package hashes and requires explicit approval plus an injected adapter callback. | It does not load/unload kernel modules or switch a real native binding. Actual privileged rollback remains disabled until the Koronos adapter is implemented and hardware-tested. |

## Binding invariant

A driver descriptor is inventory metadata until it has an exact transport/device match and a non-null probe callback. Probe failure must never be reported as a successful binding. Driver replacement must stage and verify the package, require per-device approval, and retain an offline known-good recovery path.

## Release gates

1. Add exact vendor/device/subsystem IDs and a real probe callback for each supported device.
2. Validate BARs, DMA/IOMMU policy, interrupts, reset, hotplug and power-management behavior.
3. Run deterministic emulated-device tests, then a named physical hardware matrix.
4. Exercise failure injection and rollback through a capability-authorized native adapter.
5. Publish only the device/firmware/kernel combinations that have E4/E5 evidence.

Until these gates pass, generic descriptors, Linux package catalogs and host inventory output must not be described as production Koronos-native drivers.
