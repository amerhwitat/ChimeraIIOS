#!/usr/bin/env bash
set -Eeuo pipefail
SERIAL="${1:?Usage: backup-user-data.sh DEVICE_SERIAL OUTPUT_DIR}"
OUT="${2:?Usage: backup-user-data.sh DEVICE_SERIAL OUTPUT_DIR}"
command -v adb >/dev/null || { echo "adb is required" >&2; exit 2; }
adb devices | awk 'NR>1 && $2=="device" {print $1}' | grep -Fxq "$SERIAL" || { echo "Device is not authorized/connected in ADB: $SERIAL" >&2; exit 3; }
mkdir -p "$OUT/shared-storage"
adb -s "$SERIAL" shell getprop ro.product.model > "$OUT/device-model.txt"
adb -s "$SERIAL" shell getprop ro.build.fingerprint > "$OUT/build-fingerprint.txt"
adb -s "$SERIAL" shell getprop ro.build.version.release > "$OUT/android-release.txt"
adb -s "$SERIAL" shell pm list packages -3 2>/dev/null | tr -d '\r' | sort > "$OUT/installed-user-packages.txt" || true
for dir in DCIM Pictures Movies Music Documents Download Android/media; do
  mkdir -p "$OUT/shared-storage/$dir"
  adb -s "$SERIAL" pull "/sdcard/$dir/." "$OUT/shared-storage/$dir/" || echo "WARN: partial/unavailable /sdcard/$dir" >&2
done
cat > "$OUT/CONTACTS-AND-APP-DATA.txt" <<'EOF'
Export contacts from the phone's Contacts app to contacts.vcf in this directory.
Private app data is not generically readable through ADB. Use app-specific or OEM
migration. Authenticator secrets, passkeys, work profiles, DRM and opt-out apps may
not migrate. Keep the old phone until all important apps and accounts are verified.
EOF
printf 'serial=%s\ncreated_utc=%s\n' "$SERIAL" "$(date -u +%FT%TZ)" > "$OUT/backup-metadata.txt"
echo "Shared storage copied. Export contacts to $OUT/contacts.vcf, then verify the backup."
