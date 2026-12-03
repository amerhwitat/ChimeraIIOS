# Hardware and driver capability audit

Status: inventory tooling exists; device-specific runtime support is unverified until a machine scan and functional test are attached.

The driver manager can enumerate PCI and USB IDs and refresh a PCI ID database. The host scanner can collect PCI, USB, DMI, and storage inventory where host tools are installed. These are discovery capabilities, not proof of driver support.

| Hardware family | Discovery evidence available | Functional acceptance required |
|---|---|---|
| Ethernet NICs | PCI/USB inventory, sysfs, network interface list | Link, DHCP, DNS, throughput, reconnect |
| Wi-Fi NICs | PCI/USB inventory, wireless PHY/interface enumeration | Scan, WPA association, DHCP, DNS, reconnect |
| GPU/display | PCI inventory, DRM/sysfs | KMS modeset, acceleration, hotplug, multi-monitor |
| Audio | PCI/USB inventory, ALSA device list | Capture/playback, codec routing, suspend/resume |
| Storage | lsblk/sysfs, PCI/USB | Read/write, flush, SMART/NVMe health, filesystem checks |
| Bluetooth | USB/PCI inventory, rfkill | Scan, pair, reconnect, audio HID profiles |
| Keyboard/mouse/touch | USB/HID/input inventory | Key events, pointer, buttons, touch gestures |
| Camera | USB/V4L2 inventory | Capture, formats, privacy indicator |
| Printer/scanner | USB/network discovery | Enumerate, print/scan, firmware compatibility |
| Sensors/power | ACPI/sysfs/USB where present | Temperature, battery, charging, suspend/resume |
| USB/Thunderbolt | PCI/USB topology | Enumeration, hotplug, power and DMA isolation |
| Virtual devices | QEMU/virtio enumeration | virtio-net, virtio-blk, virtio-gpu, input and audio |

## Required evidence per supported device

Every supported hardware record must include:

1. PCI/USB vendor and device ID (or equivalent bus identifier).
2. Kernel, architecture and ABI version.
3. Bound driver/module and firmware name/version.
4. Source package and repository provenance.
5. Signature/checksum result and license.
6. Probe log and functional test result.
7. Suspend/resume, hotplug and failure recovery result where relevant.

Until those fields exist, report detected, driver candidate, bound, or tested separately. Never convert an inventory row into a supported-device badge.

## Existing policy issues to resolve

- The acquisition shell path now rejects missing/malformed SHA-256 values, enforces a 2 GiB download limit, verifies staged files again before staging, and quarantines raw/foreign artifacts. Signature and kernel-ABI verification remain required in the native installer before activation.
- Foreign kernel modules and Windows/macOS driver formats remain compatibility-only and quarantined; they are not native Koronos drivers.
- Proprietary vendor installers must not be run as part of a driver download workflow.
- Hosted CI cannot inventory the user's physical computer. QEMU tests cover virtual devices only.

See NETWORK_BOOTSTRAP_ABSTRACTION.md for the shared Ethernet/Wi-Fi service contract.
