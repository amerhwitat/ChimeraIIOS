#!/usr/bin/env bash
set -Eeuo pipefail
# Read-only Android identity capture. Run while Android is booted and ADB-authorized.
SERIAL="${1:-}"
OUTPUT_JSON="${2:-}"
if [[ -z "$SERIAL" ]]; then
  echo "Usage: identify-device.sh DEVICE_SERIAL [OUTPUT_JSON]" >&2
  echo "Connected Android devices:"; adb devices -l 2>/dev/null || true
  echo "Connected Fastboot devices:"; fastboot devices 2>/dev/null || true
  exit 2
fi
command -v adb >/dev/null || { echo "adb (Android platform-tools) is required" >&2; exit 2; }
command -v fastboot >/dev/null || { echo "fastboot (Android platform-tools) is required" >&2; exit 2; }
if adb devices | awk 'NR>1 && $2=="device" {print $1}' | grep -Fxq "$SERIAL"; then
  getprop() { adb -s "$SERIAL" shell getprop "$1" 2>/dev/null | tr -d '\r'; }
  MANUFACTURER="$(getprop ro.product.manufacturer)"
  MODEL="$(getprop ro.product.model)"
  DEVICE="$(getprop ro.product.device)"
  BOARD="$(getprop ro.product.board)"
  RELEASE="$(getprop ro.build.version.release)"
  BUILD_ID="$(getprop ro.build.id)"
  FINGERPRINT="$(getprop ro.build.fingerprint)"
  printf 'transport=adb\nserial=%s\nmanufacturer=%s\nmodel=%s\ndevice=%s\nboard=%s\nandroid_release=%s\nbuild_id=%s\nfingerprint=%s\n' \
    "$SERIAL" "$MANUFACTURER" "$MODEL" "$DEVICE" "$BOARD" "$RELEASE" "$BUILD_ID" "$FINGERPRINT"
  if [[ -n "$OUTPUT_JSON" ]]; then
    python3 - "$OUTPUT_JSON" "$SERIAL" "$MANUFACTURER" "$MODEL" "$DEVICE" "$BOARD" "$RELEASE" "$BUILD_ID" "$FINGERPRINT" <<'PY'
import json,pathlib,sys
out,serial,manufacturer,model,device,board,release,build,fingerprint=sys.argv[1:]
pathlib.Path(out).write_text(json.dumps({"transport":"adb","serial":serial,"manufacturer":manufacturer,"model":model,"device":device,"board":board,"android_release":release,"build_id":build,"fingerprint":fingerprint},indent=2)+"\n",encoding="utf-8")
PY
    echo "identity_json=$OUTPUT_JSON"
  fi
  echo "bootloader_state=not_read_from_android"
  echo "Run this command before entering the OEM-supported Fastboot mode."
  exit 0
fi
if fastboot devices | awk '{print $1}' | grep -Fxq "$SERIAL"; then
  vars="$(fastboot -s "$SERIAL" getvar all 2>&1 || true)"
  printf '%s\n' "$vars" | grep -Ei 'product:|variant:|version-bootloader:|unlocked:|secure:|anti:' || true
  echo "transport=fastboot"
  echo "serial=$SERIAL"
  echo "This Fastboot report is informational. Capture the full Android identity JSON while Android is booted."
  exit 0
fi
echo "Serial is not present in adb or fastboot: $SERIAL" >&2
exit 3
