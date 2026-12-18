# Device support inventory and boot-to-target acceptance plan

Audit date: 2026-12-18. Scope: ChimeraIIOS/Koronos native kernel and userspace, OctavianOS source mirror, and LinuxKoronos host-runtime distinction.

## Evidence rule

A catalog entry, PCI class match, Linux package, host inventory result, firmware framebuffer, or boot splash is not proof of a native device driver. Native support requires an exact hardware match, real probe/init and I/O, and repeatable acceptance evidence on the named hardware or emulator.

## 1. What “all devices” means

There is no finite universal list of every PC peripheral. PCI/PCIe and USB alone admit many vendor, subsystem, firmware, and revision IDs. This inventory covers the major device classes and common protocols a general-purpose x86-64 PC OS should detect and support. Exact IDs and firmware requirements belong in versioned per-driver manifests.

## 2. Device-class inventory and priority

Status terms: Native partial = bounded native path exists; Native fallback = limited fallback, not a full vendor driver; Host-backed = LinuxKoronos relies on the Linux host; Inventory only = metadata but no real driver probe/data path; Not implemented = no native production driver or acceptance evidence.

| Priority | Device family / examples | Linux reference | Koronos source-audit status | Native implementation target |
|---|---|---|---|---|
| P0 | PCI/PCIe bridges/endpoints, BARs, MSI/MSI-X, IOMMU/DMAR | PCI core, ACPI | PCI inventory interface exists; physical qualification incomplete | Complete config scan, bridge traversal, BAR sizing/mapping, capability parsing, resource ownership, IRQ routing, DMA/IOMMU policy |
| P0 | Firmware display: UEFI GOP/Multiboot framebuffer; legacy VGA text | efifb/simpledrm, vgacon | Native framebuffer console and VGA text fallback; guarded VGA-class callback only with validated framebuffer handoff | Safe framebuffer first; mode metadata, bounded surfaces, later page-flip and hotplug |
| P0 | PS/2 keyboard; 16550 UART/COM1 | i8042, atkbd, serial8250 | PS/2 keyboard and serial paths exist; injected-key acceptance required | Make/break, modifiers, keymaps, repeat, IRQ teardown, serial fallback and no-keyboard boot |
| P0 | Virtual storage: virtio-blk; QEMU IDE/SATA test devices | virtio_blk, ata_piix, libata | Virtio block path used by test-device acceptance; not a production installer | Block ABI, capacity/flush/error reporting, timeouts, read-only discovery, partition parser |
| P0 | Virtual Ethernet: QEMU e1000 and virtio-net | e1000, virtio_net | Limited E1000-family and legacy virtio-net source; complete binding and RX/TX matrix not proven | Exact IDs, DMA-safe rings, RX/TX, link state, feature negotiation, IRQ/poll, DHCP/IPv4/IPv6 |
| P1 | SATA/AHCI, IDE/PATA, SAS/SCSI, USB mass storage | ahci, ata_piix, libata, sd, usb-storage, uas | Not accepted as complete native storage | AHCI, ATA PIO fallback, SCSI command layer, BOT then UAS, timeout/reset |
| P1 | NVMe SSD, PCIe storage, RAID/HBA | nvme, md/raid, vendor HBA | Not implemented / not accepted | NVMe admin/I/O queues, namespace discovery, PRP/SGL, flush/FUA, reset and timeout |
| P1 | USB host controllers: xHCI, EHCI, OHCI, UHCI | xhci, ehci, ohci, uhci | General native USB host stack not accepted | xHCI first; DMA rings, event rings, port reset, hubs, disconnect/hotplug |
| P1 | USB HID keyboards, mice, trackballs, gamepads, barcode readers | usbhid, hid-generic, hid-* | No general USB host/HID acceptance | HID descriptor/report parser, boot protocol, keymaps, pointer/gamepad events, composite devices |
| P1 | USB-C, Thunderbolt, USB4 docks and alt modes | typec, thunderbolt, usb4 | Not implemented / not accepted | Type-C/PD/role negotiation and tunneled PCIe/USB only with DMA isolation |
| P1 | USB CDC ACM serial, USB Ethernet ECM/NCM, FTDI/CP210x | cdc_acm, cdc_ether, cdc_ncm, ftdi_sio, cp210x | Not implemented / not accepted | Generic CDC class drivers first; chipset serial only with exact IDs |
| P1 | Wired NICs: Intel e1000/e1000e/igb/igc/ixgbe; Realtek r8169/r8125; Broadcom tg3; Qualcomm alx | drivers/net/ethernet | Catalog references exist; these are not all native-bound drivers | Prioritize Intel I219/I210 and Realtek RTL8111/8168 after PCI/DMA/network ABI is stable |
| P2 | Wi-Fi: Intel, Qualcomm/Atheros, Realtek, Broadcom; 802.11ac/ax/be | iwlwifi, ath*, rtw*, brcmfmac | Not implemented / not accepted | Firmware loader, regulatory database, 802.11 management, scan/auth/association, WPA2/WPA3 userspace |
| P2 | Bluetooth USB/PCIe combo adapters | btusb, btintel, btqca, btrtl, hci_uart | Not implemented / not accepted | HCI USB/UART transport, pairing/security, HID/audio profile integration |
| P1 | Virtual GPU/display: virtio-gpu, QXL, VMware SVGA, Bochs/QEMU VGA | virtio_gpu, qxl, vmwgfx, bochs, simpledrm | Firmware framebuffer fallback only; no native DRM/KMS or accelerated GPU | virtio-gpu 2D scanout and cursor; then SVGA/QXL; retain framebuffer fallback |
| P3 | Physical GPUs: Intel iGPU, AMD Radeon, NVIDIA; multi-monitor | i915/xe, amdgpu, nouveau/nvidia, DRM/KMS, Mesa | Not implemented / not accepted | Separate major program: memory manager, command submission, firmware, reset, signed userspace, security review |
| P1 | Audio: Intel HD Audio, AC'97, USB Audio Class, virtio-snd | snd_hda_intel, snd_usb_audio, snd_ens1370, virtio_snd | No native audio playback/capture acceptance | HDA codec/link and DMA rings; then UAC1/UAC2 and virtio-snd; mixer/hotplug |
| P1 | Touchpads, touchscreens, pen/stylus, tablets | i2c_hid, hid-multitouch, wacom | Not implemented / not accepted | USB HID then I2C-HID; multitouch, gestures, calibration, pen pressure |
| P2 | Webcam, camera, capture cards, image sensors | uvcvideo, videobuf2, media | Not implemented / not accepted | UVC first; bounded streaming buffers, formats, frame timing, privacy controls |
| P2 | Printers, scanners, multifunction devices | usblp, SANE, IPP | Not implemented / not accepted | Prefer userspace IPP and SANE-compatible services; avoid device-specific kernel code when class protocols suffice |
| P1 | RTC, timers, HPET, PIT, APIC timer, TSC | rtc_cmos, clocksource, clockevents | Timer/interrupt foundations exist; per-hardware certification incomplete | Clocksource/clockevent abstraction, calibration, suspend/resume and monotonic tests |
| P1 | ACPI, UEFI runtime, SMBIOS, EC, power buttons, thermal zones, battery | ACPI, button, thermal, battery, WMI | Firmware foundations exist; full ACPI/AML and power management not accepted | Hardened table parsing, bounded AML, EC timeout, thermal/power policy |
| P2 | Sensors: temperature, fan, voltage, accelerometer, ambient light; I2C/SPI/GPIO | hwmon, iio, gpio, i2c, spi | Not implemented / not accepted | Bus controllers first; per-device drivers via standard sensor ABI |
| P2 | SD, SDIO, eMMC, MMC readers | mmc, sdhci, sdhci-pci | Not implemented / not accepted | SDHCI host driver, card init, block adapter, SDIO lifecycle |
| P2 | TPM 2.0, Secure Boot, measured boot | tpm_tis, tpm_crb, EFI Secure Boot | Not accepted | TPM CRB/TIS, PCR/event log, measured-boot reporting; preserve platform policy |
| P2 | Watchdog, hardware RNG, crypto accelerators | watchdog, hw_random, crypto | Not implemented / not accepted | Entropy health tests, watchdog reset semantics, crypto self-tests |
| P2 | Smart-card, fingerprint, IR, NFC, docking station peripherals | USB/HID/CCID and vendor protocols | Not implemented / not accepted | Prefer standard class interfaces; vendor-specific only by model |
| P2 | Legacy parallel/serial, PS/2 mouse, floppy, optical drives | parport, serial8250, i8042, floppy, sr | UART/keyboard subset only | Optional legacy support; prioritize USB and virtio equivalents |
| P2 | Virtual devices: virtio-console, balloon, rng, input, net, block, SCSI, GPU | virtio core and virtio-* | Some inventory metadata and limited block/net paths; not all modern features bound | Shared modern virtio PCI transport, feature negotiation, queue lifecycle |
| P2 | Partitions, RAID, encrypted volumes, filesystems | block layer, partition parsers, dm-crypt, md | No production general block/VFS acceptance demonstrated | Block ABI, GPT/MBR, read-only probing, filesystem drivers; encryption/RAID later |
| P2 | CPU/chipset: APIC, microcode, cache topology, NUMA, RAS, PCIe AER | x86 platform, microcode, EDAC, RAS | CPU/SMP foundations exist; broad platform support not accepted | CPUID topology, microcode policy, APIC/IOAPIC, NUMA, machine-check/error reporting |

