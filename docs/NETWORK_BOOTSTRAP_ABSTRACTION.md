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

## Boot-target NIC definitions (implemented, Linux-hosted)

The single source of truth is `config/network/nic-boot-targets.json`. The
detector is `tools/network/nic_probe.py` and the target-gated wrapper is
`tools/network/nic_bootstrap.sh`. The same files are staged for Live, Installer,
Recovery and the installed system; no target carries a divergent copy.

| Target | Auto DHCP | Persists config | Requires NIC | Writes |
| --- | --- | --- | --- | --- |
| Live | yes, best effort | no | no | no persistent config |
| Installer | no | yes, after install | yes (unless `--offline`) | gated by confirmation token |
| Recovery | no | no | no | read-only inventory |
| Installed | systemd-networkd | yes | no | systemd-networkd owns it |

The probe reads Linux sysfs only. It records the interface name, MAC, driver,
bus (PCI/vmbus), PCI vendor/device/subsystem IDs, link state, MTU and whether
the adapter is physical, emulated or virtual. It does not run `ip`, `dhclient`
or `systemctl`, and it never writes network configuration. The wrapper is the
only component that may request DHCP, and only for Live/Installed targets.

Hypervisor adapters are first-class install targets because they own a real
device binding:

- VMware Workstation/Player/ESXi: `vmxnet3` (`15ad:07b0`) is recommended;
  `e1000e` (`8086:10d3`) and `e1000` (`8086:100f`) are supported fallbacks.
  The guest is recognised from DMI (`VMware, Inc.` / `VMware Virtual Platform`)
  or from PCI vendor `15ad` when DMI is unavailable.
- QEMU/KVM: `virtio_net` (`1af4:1000`/`1af4:1041`).
- VirtualBox: emulated `e1000` with DMI markers.
- Hyper-V: `hv_netvsc` over `vmbus` (no PCI device).
- Bare metal: PCI Intel/Realtek/Broadcom adapters and wireless interfaces.

The VMware host helper (`tools/vmware/chimera-vmware.sh`) writes an explicit
adapter instead of relying on a VMware default:

```sh
CHIMERA_VM_NIC=vmxnet3 tools/vmware/chimera-vmware.sh   # default
CHIMERA_VM_NIC=e1000e  tools/vmware/chimera-vmware.sh   # fallback
```

`CHIMERA_VM_NIC_CONNECTION` selects `nat`, `bridged`, `hostonly` or `custom`.

Honest status: Linux-hosted media/installer/recovery/installed NIC detection and
bootstrap are implemented. The freestanding Koronos kernel now also has a native
bring-up path for Intel E1000 (82540EM/82545EM/82574L) and legacy virtio-net PCI
(`disable-modern=on`): the kernel probes PCI, initializes rings, sends/receives
Ethernet frames, completes DHCP, and performs a DNS A query. This is verified by
`tools/runtime/check-koronos-native-net.sh` under QEMU user networking (serial
tokens, `result.txt`, ISO SHA-256). The probe artifact's `native_kernel_nic`
field is the Linux-hosted detector's view and is not a runtime driver claim.
VMXNET3 is detected but not implemented as a native kernel driver yet; physical
Ethernet/Wi-Fi adapters and real VMware guest VMXNET3 networking remain
unverified.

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
