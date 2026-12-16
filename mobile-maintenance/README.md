# Koronos Mobile Maintenance GUI

A separate desktop GUI for authorized Android device discovery, signed firmware verification, and OEM-authorized flashing.

## Safety boundary

This tool does NOT bypass OEM authorization, bootloader locks, Android Verified Boot, FRP, carrier restrictions, or device enrollment. It does not unlock a bootloader. Use the manufacturer's official unlock and recovery procedure. Flashing may erase user data; back up contacts and app data using supported OEM/cloud export or an OEM OTA migration path first.

## Requirements and build

Python 3.10+ with Tkinter, Android SDK Platform Tools (adb and fastboot), OpenSSL, and PyInstaller.

Run: bash build-gui.sh

Build separately on each target OS to produce its native executable format.

## Data preservation

- Back up user-accessible shared storage (including Downloads) before an upgrade.
- Export Contacts to a VCF file in Downloads using the phone's Contacts app; the tool copies it with shared storage and the user imports it manually after upgrading.
- Back up and reinstall third-party APK/split-APK packages where Android permits access. This does not preserve app-private data, credentials, or login sessions.

## Firmware manifest

The JSON manifest uses schema KORONOS-OEM-FIRMWARE-1 and includes the exact device product plus a partitions array. Each entry has partition, package-relative image, sha256, detached signature, and public_key fields. The public key fingerprint must already be pinned in trust/approved-keys.json. Hash and OpenSSL signature validation occur before flashing is enabled.

Flashing requires fastboot mode, a bootloader that is already OEM-unlocked, an exact product match, verified image hashes and signatures, and an allowlisted partition. The tool refuses bootloader, vbmeta, FRP, persist, modem, userdata, metadata, and arbitrary partition writes. An empty trust list disables flashing by default.

Raw partition flashing is not a data-preserving upgrade. Prefer an OEM-signed OTA that explicitly supports retaining user data. This tool does not promise preservation of app-private data or contacts.
