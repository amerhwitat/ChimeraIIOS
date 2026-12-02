# Common NIC and first-boot network abstraction

Status: architecture defined; native runtime integration and hardware coverage not yet certified.

## Design decision

Do not invent one universal hardware driver for Ethernet and Wi-Fi. They are different device classes. Use one common network-service interface above the Linux kernel network-device layer:

- Ethernet: the actual PCIe/USB/SoC controller driver registers a normal network interface.
- Wi-Fi: the device driver registers through cfg80211, normally with mac80211 for SoftMAC devices or a vendor FullMAC implementation. wpa_supplicant/nl80211 performs association and authentication.
- Common IP layer: systemd-networkd configures addresses, DHCP, routes and link state; DNS is provided by the selected resolver.
- Desktop and installer clients call the same chimera-net service/API and never bind directly to vendor driver names.

The intended contract is in config/network/common-nic.json. It is a design contract, not a claim that every listed device or service is installed.

## First-boot bootstrap order

1. Enumerate PCI and USB devices; record vendor/device IDs, class, bound kernel driver and firmware state.
2. Bring up every already-bound Ethernet interface and attempt DHCP.
3. Enumerate wireless PHYs/interfaces. If a driver and firmware are present, start the per-interface Wi-Fi supplicant and present SSIDs through the desktop/installer network panel.
4. Keep the same IP/DNS/route status API for both link types.
5. Once connectivity is verified, refresh authenticated package indexes and search for device-specific firmware or drivers.
6. Verify package signatures/checksums, dependency metadata, kernel ABI and license before installation. Rebuild initramfs only after a successful transaction and retain a rollback point.
7. Re-probe the device after installation. A downloaded file or detected PCI ID alone is never proof that a driver works.

## Safety and fallback

- Ethernet is the preferred bootstrap path when present; Wi-Fi is the alternative, not a fake generic NIC.
- No credentials are written to command history or logs.
- No unverified kernel module, Windows driver, vendor installer or firmware blob is executed or installed.
- If networking is unavailable, continue offline with bundled drivers/firmware and the recovery console; do not block boot or silently format storage.
- Driver downloads are staged, hashed, signature-checked when metadata exists, and quarantined on failure.

## Acceptance tests still required

- QEMU virtio-net wired DHCP and DNS.
- Physical Intel/Realtek/USB Ethernet adapters with PCI/USB ID and bound-driver evidence.
- Wi-Fi scan, WPA2/WPA3 association, DHCP, DNS and reconnect tests on supported chipsets.
- Firmware-missing and firmware-present negative/positive tests.
- Offline installer and recovery boot with no NIC.
- Download integrity, signature failure, incompatible kernel ABI, rollback and re-probe tests.

## References

- Linux cfg80211 provides the common 802.11 configuration API between wireless drivers and userspace: https://docs.kernel.org/driver-api/80211/cfg80211.html
- Linux mac80211 supplies the SoftMAC implementation used by many wireless drivers: https://docs.kernel.org/driver-api/80211/mac80211.html
- systemd-networkd does not itself perform Wi-Fi association; a supplicant such as wpa_supplicant is needed: https://wiki.debian.org/WiFi/HowToUse
