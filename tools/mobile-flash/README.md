# Mobile Upgrade and Firmware Center

## Preserve data before an upgrade

1. Run `bash tools/mobile-flash/backup-user-data.sh SERIAL BACKUP_DIR`. It copies user-accessible shared storage and records device/build identity.
2. On the phone, use Contacts > Export to create a VCF file and save it as `BACKUP_DIR/contacts.vcf`.
3. Run `bash tools/mobile-flash/verify-user-backup.sh BACKUP_DIR`. It requires the VCF and creates a SHA-256 manifest.
4. Keep an independent copy of the backup. Do not proceed if it cannot be read and verified.
5. After an OEM-authorized upgrade and successful boot, run `bash tools/mobile-flash/restore-user-data.sh BACKUP_DIR SERIAL`. The tool copies the VCF to Download; the user confirms the Contacts import.

Android restricts private app-data access. Use app-specific export/backup or OEM migration. Authenticator secrets, passkeys, hardware-bound keys, DRM, work-profile data and apps that opt out of backup may not migrate. Keep the old phone until important apps and accounts are verified.

## Authorized firmware only

Use OEM-signed firmware for the exact model, region, carrier, product codename, build and partition layout. The builder does not download or construct unknown firmware. The flash helper requires an explicit serial, exact Fastboot product match, verified image hashes, a verified backup manifest and typed confirmation. It will not bypass OEM authorization, bootloader locks, Verified Boot, FRP, anti-rollback or device-owner restrictions.

## Build GUI package

From repository root: `bash tools/mobile-flash/build-gui.sh`. Output: `build/mobile-flash-gui/mobile-flash-gui.zip` and SHA-256 sidecar. CI may upload the GUI as a review artifact. Firmware bundles are not automatically uploaded because they may be proprietary, licensed or device-specific.