## 3. Driver implementation strategy

### Linux source is a reference, not a drop-in Koronos driver

Linux drivers depend on Linux PCI, DMA, IRQ, memory, power, network, block, USB, firmware, and device-model APIs. Port hardware protocols and state machines behind stable Koronos HAL interfaces. Pin an upstream tag/commit and review SPDX/license and firmware requirements before porting.

Upstream reference paths:
- PCI: https://github.com/torvalds/linux/tree/master/drivers/pci
- virtio: https://github.com/torvalds/linux/tree/master/drivers/virtio
- virtio block/GPU and network: https://github.com/torvalds/linux/tree/master/drivers/block; https://github.com/torvalds/linux/tree/master/drivers/gpu/drm/virtio; https://github.com/torvalds/linux/tree/master/drivers/net/virtio_net.c
- Intel and Realtek Ethernet: https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/intel; https://github.com/torvalds/linux/tree/master/drivers/net/ethernet/realtek
- AHCI and NVMe: https://github.com/torvalds/linux/tree/master/drivers/ata; https://github.com/torvalds/linux/tree/master/drivers/nvme/host
- USB and HID: https://github.com/torvalds/linux/tree/master/drivers/usb; https://github.com/torvalds/linux/tree/master/drivers/hid
- HDA and USB audio: https://github.com/torvalds/linux/tree/master/sound/pci/hda; https://github.com/torvalds/linux/tree/master/sound/usb
- Wi-Fi: https://github.com/torvalds/linux/tree/master/drivers/net/wireless
- DRM/KMS: https://docs.kernel.org/gpu/drm-kms.html
- USB host API: https://docs.kernel.org/driver-api/usb/usb.html
- QEMU virtio devices: https://www.qemu.org/docs/master/system/devices/virtio/

