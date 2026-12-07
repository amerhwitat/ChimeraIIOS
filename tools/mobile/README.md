# Chimera Mobile Flash / Recovery

Chimera Mobile provides an owner-authorized, device-detection and firmware-recovery framework for Android and iOS-class devices.

## Supported workflow

- USB device detection
- Android ADB/fastboot information
- OEM-supported bootloader-unlock handoff
- Explicit-partition Android flashing
- Android bootloader/recovery reboot
- iOS device identification when `libimobiledevice` is installed
- Handoff to Apple's supported recovery/restore workflow
- Vendor recovery workflows where authorization is available

The framework is designed for Samsung, Xiaomi/Redmi, Huawei/Honor, Oppo/OnePlus/Realme, Vivo/iQOO, Meizu, ZTE, TCL, Lenovo/Motorola, Google Pixel, Sony, LG and other devices **only where their documented interfaces permit the requested operation**. Device-specific protocols and signed firmware must not be guessed.

## Security boundary

The tool does not bypass or remove FRP, Google account protection, Apple Activation Lock/iCloud lock, MDM/enterprise controls, carrier restrictions, stolen-device protections, OEM authorization servers, or signed-firmware verification. Those controls require the owner's/vendor's authorization.

Android's documented bootloader model distinguishes LOCKED and UNLOCKED states, and state transitions can wipe user data. citeturn0search6turn0search2 Xiaomi's current documentation likewise warns that unlocking can erase data and requires account/device authorization. citeturn0search0 Samsung documents Smart Switch Emergency Software Recovery for failed software updates. citeturn0search1 Apple documents supported backup and restore workflows rather than an unlock bypass. citeturn0search5

## Examples

```bash
./tools/mobile/chimera-mobile-flash.sh detect
./tools/mobile/chimera-mobile-flash.sh android-info
./tools/mobile/chimera-mobile-flash.sh android-unlock
./tools/mobile/chimera-mobile-flash.sh android-flash boot.img boot
./tools/mobile/chimera-mobile-flash.sh ios-info
```

Always verify model, region, bootloader state, firmware version, partition layout and signed-image compatibility before flashing. Backup first.

## Data-preserving upgrade (contacts and apps stay)

The GUI and CLI share `chimera-mobile-upgrade.py`. It plans and applies only an
owner-authorized, data-preserving image set:

```bash
python3 tools/mobile/chimera-mobile-flash-gui.py     # GUI: facts, plan, backup, restore, apply
python3 tools/mobile/chimera-mobile-upgrade.py --facts
python3 tools/mobile/chimera-mobile-upgrade.py --plan upgrade-plan.json
python3 tools/mobile/chimera-mobile-upgrade.py --backup build/mobile/backups
python3 tools/mobile/chimera-mobile-upgrade.py --apply upgrade-plan.json --accept-owner-authorization
```

The plan uses schema `CHM-UPGRADE-MANIFEST-1`, names the exact device serial,
requires a SHA-256 for every image and refuses any entry that names `userdata`,
`metadata`, `frp`, `persist` or `misc`. It refuses `flash_locked=1`; it does not
unlock a bootloader, disable Verified Boot, clear FRP or contact an OEM
authorization service. An ADB backup is taken by default before writes, but
userdata is never reformatted, so contacts and installed apps remain in place.

A plan is only valid for the live serial it names. Changing the device, image
hash, partition list or expected fingerprint invalidates the reviewed plan.


## Build the portable GUI bundle

Run the separate GUI source-bundle builder from the repository root:

```bash
bash tools/mobile/build-chimera-mobile-flash-gui.sh --check
bash tools/mobile/build-chimera-mobile-flash-gui.sh --build
```

The resulting source archive is written to
`build/mobile/flash-tool/chimera-mobile-flash-tool-source.zip`. It contains
the GUI, device-aware build and upgrade helpers, vendor adapter metadata and
device profiles; firmware images and signing credentials are not included.
The GUI requires Python Tkinter at runtime. The build check is headless-safe.

Unprofiled generic partition flashing and its old example manifest have been
removed. Use only an exact device profile with vendor-authorized firmware.

## Current device-profile acceptance boundary

The shipped MediaTek, Qualcomm, Samsung and reference AArch64 files are
hardware-family templates, not exact device profiles. The detector reports
hardware and Android build properties, but ROM generation refuses to select a
template without explicit manufacturer, model, device and architecture matches.
The generated research ZIP/ISO is not a flashable OEM firmware image. A real
flashable profile requires vendor-authorized partition images, verified hashes,
and an owner-authorized unlocked bootloader; the direct generic flash command
remains disabled.
