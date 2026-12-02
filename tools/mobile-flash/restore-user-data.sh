#!/usr/bin/env bash
set -Eeuo pipefail
DIR="${1:?Usage: restore-user-data.sh BACKUP_DIR DEVICE_SERIAL}"
SERIAL="${2:?Usage: restore-user-data.sh BACKUP_DIR DEVICE_SERIAL}"
command -v adb >/dev/null || { echo "adb is required" >&2; exit 2; }
python3 - "$DIR" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]); m=json.loads((root/"backup-manifest.json").read_text())
if m.get("format")!="koronos-user-backup-v1": raise SystemExit("Unsupported backup format")
if "contacts.vcf" not in {x.get("path") for x in m.get("files",[])}: raise SystemExit("Contacts VCF is not covered by the backup manifest")
for x in m["files"]:
 p=root/x["path"]
 if not p.is_file() or p.stat().st_size!=x["size"] or hashlib.sha256(p.read_bytes()).hexdigest()!=x["sha256"]: raise SystemExit("Backup integrity failure: "+x["path"])
if not (root/"contacts.vcf").is_file(): raise SystemExit("Contacts VCF missing")
vcf=(root/"contacts.vcf").read_text(encoding="utf-8",errors="replace")
if "BEGIN:VCARD" not in vcf or "END:VCARD" not in vcf: raise SystemExit("Contacts VCF is invalid")
PY
adb devices | awk 'NR>1 && $2=="device" {print $1}' | grep -Fxq "$SERIAL" || { echo "Target device is not authorized/connected in ADB" >&2; exit 3; }
EXPECTED_MODEL="$(python3 - "$DIR/backup-manifest.json" <<'PYMODEL'
import json,sys
print(json.load(open(sys.argv[1]))["device_model"])
PYMODEL
)"
ACTUAL_MODEL="$(adb -s "$SERIAL" shell getprop ro.product.model 2>/dev/null | tr -d '\r')"
if [[ -z "$ACTUAL_MODEL" || "${ACTUAL_MODEL,,}" != "${EXPECTED_MODEL,,}" ]]; then
  echo "Restore target model mismatch: backup=$EXPECTED_MODEL device=$ACTUAL_MODEL" >&2
  exit 4
fi
if [[ -s "$DIR/installed-user-packages.txt" ]]; then
  CURRENT_PACKAGES="$(adb -s "$SERIAL" shell pm list packages -3 2>/dev/null | tr -d '\r' | sort)"
  MISSING_PACKAGES="$(comm -23 <(sort "$DIR/installed-user-packages.txt") <(printf '%s\n' "$CURRENT_PACKAGES" | sort) || true)"
  if [[ -n "$MISSING_PACKAGES" ]]; then
    printf "%s\n" "$MISSING_PACKAGES" > "$DIR/missing-app-packages.txt"
    echo "Some previously installed apps are absent; see $DIR/missing-app-packages.txt and reinstall from trusted stores."
  fi
fi
adb -s "$SERIAL" push "$DIR/contacts.vcf" /sdcard/Download/koronos-contacts-restore.vcf
echo "VCF copied to Download. Open it on the phone and confirm Contacts import."
echo "Review shared-storage files and restore selectively. Use app-specific/OEM migration for private app data."
