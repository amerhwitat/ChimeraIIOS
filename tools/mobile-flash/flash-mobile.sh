#!/usr/bin/env bash
set -Eeuo pipefail
# Deliberately requires an explicit serial and interactive confirmation.
BUNDLE="${1:?Usage: flash-mobile.sh BUNDLE_DIR DEVICE_SERIAL}"
SERIAL="${2:?Select a device serial explicitly}"
command -v adb >/dev/null || { echo "adb is required" >&2; exit 2; }
command -v fastboot >/dev/null || { echo "fastboot is required" >&2; exit 2; }
[[ -d "$BUNDLE" && -f "$BUNDLE/firmware-manifest.json" ]] || { echo "Invalid bundle directory" >&2; exit 2; }
python3 - "$BUNDLE" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1]); m=json.loads((root/"firmware-manifest.json").read_text())
for x in m["images"]:
 p=root/x["file"]
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=x["sha256"]: raise SystemExit("Image missing or SHA-256 mismatch: "+str(p))
PY
echo "Connected ADB devices:"
adb devices -l
echo "Connected Fastboot devices:"
fastboot devices
if ! fastboot devices | awk '{print $1}' | grep -Fxq "$SERIAL"; then
 echo "Selected serial is not in Fastboot mode: $SERIAL" >&2
 echo "If it is in Android, inspect it with adb first, then use the OEM-approved reboot-to-bootloader procedure and rerun." >&2
 exit 3
fi
M="$BUNDLE/firmware-manifest.json"
MODEL="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["device_model"])' "$M")"
PRODUCT="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1])).get("fastboot_product",""))' "$M")"
echo "Manifest target: $MODEL"
if fastboot -s "$SERIAL" getvar product 2>&1 | grep -q .; then
 ACTUAL="$(fastboot -s "$SERIAL" getvar product 2>&1 | sed -n 's/.*product: *//p' | head -1 | tr -d '\r')"
 if [[ -n "$PRODUCT" && -n "$ACTUAL" && "$ACTUAL" != "$PRODUCT" ]]; then echo "Product mismatch: device=$ACTUAL manifest=$PRODUCT" >&2; exit 4; fi
fi
echo "WARNING: flashing can erase data or make a device unbootable."
echo "This tool will not unlock bootloaders, disable verified boot, bypass FRP, or evade OEM authorization."
read -r -p "Type exactly FLASH $SERIAL to continue: " CONFIRM
[[ "$CONFIRM" == "FLASH $SERIAL" ]] || { echo "Cancelled."; exit 5; }
python3 - "$M" <<'PY' | while IFS=$'\t' read -r part file; do
import json,sys
for x in json.load(open(sys.argv[1]))["images"]: print(x["partition"]+"\t"+x["file"])
PY
  echo "Flashing $part from $file"
  fastboot -s "$SERIAL" flash "$part" "$BUNDLE/$file"
done
echo "Flash commands completed. Verify the device-specific boot procedure and vendor release notes."
