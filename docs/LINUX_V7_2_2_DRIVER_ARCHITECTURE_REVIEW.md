# Linux v7.2.2 driver architecture review for Koronos

Reference snapshot: Linux v7.2.2, commit `52c36105f76e96b638152a42e735f2e7767ed946`.

This review used the pinned upstream source files below as architecture references. Linux is GPL-2.0-only (unless a specific file says otherwise); firmware blobs carry separate licences. Do not copy source into Koronos without a deliberate licence decision. The recommended Koronos path is a clean-room implementation of the hardware protocols and safety invariants behind Koronos-owned driver interfaces.

## Ethernet

- Intel e1000e: `drivers/net/ethernet/intel/e1000e/netdev.c` (blob `844f31ab37ad44c1b07b147d7ccd857a336521fb`)
- Realtek r8169: `drivers/net/ethernet/realtek/r8169_main.c` (blob `ec4fc21fa21fb074ef91823799fe29f1315457ae`)

Study areas: PCI matching and probe/remove lifetime, DMA descriptor ring ownership, interrupt masking/reenabling, NAPI polling budgets, link-state transitions, checksum/segmentation offloads, watchdog/reset and suspend/resume. Implement a single Koronos network-device contract with per-device drivers beneath it; do not assume one universal NIC binary works for all chipsets.

## Wi-Fi

- Intel iwlwifi PCIe driver: `drivers/net/wireless/intel/iwlwifi/pcie/drv.c` (blob `7a7b10152e5ae1f4e72b8d1fbed0a2e3629d9aaf`)
- Wireless core: `net/wireless/core.c` (blob `610238d723fff798039e54ad4472c3077cd3596b`)

Study the separation between bus transport, device firmware, MAC/PHY control, regulatory domain, cfg80211/nl80211 configuration and userspace supplicant. A Wi-Fi driver is chipset- and firmware-specific. A common network API must not collapse Wi-Fi association/security into Ethernet link-up semantics.

## Display

- Intel i915 display: `drivers/gpu/drm/i915/display/intel_display.c` (blob `8e269b71f18e4f9668e0659bf0ed2b9524b1d05d`)
- AMDGPU: `drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c` (blob `1aed121f4ddb6773d07ae3e071ac552894f7ff9c`)

Study connector/EDID discovery, atomic display state, modeset validation/rollback, framebuffer and memory management, fence/synchronization, GPU reset, power management and fallback to simple framebuffer. Keep display resolution changes transactional: preserve the previous known-good mode and automatically revert if the new mode is not confirmed.

## Audio

- ALSA PCM core: `sound/core/pcm_native.c` (blob `c9d0c2bb55b2699b029dd11f6dfba2778cdd10ae`)

Study PCM state machines, buffer/ring ownership, mmap constraints, period notifications, clock negotiation, underrun/overrun and device hotplug. Codec and controller drivers are distinct. Firmware/codec data licence must be reviewed separately.

## Koronos implementation order

1. Common bus discovery and safe device identity (PCI/PCIe, USB, ACPI/UEFI tables).
2. DMA/IOMMU mapping and interrupt abstraction with ownership checks.
3. Ethernet baseline: virtio-net first for deterministic VM testing, then Intel e1000e/igb and Realtek r8169 family support based on exact PCI IDs.
4. Wi-Fi only after firmware loading, cfg80211-equivalent policy, regulatory domain, secure supplicant IPC and device-specific test hardware exist.
5. Display: boot framebuffer/simpledrm-like fallback first; then EDID, atomic modeset and one GPU family at a time.
6. Audio: HDA controller + codec discovery, then PCM, mixer, suspend/resume and hotplug.
7. USB HID/input, Bluetooth, camera and storage after the same bus/DMA/interrupt foundations.

## Release evidence required

For every device ID: exact PCI/USB vendor/device/subsystem/revision match; firmware name/hash/licence; driver source revision and licence; ABI compatibility; probe/remove logs; DMA/IOMMU and interrupt stress; hotplug; suspend/resume; fault injection; throughput/latency; and signed test manifest. A Linux driver existing upstream does not prove that the Koronos port exists or works.


## Source snapshot verification (2026-12-05)

The pinned commit `52c36105f76e96b638152a42e735f2e7767ed946` resolves in the upstream `torvalds/linux` repository with commit message `Linux 7.2.2`. The six paths listed above were reopened at that exact commit; their Git blob IDs match the values recorded in this document (e1000e, r8169, iwlwifi PCIe, i915 display, amdgpu and ALSA PCM). The supplied Bootlin browser endpoint was blocked by its robots policy, so the exact GitHub commit snapshot was used for verification instead.

This validates the reference revision and file identities only. It does not mean any of these Linux drivers have been ported into Koronos. The native Koronos PCI/DMA/IOMMU/interrupt/network/display/audio stack still needs device-specific implementation and hardware acceptance.
