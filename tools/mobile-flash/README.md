# Mobile firmware GUI and flashing utility

This directory provides a browser GUI, a separate package builder, read-only device identification, firmware bundle validation, and an explicit-device flashing helper.

## Safety and compatibility

Use only OEM-authorized firmware for the exact manufacturer, model, hardware variant, product codename, build and partition layout. CPU family or Android release alone is not sufficient. Never flash a package intended for a different regional/carrier SKU.

The utility does not unlock bootloaders, bypass FRP, disable Verified Boot, defeat OEM authorization, remove device-owner controls, downgrade anti-rollback versions, or circumvent signed-update requirements. It does not download arbitrary firmware from the internet. If the device requires an OEM-signed OTA, vendor service tool, authorized unlock, or special recovery process, use that documented route.

## Build the GUI package

From the repository root:

```sh
bash tools/mobile-flash/build-gui.sh
```

Output: `build/mobile-flash-gui/mobile-flash-gui.zip` and its SHA-256 sidecar. The archive contains the GUI, documentation, and host scripts.

## Identify a connected device

Install Android platform-tools (ADB and Fastboot). Authorize USB debugging on the device if using ADB:

```sh
adb devices -l
bash tools/mobile-flash/identify-device.sh DEVICE_SERIAL
```

The helper reads Android manufacturer/model/device/board/release/build fingerprint or, in Fastboot mode, product/variant/bootloader/security variables. It is read-only and never changes device state. WebUSB/Web Serial permissions in the browser are not a substitute for platform-tools identification.

## Build a validated firmware bundle

1. Copy `firmware-manifest.example.json` to `firmware-manifest.json`.
2. Supply OEM-provided image files and exact target metadata.
3. Replace every SHA-256 placeholder with the digest from the trusted OEM release.
4. Run:

```sh
bash tools/mobile-flash/build-mobile-image.sh tools/mobile-flash/firmware-manifest.json
```

The output is `tools/mobile-flash/out/mobile-firmware-bundle.zip`.

## Flash an authorized device

Extract the validated bundle and pass its directory and exact Fastboot serial:

```sh
bash tools/mobile-flash/flash-mobile.sh /path/to/mobile-firmware-bundle DEVICE_SERIAL
```

The script rechecks image hashes, checks the selected serial and product, and requires typing the exact confirmation string. Flashing can erase data or make a device unbootable. Read the OEM recovery instructions first. The helper intentionally refuses to improvise unlock, FRP, Verified Boot, anti-rollback, or OEM authorization transitions.

## Upload

The desktop-preview workflow publishes the GUI ZIP as a short-lived GitHub Actions artifact for review. Firmware bundles are not uploaded automatically: they may contain proprietary, device-specific or licensed material. Publish firmware only to a private, authorized store after checking redistribution rights.
