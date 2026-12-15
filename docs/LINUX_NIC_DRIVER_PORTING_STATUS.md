# Native Koronos NIC support and Linux source inventory

## Native drivers that are actually implemented

The freestanding x86-64 Koronos kernel contains a native networking implementation in `kernel/core/native_net.cpp` with its public interface in `kernel/include/chimera/native_net.h`.

| Adapter | Current implementation | Evidence / limits |
|---|---|---|
| Intel 82540EM / 82545EM / 82574 (E1000 family) | Native PCI/MMIO, DMA descriptor rings, RX/TX, MAC and link reporting | QEMU E1000 acceptance test is available; physical adapters still need validation |
| Legacy VirtIO-net PCI | Native legacy virtqueue RX/TX, MAC and link reporting | QEMU legacy virtio-net acceptance test is available; modern VirtIO PCI capability transport is not claimed |
| VMware VMXNET3 | PCI device recognition only | Not implemented; no packet I/O claim |
| Wi-Fi (Intel, Realtek, MediaTek, Qualcomm, Broadcom, Atheros) | Not implemented natively | Requires 802.11 management, firmware, regulatory, authentication/WPA and device-specific work |
| Other Ethernet families (Intel i210/igc/ixgbe, Realtek r8169/r8125, Broadcom, Mellanox, Marvell, USB NICs) | Not implemented natively | Linux upstream inventory only; no native packet driver claim |

The E1000 and legacy VirtIO implementations are native Koronos code, not Linux `.ko` modules. They include an Ethernet/ARP/IPv4/UDP path with DHCP and DNS acceptance checks. The gate script is `tools/runtime/check-koronos-native-net.sh`.

## Meaning of the Linux source inventory

`drivers/catalog/linux-upstream-nic-source-inventory.json` inventories upstream Linux Ethernet, wireless, and USB networking source directories. It remains a research/coverage index, not a port and not a driver binary bundle.

Linux kernel drivers are tightly coupled to Linux netdev, NAPI, DMA mapping, PCI/USB, IRQ, firmware-loader, cfg80211/mac80211 and kernel lifecycle APIs. They cannot be mechanically converted or loaded into the freestanding Koronos kernel. Each driver needs a deliberate port to the Koronos HAL and networking stack, with its own license and firmware review.

LinuxKoronos obtains broad NIC support from the Linux host kernel and its distribution modules/firmware. That path is separate from native Koronos.

## QEMU acceptance

Run:

```bash
tools/runtime/check-koronos-native-net.sh
```

The test boots the real freestanding kernel against QEMU user-mode networking with E1000 and legacy VirtIO-net, then checks that the kernel itself reports a MAC and link, transmits and receives frames, completes DHCP, resolves the gateway with ARP, and performs a DNS A query. The test emits per-adapter logs, a result summary and an ISO checksum under `build/koronos-native-net/`.

QEMU evidence is emulator evidence only. It does not substitute for testing physical NICs, PHYs, firmware, suspend/resume, reset, hotplug or Wi-Fi.

## Porting gates for additional devices

1. Pin an upstream Linux tag/commit and record SPDX license and firmware dependencies.
2. Implement and review the Koronos PCI/USB, BAR, DMA/IOMMU, IRQ, timer and device-lifecycle interfaces needed by that device.
3. Implement descriptor rings/queues, RX/TX, link/PHY state, reset, timeout, suspend/resume and hotplug.
4. Add exact PCI/USB IDs; never bind wildcard vendor/device IDs to a hardware driver.
5. Test with QEMU/emulators and then physical devices; capture packet I/O and negative-path evidence.
6. Mark a device native-supported only after the exact build/ISO hash and hardware test report are archived.

## Next implementation priorities

After preserving the existing E1000 and legacy VirtIO acceptance tests, port modern VirtIO PCI capabilities, then additional Ethernet families. Treat Wi-Fi as a separate subsystem project rather than labeling Linux wireless source directories as supported drivers.