For device classes without a Linux driver, implement the public bus/class specification natively. Never invent a generic driver that writes unknown registers. Unknown devices remain visible but unbound.

### Common-device build order

1. Foundation: PCI/PCIe enumeration/resource allocator; DMA/IOMMU-safe API; interrupt routing; timer; driver lifecycle/logs.
2. Boot usability: firmware framebuffer; PS/2 keyboard; serial; USB xHCI; USB HID keyboard/mouse.
3. Storage: production virtio-blk; AHCI; NVMe; USB BOT/UAS; GPT/MBR and read-only filesystem discovery.
4. Networking: modern/legacy virtio-net; E1000; selected Intel/Realtek NICs; packet stack and DHCP/DNS.
5. Desktop: virtio-gpu 2D or firmware framebuffer compositor; pointer/keyboard; event model; audio.
6. Recovery/installer: block discovery; read-only inventory; filesystem checks; journal/rollback; boot-control.
7. Extended: Wi-Fi, Bluetooth, audio codecs, touch, cameras, sensors, power management, printers, advanced GPU.

Every implementation requires a real probe callback and real device I/O. PCI descriptors without callbacks are inventory only.

## 4. Boot-to-target workflow and acceptance gates

| Stage | Required work | Live desktop | Recovery | Installer GUI |
|---|---|---|---|---|
| 0 Firmware | BIOS/UEFI, memory map, GOP, ACPI/SMBIOS, boot device | Select framebuffer or text fallback | Same, conservative mode | Same, disks untouched |
| 1 Bootloader | GRUB/Multiboot2, menu, kernel/module hashes | Live entry | Recovery entry | Installer entry |
| 2 Kernel early init | CPU, page tables, allocator, exceptions, timers, APIC/SMP | Fail-safe console | Fail-safe console | Fail-safe console |
| 3 Bus discovery | PCI/PCIe, BAR validation, USB host, ACPI; inventory unknown devices | Identify display/input/network | Identify storage/input | Identify storage/input/network |
| 4 Driver binding | Exact IDs, resources, DMA/IRQ, probe/init, failure isolation | Display/input/audio/NIC | Storage/input/console | Storage/input/display/input |
| 5 Storage/VFS | Block devices, partitions, read-only filesystem mount | Optional system media | Read-only first; repair after target selection | Enumerate disks read-only |
| 6 Userspace handoff | Verified init ELF/initramfs, syscall ABI, service supervision | Start compositor/session | Start diagnostic shell and repair tools | Start installer frontend |
| 7 Target readiness | Input injection, display frame, services and logs | Visible interactive desktop | Console commands, checks and rollback pass | GUI enumerates disk and completes VM install |
| 8 Reboot/persistence | Boot entry, journal, installed-root verification | Live remains non-destructive | Repaired system boots, journal clean | Installed system boots BIOS and UEFI |

