# Generic driver integration and porting matrix

**Status:** candidate inventory and porting contract. This document does not claim that any listed driver is already built, enabled, or production-supported by Koronos.

## Driver policy

- Use generic, well-documented device-class and virtual-hardware drivers first; add vendor-specific drivers only for identified hardware and a maintained upstream implementation.
- Pin upstream source revision, license, firmware requirements, configuration, and security fixes.
- Keep kernel driver code, firmware blobs, and userspace libraries separate. Do not assume that a Linux kernel module can be loaded by Koronos.
- Port the hardware protocol and driver state machine behind Koronos HAL, PCI/USB, DMA, interrupt, memory, and device-lifecycle contracts.
- Require bounds checks, DMA/IOMMU policy, interrupt teardown, reset/recovery, hotplug, and fault-injection tests.
- Firmware must be separately licensed, hashed, and sourced from a vendor-approved distribution channel.
- Unknown devices stay unbound or use a safe generic fallback; never claim hardware acceleration from a catalog entry.
- LinuxKoronos delegates hardware support to the running Linux host kernel. Its host adapter must report host-backed drivers as host-backed, not Koronos-native.
- OctavianOS and ChimeraIIOS must report each driver as host-backed, compatibility, experimental, or native, with evidence.

## Candidate driver families

| Device family | Generic/reference candidates | Priority | Koronos port requirements | Status |
|---|---|---:|---|---|
| PCI discovery | PCI configuration-space enumeration; class/subclass matching | P0 | PCI config access, BAR mapping, IRQ routing, resource ownership | candidate-not-ported |
| Virtual NIC | virtio-net, e1000, rtl8139 (emulator/lab) | P0 | virtio transport, descriptor rings, DMA, interrupts, packet queues | candidate-not-ported |
| Common physical NIC | Intel e1000/e1000e; Realtek r8169 family | P1 | device-ID table, DMA, PHY/link management, RX/TX, firmware where required | candidate-not-ported |
| Wi-Fi | mac80211/cfg80211 concepts; device-specific Intel/Realtek/Atheros upstream drivers | P2 | 802.11 management, regulatory domain, firmware loader, WPA supplicant integration | research-only |
| Display fallback | UEFI GOP; VBE; QEMU/Bochs VGA | P0 | framebuffer mapping, pixel formats, mode query, bounds-checked blit | candidate-not-ported |
| Virtual GPU | virtio-gpu; QEMU stdvga | P1 | virtio queues, scanout, resource lifecycle, fences, display hotplug | candidate-not-ported |
| Physical GPU | DRM/KMS driver families and Mesa userspace as references | P3 | per-vendor memory manager, command submission, reset, firmware and signed userspace | research-only |
| Audio | Intel HD Audio; AC'97; USB Audio Class; virtio-snd | P1 | codec discovery, DMA rings, mixer, sample formats, hotplug | candidate-not-ported |
| Storage | virtio-blk; AHCI/SATA; NVMe | P0 | block queues, DMA, flush/FUA, timeout/reset, partition discovery | candidate-not-ported |
| USB storage | USB Mass Storage BOT; UAS | P1 | xHCI/EHCI host controller, SCSI translation, reset and recovery | candidate-not-ported |
| USB host | xHCI first; EHCI fallback | P1 | ring/event handling, DMA, device enumeration, hub and port lifecycle | candidate-not-ported |
| Input | USB HID keyboard/mouse; PS/2 keyboard/mouse | P0 | HID report parsing, keymaps, pointer events, focus and hotplug | partial-reference |
| Serial/debug | 16550 UART; virtio-console | P0 | IRQ/polling modes, ring buffers, TTY/PTY integration | candidate-not-ported |
| Timers | HPET, ACPI PM timer, PIT, APIC timer | P0 | clocksource/clockevent abstraction, monotonic time, calibration | partial-reference |
| Power/firmware | ACPI tables and UEFI runtime interfaces | P1 | validated table parsing, power state and reboot contracts | candidate-not-ported |

## Upstream source selection

Linux source is a reference for hardware behavior and device IDs, not a drop-in Koronos driver ABI. Candidate upstream source families include the Linux kernel drivers for virtio, e1000/e1000e, r8169, AHCI, NVMe, xHCI, USB HID, HDA, and DRM/KMS. For each selected driver, record the exact upstream tag/commit and SPDX license, inspect firmware dependencies, and port only after the Koronos HAL contract is stable.

## Release gates

A driver becomes **native-supported** only after:
1. Source and license review plus reproducible build.
2. Hardware or emulator device identification and resource allocation.
3. Real device I/O (not a stub or synthetic readiness flag).
4. DMA/interrupt, reset, timeout, hotplug and negative-path tests.
5. Runtime evidence tied to the exact ISO hash and target firmware.
6. No unresolved memory-safety or privilege-boundary findings.

