# Chimera Mobile Flash / Recovery

Chimera Mobile provides an owner-authorized device inventory, compatibility
review, Android ADB/Fastboot and data-preserving upgrade workflow. It is not a
universal firmware writer: a device must have an exact supported profile and
the requested operation must be permitted by the device vendor.

## Supported workflow

- USB, udev/sysfs, ADB, Fastboot, Apple usbmux, MTP, serial and Thunderbolt/USB4
  host inventory where the corresponding host tools are installed
- Android manufacturer/model/board/SoC/architecture, OS build, bootloader and
  Verified Boot property inspection
- Public firmware/ROM metadata discovery for the exact detected target
- Device-profiled ROM package and ISO staging, when the ARM64 Koronos build,
  media tools and exact device profile are present
- Exact-profile Fastboot flashing with a single live serial, explicit
  partition list, SHA-256 verification and a final typed confirmation
- Owner-authorized Android backup/restore and upgrade planning
- iOS device identification where libimobiledevice is installed; this tool
  does not flash iOS firmware or bypass Apple's recovery/signing flow

The framework contains profiles for selected vendors/models. It must not infer
partition layouts, firmware compatibility or signed-image acceptance from CPU
architecture alone. Unknown devices fail closed.

## Security boundary

The tool does not bypass FRP, Google account protection, Apple Activation
Lock/iCloud lock, MDM/enterprise controls, carrier restrictions, stolen-device
protections, OEM authorization servers, bootloader locks, Secure Boot, Android
Verified Boot or signed-firmware verification. It does not perform generic
profile-free partition flashing. Use the device maker's authorized unlock or
recovery procedure when required.

## Commands

```bash
tools/mobile/chimera-mobile-flash.sh ports
tools/mobile/chimera-mobile-flash.sh detect
tools/mobile/chimera-mobile-flash.sh rom-discover
tools/mobile/chimera-mobile-flash.sh build
tools/mobile/chimera-mobile-flash.sh flash
```

Launch the GUI directly from a full checkout with:

```bash
python3 tools/mobile/chimera-mobile-flash-gui.py
```

Build a portable source bundle with:

```bash
tools/mobile/build-mobile-flash-tool.sh
```

The package is staged in dist/mobile-flash-tool/; launch it with
dist/mobile-flash-tool/launch-mobile-flash-tool.sh. This is a portable
source bundle, not a signed native installer. The separate image builder is
tools/mobile/chimera-mobile-build.py --build; a real device-specific image
requires the matching profile and a built build/koronos/arm64/koronos.elf.

## Data-preserving upgrade

The GUI and CLI share chimera-mobile-upgrade.py:

```bash
python3 tools/mobile/chimera-mobile-upgrade.py --facts
python3 tools/mobile/chimera-mobile-upgrade.py --plan upgrade-plan.json
python3 tools/mobile/chimera-mobile-upgrade.py --backup build/mobile/backups
python3 tools/mobile/chimera-mobile-upgrade.py --apply upgrade-plan.json --accept-owner-authorization
```

The CHM-UPGRADE-MANIFEST-1 plan names the exact device serial, requires a
SHA-256 for every image and rejects writes to userdata, metadata, frp,
persist and misc. It refuses locked-bootloader states and never unlocks
the bootloader or disables Verified Boot. Since the upgrade leaves userdata
untouched, contacts and installed apps remain in place on compatible upgrades.
An optional ADB backup is supplementary: Android apps can opt out of backup,
so it is not a universal copy of every app's private data.

A plan is valid only for the live serial and image hashes it names. Changing
the device, image, partition list or expected fingerprint invalidates the plan.
