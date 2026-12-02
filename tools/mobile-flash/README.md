# Mobile Upgrade and Firmware Center

## Preferred upgrade route

If the manufacturer publishes a signed OTA for this exact device, prefer the device's built-in updater or the OEM-supported OTA client. Android Virtual A/B can update an inactive slot and fall back to the previous working slot if the new slot fails to boot. See:
- https://source.android.com/docs/core/ota
- https://source.android.com/docs/core/ota/ab

## Preserve data before an upgrade

1. Run `bash tools/mobile-flash/backup-user-data.sh SERIAL BACKUP_DIR`. It copies user-accessible shared storage and records device/build identity.
2. On the phone, use Contacts > Export to create a VCF file and save it as `BACKUP_DIR/contacts.vcf`.
3. Run `bash tools/mobile-flash/verify-user-backup.sh BACKUP_DIR`. It requires the VCF and creates a SHA-256 manifest.
4. Keep an independent copy of the backup. Do not proceed if it cannot be read and verified.
5. After an OEM-authorized upgrade and successful boot, run `bash tools/mobile-flash/restore-user-data.sh BACKUP_DIR SERIAL`. The tool copies the VCF to Download; the user confirms the Contacts import.

Android restricts private app-data access. Use app-specific export/backup or OEM migration. Authenticator secrets, passkeys, hardware-bound keys, DRM, work-profile data and apps that opt out of backup may not migrate. Keep the old phone until important apps and accounts are verified. Android Auto Backup is opt-out and app-controlled: https://developer.android.com/identity/data/autobackup

## Authorized firmware bundle

Use OEM-signed firmware for the exact model, region, carrier, product codename, build and partition layout. The OEM must provide the detached signature and public key for the exact manifest. Add `trusted_oem_key_sha256` to the manifest using the public-key fingerprint independently verified from the OEM's official release channel. Do not trust a key merely because it was bundled with an image.

Build with:
```sh
bash tools/mobile-flash/build-mobile-image.sh MANIFEST MANIFEST.sig OEM_public.pem [OUT_DIR]
```
The builder verifies the detached SHA-256 signature, key fingerprint, image hashes, partition allowlist and safe image filenames. The resulting bundle preserves the signed manifest, signature, key and image names. The flash helper repeats signature, fingerprint, backup and image-hash checks before it will proceed.

Bootloader unlocks on supported devices require an explicit OEM-supported state transition and normally factory-reset user data. Locked devices enforce the verified chain of trust; the tool will not bypass OEM authorization, bootloader locks, Verified Boot, FRP, anti-rollback or device-owner restrictions. See:
- https://source.android.com/docs/core/architecture/bootloader/locking_unlocking
- https://source.android.com/docs/security/features/verifiedboot

## Flash and restore

```sh
bash tools/mobile-flash/flash-mobile.sh BUNDLE_DIR DEVICE_SERIAL VERIFIED_BACKUP_DIR
bash tools/mobile-flash/restore-user-data.sh BACKUP_DIR DEVICE_SERIAL
```
Flashing still requires a device in its supported Fastboot mode, exact product match and typed confirmation. The restore helper copies contacts VCF to Download; the user confirms import. Restore private app data with app-specific or OEM migration.

## Build GUI package

From repository root: `bash tools/mobile-flash/build-gui.sh`. Output: `build/mobile-flash-gui/mobile-flash-gui.zip` and SHA-256 sidecar. CI may upload the GUI as a review artifact. Firmware bundles are not automatically uploaded because they may be proprietary, licensed or device-specific.
