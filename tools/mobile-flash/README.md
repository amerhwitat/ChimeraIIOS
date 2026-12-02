# Mobile firmware GUI and flashing utility

This directory provides a browser GUI, a bundle builder and an explicit-device flashing helper.

## Safety and compatibility

Firmware is device- and build-specific. Use only images released or authorized for the exact manufacturer, model, hardware variant and software build. Do not assume that a generic Android image fits a phone because its CPU or Android version matches. The manifest's model, fastboot product, build ID and per-image SHA-256 must match the vendor release.

The tool intentionally does not unlock bootloaders, bypass FRP, disable verified boot, defeat OEM authorization, or silently erase data. It does not fetch random firmware from the internet. It cannot guarantee recovery from a wrong image.

## Build a validated bundle

1. Copy the example manifest to `firmware-manifest.json`.
2. Put the OEM-provided image files in the manifest-relative paths.
3. Replace every SHA-256 placeholder with the real digest from the trusted release.
4. Run:

```sh
bash tools/mobile-flash/build-mobile-image.sh tools/mobile-flash/firmware-manifest.json
```

The output is `tools/mobile-flash/out/mobile-firmware-bundle.zip`.

## Detect and inspect connected devices

Install Android platform-tools (ADB and Fastboot), connect a device and authorize its USB debugging prompt if using ADB:

```sh
adb devices -l
adb -s DEVICE_SERIAL shell getprop ro.product.manufacturer
adb -s DEVICE_SERIAL shell getprop ro.product.model
adb -s DEVICE_SERIAL shell getprop ro.build.version.release
adb -s DEVICE_SERIAL shell getprop ro.build.fingerprint
fastboot devices
fastboot -s DEVICE_SERIAL getvar product
```

The GUI uses WebUSB/Web Serial only where supported and permission is explicitly granted. Host-side ADB/Fastboot remains the authoritative route for device identification.

## Flash

Extract the validated bundle and pass its directory plus the exact serial:

```sh
bash tools/mobile-flash/flash-mobile.sh /path/to/mobile-firmware-bundle DEVICE_SERIAL
```

The script rechecks image hashes, checks the selected device and requires typing the exact confirmation string. Review OEM instructions first. Some partitions require fastbootd, signed OTA sideload, vendor tooling or an unlocked bootloader; this helper deliberately does not improvise those transitions.

## Upload

The build script creates a local ZIP and SHA-256. Upload it only to a private release or trusted artifact store after reviewing the OEM license and redistribution permissions. This repository workflow does not automatically publish firmware images or proprietary blobs.