A driver becomes **host-backed** in LinuxKoronos only after host discovery and integration tests demonstrate the Linux host actually provides the device. Host-backed support must remain explicitly distinct from native Koronos support.

## Linux upstream source pointers

These are reference implementations and documentation, not drop-in Koronos drivers. Inspect the selected revision's SPDX headers and dependencies before porting:

- Linux VirtIO GPU Kconfig and DRM driver: https://github.com/torvalds/linux/tree/master/drivers/gpu/drm/virtio
- Linux e1000e NIC driver: https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/intel/e1000e
- Linux Realtek r8169 NIC driver: https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/realtek
- Linux AHCI/SATA driver: https://github.com/torvalds/linux/tree/master/drivers/ata
- Linux NVMe host driver: https://github.com/torvalds/linux/tree/master/drivers/nvme/host
- Linux xHCI host-controller driver: https://github.com/torvalds/linux/tree/master/drivers/usb/host
- Linux HDA audio driver: https://github.com/torvalds/linux/tree/master/sound/pci/hda
- DRM/KMS lifecycle and modesetting contract: https://docs.kernel.org/gpu/drm-kms.html
- USB host-controller API and DMA requirements: https://docs.kernel.org/driver-api/usb/usb.html
- QEMU VirtIO GPU device contract and acceleration modes: https://www.qemu.org/docs/master/system/devices/virtio/virtio-gpu.html

For a Linux-hosted build, use the host distribution's supported kernel and firmware packages. For freestanding Koronos, port the required protocol and hardware behavior to the Koronos HAL; do not copy Linux kernel modules or claim binary compatibility.

## Cross-platform NIC family notes

Windows 11 inbox driver documentation lists Intel Ethernet E1i68x64/E2f68 and Realtek RTCX21 packages, plus Wi-Fi packages for Intel, Realtek, Broadcom, Qualcomm and Marvell. These package names are not universal device mappings: match the INF hardware IDs, OS version, architecture and signature before considering a package.

For macOS, Apple publishes DriverKit, PCIDriverKit and NetworkingDriverKit APIs rather than a universal third-party NIC driver matrix. A recent community inventory of macOS 27 reports built-in families including AppleEthernetE1000 (selected Intel 1G/2.5G), AppleEthernetIXGBE (Intel 82599/X520/X540/X550), AppleEthernetIXL (selected X710/XL710), AppleBCM5701Ethernet (selected Broadcom BCM57xx), AppleEthernetAquantiaAqtion (selected Aquantia), AppleEthernetRL (selected Realtek RTL8125CP), and USB CDC ECM/NCM adapters. Treat that list as observational, OS-build-specific evidence, not an Apple compatibility guarantee: https://github.com/tailscale/tailscale/issues/21602.

Apple's supported extension interfaces: https://developer.apple.com/documentation/NetworkingDriverKit and https://developer.apple.com/documentation/PCIDriverKit. Koronos should reproduce public hardware protocol behaviour behind its own HAL, not load Apple DriverKit or Windows NDIS binaries.


## Koronos native binding audit (2026-12-01)

The driver registry now fails closed: a descriptor without a hardware probe callback is inventory metadata and cannot bind a device. The matcher requires the PCI transport and exact vendor/device identity (plus optional class/subclass/prog-if constraints). Probe failure does not count as a binding, and start no longer invokes probe a second time with a null device pointer. The generic PCI wildcard descriptors and virtio descriptors currently have no NIC probe callback, so they are deliberately not reported as active drivers.

| Family | Reference driver | Native Koronos implementation status |
|---|---|---|
| Realtek RTL8111/8168 | r8169 | Not implemented / not bound |
| Realtek RTL8125 | r8169 | Not implemented / not bound |
| Intel I217/I219 | e1000e | Not implemented / not bound |
| Intel I210/I211/I350 | igb | Not implemented / not bound |
| Intel I225/I226 | igc | Not implemented / not bound |
| Intel 10GbE | ixgbe | Not implemented / not bound |
| Broadcom BCM57xx | tg3 | Not implemented / not bound |
| Qualcomm/Atheros | alx | Not implemented / not bound |
| Virtio-net transitional/modern | virtio_net | Inventory IDs only; no network data path |
| USB CDC-ECM/NCM | cdc_ether/cdc_ncm | Not implemented / not bound |

The next native milestone is a real PCI transport abstraction, DMA-safe virtqueue implementation, network-device API, RX/TX queues, interrupts/polling, MAC/link negotiation, and packet delivery into an IPv4/IPv6 stack. The existing native virtio-blk acceptance code is not evidence of virtio-net support.
