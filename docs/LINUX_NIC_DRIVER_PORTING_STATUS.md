# Linux NIC driver porting status

## What this inventory means

`drivers/catalog/linux-upstream-nic-source-inventory.json` inventories the upstream Linux Ethernet, wireless, and USB networking source trees. It is a research/coverage index, not a port and not a driver binary bundle.

Linux kernel drivers are tightly coupled to Linux netdev, NAPI, DMA mapping, PCI/USB, IRQ, firmware-loader, cfg80211/mac80211 and kernel lifecycle APIs. They cannot be mechanically converted or loaded into the freestanding Koronos kernel. Each driver needs a deliberate port to the Koronos HAL and networking stack, with its own license and firmware review.

## Current native Koronos status

- The built-in VirtIO NIC entries in `kernel/drivers/builtin/virtio.cpp` are inventory descriptors without probe callbacks; they are not functioning NIC drivers.
- The generic PCI network descriptor is not a packet driver.
- No listed upstream Linux NIC driver is certified as Koronos-native by this inventory.
- LinuxKoronos obtains working NIC support from the Linux host kernel and its distribution modules/firmware. That path is separate from native Koronos.

## Porting gates

1. Pin an upstream Linux tag/commit and record SPDX license and firmware dependencies.
2. Implement and review the Koronos PCI/USB, BAR, DMA/IOMMU, IRQ, timer and device-lifecycle interfaces needed by that device.
3. Implement descriptor rings/queues, RX/TX, link/PHY state, reset, timeout, suspend/resume and hotplug.
4. Add exact PCI/USB IDs; never bind wildcard vendor/device IDs to a hardware driver.
5. Test with QEMU/emulators and then physical devices; capture packet I/O and negative-path evidence.
6. Mark a device native-supported only after the exact build/ISO hash and hardware test report are archived.

## Initial priority

Start with VirtIO-net for QEMU acceptance, then Intel e1000e/igb/igc and Realtek r8169. Add Wi-Fi only after the native network stack has stable 802.11 management, regulatory and WPA integration.