### Target definitions

- Live desktop: requires a freestanding native compositor/session, display backend, pointer/keyboard input, window/event model, and interactive app launch. Current native Live init is a ring-3 text REPL and explicitly says no graphical session is present. Aurora web/desktop assets and boot artwork are not a native compositor.
- Recovery: current ring-3 console provides diagnostics. Production recovery additionally requires native block discovery, partition/filesystem support, integrity checking, journal replay/rollback, boot-control and safe repair UX. The install/recovery sector-writing path is a QEMU self-test on a dedicated test device, not a production disk repair tool.
- Installer GUI: current installer readiness is a dry-run/report/probe path. Production requires read-only disk inventory, explicit device selection, partition planning, filesystem creation, file copy, bootloader install, verified journal, power-loss recovery, and confirmation before destructive operations.

### Mandatory non-destructive disk safety

- Never auto-select a disk or format/repartition during discovery.
- Default to read-only inventory and report model, serial, capacity, partition table, and mounted/claimed state.
- Require explicit disk selection and a second confirmation showing the exact device and destructive changes.
- Refuse system/boot/source media and mounted/in-use devices unless a deliberately supported workflow safely handles them.
- Use transaction journal, flush/FUA where supported, power-loss tests and rollback.
- Test only on disposable QEMU/VM disk images until physical qualification is separately approved.

## 5. Cross-target source and release policy

- ChimeraIIOS is the upstream native implementation.
- OctavianOS must sync the exact Chimera commit and preserve upstream revision/manifests; do not hand-edit a divergent driver copy.
- LinuxKoronos is Linux-hosted. It can expose host-backed devices through Linux userspace/kernel facilities but cannot claim those are freestanding Koronos drivers.
- Publish per-device state: native-supported, native-partial, host-backed, inventory-only, experimental, or unsupported.
- Record PCI vendor/device/subsystem IDs, USB VID/PID/interface IDs, firmware hash/source/license, source revision, build configuration, test environment, ISO hash, and test evidence.

## 6. Current source-audit findings

- PCI generic storage/network/display/GPU/platform descriptors have no probe callback. The registry refuses to bind such entries. Their source label is now explicitly inventory-only.
- Display callback is a firmware-framebuffer fallback for PCI VGA-compatible devices only. It is not generic GPU support.
- PS/2 keyboard and UART input paths exist, but current-head QEMU injected-key acceptance remains required.
- Limited E1000-family and legacy virtio-net code exists; listed physical NIC families are not all bound/qualified.
- Virtio block acceptance and installer/recovery sector tests do not establish production NVMe/AHCI/USB storage, filesystems, or a disk installer.
- No general native USB host/HID, Wi-Fi, Bluetooth, audio, webcam, printer, touch, or sensor stack is accepted.
- Live init is a text REPL; no freestanding graphical desktop session is present.
- Recovery init is diagnostic-only; native filesystem repair/rollback is not exposed through the userspace ABI.
- Installer target is not a production disk-writing workflow.

## 7. Release gate

Do not merge or publish production-ready claims until the exact commit has reproducible kernel/userspace builds; BIOS and UEFI boot tests for Live, Recovery and Installer; QEMU device tests for keyboard/mouse, framebuffer/virtio-gpu, virtio-blk, AHCI/NVMe, E1000/virtio-net, USB xHCI/HID/storage, audio and serial; interactive desktop/recovery/installer acceptance; disposable-disk install, injected power loss, recovery/rollback and post-install boot tests; negative tests for unknown IDs, invalid BARs, DMA bounds, interrupt storms, device removal, corrupt filesystems and confirmation bypass; and physical qualification for every device advertised as supported.

A build pass is necessary, never sufficient. Keep incomplete PRs open and label remaining gates.
