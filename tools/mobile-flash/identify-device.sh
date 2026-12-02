#!/usr/bin/env bash
set -Eeuo pipefail
# Read-only identification. Never unlock, erase, alter boot state, or flash.
SERIAL="${1:-}"
if [[ -z "$SERIAL" ]]; then
  echo "Usage: identify-device.sh DEVICE_SERIAL" >&2
  echo "Connected Android devices:"; adb devices -l 2>/dev/null || true
  echo "Connected Fastboot devices:"; fastboot devices 2>/dev/null || true
  exit 2
fi
command -v adb >/dev/null || { echo "adb (Android platform-tools) is required" >&2; exit 2; }
command -v fastboot >/dev/null || { echo "fastboot (Android platform-tools) is required" >&2; exit 2; }
if adb devices | awk 'NR>1 && $2=="device" {print $1}' | grep -Fxq "$SERIAL"; then
  getprop() { adb -s "$SERIAL" shell getprop "$1" 2>/dev/null | tr -d '\r'; }
  printf 'transport=adb\nserial=%s\nmanufacturer=%s\nmodel=%s\ndevice=%s\nboard=%s\nandroid_release=%s\nbuild_id=%s\nfingerprint=%s\n' \
    "$SERIAL" "$(getprop ro.product.manufacturer)" "$(getprop ro.product.model)" \
    "$(getprop ro.product.device)" "$(getprop ro.product.board)" \
    "$(getprop ro.build.version.release)" "$(getprop ro.build.id)" "$(getprop ro.build.fingerprint)"
  echo "bootloader_state=not_read_from_android"
  echo "Note: use the manufacturer's documented procedure to enter its supported flashing mode."
  exit 0
fi
if fastboot devices | awk '{print $1}' | grep -Fxq "$SERIAL"; then
  vars="$(fastboot -s "$SERIAL" getvar all 2>&1 || true)"
  printf '%s\n' "$vars" | grep -Ei 'product:|variant:|version-bootloader:|unlocked:|secure:|anti:' || true
  echo "transport=fastboot"
  echo "serial=$SERIAL"
  echo "This report is informational; it does not unlock or change device security state."
  exit 0
fi
echo "Serial is not present in adb or fastboot: $SERIAL" >&2
exit 3
