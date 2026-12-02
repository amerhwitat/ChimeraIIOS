# Mobile Upgrade and Firmware Center

## Preferred upgrade route

If the manufacturer publishes a signed OTA for this exact device, prefer the device's built-in updater or OEM-supported OTA client. Android Virtual A/B can update an inactive slot and fall back to the previous working slot if the new slot fails to boot:
- https://source.android.com/docs/core/ota
- https://source.android.com/docs/core/ota/ab

## Preserve data and capture identity

1. Connect Android and authorize ADB debugging.
2. Run `bash tools/mobile-flash/backup-user-data.sh SERIAL BACKUP_DIR`. It copies user-accessible shared storage, records device/build identity and saves the installed third-party package inventory.
3. Run `bash tools/mobile-flash/identify-device.sh SERIAL BACKUP_DIR/device-identity.json` while Android is booted. It records manufacturer, model, product codename, board, Android release and build fingerprint.
4. On the phone, use Contacts > Export to create a VCF file and save it as `BACKUP_DIR/contacts.vcf`.
5. Run `bash tools/mobile-flash/verify-user-backup.sh BACKUP_DIR`. It requires a valid VCF and creates a SHA-256 manifest.
6. Keep an independent copy of the backup. Do not proceed if it cannot be read and verified.

Android restricts private app-data access. Use app-specific export/backup or OEM migration. Authenticator secrets, passkeys, hardware-bound keys, DRM, work-profile data and apps that opt out of backup may not migrate. Keep the old phone until important apps and accounts are verified. Android Auto Backup is app-controlled: https://developer.android.com/identity/data/autobackup

## Authorized firmware bundle

Use OEM-signed firmware for the exact model, region, carrier, product codename, board, build and partition layout. The OEM must provide the detached signature and public key for the exact manifest. Add `trusted_oem_key_sha256` using a public-key fingerprint independently verified from the OEM's official release channel. Do not trust a key merely because it was bundled with an image.

```sh
bash tools/mobile-flash/build-mobile-image.sh MANIFEST MANIFEST.sig OEM_public.pem [OUT_DIR]
```
The builder verifies the detached SHA-256 signature, key fingerprint, image hashes, partition allowlist and safe image filenames. The flash helper repeats signature, fingerprint, backup and image-hash checks and matches the captured Android identity against the signed manifest.

## Flash and restore

After saving the identity JSON, reboot using the manufacturer's documented Fastboot procedure. Then:
```sh
bash tools/mobile-flash/flash-mobile.sh BUNDLE_DIR DEVICE_SERIAL VERIFIED_BACKUP_DIR DEVICE_IDENTITY_JSON
bash tools/mobile-flash/restore-user-data.sh BACKUP_DIR DEVICE_SERIAL
```
The helper requires the exact serial, manufacturer, model, product codename, board, Fastboot product, OEM signature, image hashes, backup manifest and typed confirmation. Restore contacts VCF from Download on the phone; use app-specific or OEM migration for private app data.

Bootloader unlocks on supported devices require an explicit OEM-supported state transition and normally factory-reset user data. Locked devices enforce the verified chain of trust. The tool will not bypass OEM authorization, bootloader locks, Verified Boot, FRP, anti-rollback or device-owner restrictions:
- https://source.android.com/docs/core/architecture/bootloader/locking_unlocking
- https://source.android.com/docs/security/features/verifiedboot

## Build GUI package

From repository root: `bash tools/mobile-flash/build-gui.sh`. Output: `build/mobile-flash-gui/mobile-flash-gui.zip` and SHA-256 sidecar. CI may upload the GUI as a review artifact. Firmware bundles are not automatically uploaded because they may be proprietary, licensed or device-specific.
