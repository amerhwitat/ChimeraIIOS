#!/usr/bin/env bash
# Safe Android OTA helper. No raw partition writes or security bypasses.
set -Eeuo pipefail
usage(){ echo "Usage: bash $0 devices | inspect SERIAL | verify OTA.zip PROFILE.json PUBLIC_KEY | sideload SERIAL OTA.zip PROFILE.json PUBLIC_KEY SERIAL:MODEL"; }
need(){ command -v "$1" >/dev/null 2>&1 || { echo "Missing dependency: $1" >&2; exit 127; }; }
verify(){
  local image="$1" profile="$2" key="$3"
  [[ -s "$image" && -s "$profile" && -s "$key" && -s "$image.sig" ]] || { echo "Image/profile/key/detached signature must exist." >&2; return 2; }
  jq -e '.schema=="CHIMERA-ANDROID-OTA-PROFILE-1" and .device.product and .device.model and .update.method=="adb-sideload" and .update.package_type=="ota-zip" and .update.allow_sideload==true and .update.data_policy=="preserve"' "$profile" >/dev/null
  openssl dgst -sha256 -verify "$key" -signature "$image.sig" "$image"
  sha256sum "$image"
}
[[ $# -ge 1 ]] || { usage; exit 2; }
case "$1" in
  -h|--help|help) usage ;;
  devices) need adb; need fastboot; echo "ADB:"; adb devices -l; echo "Fastboot (inventory only):"; fastboot devices -l ;;
  inspect)
    [[ $# -eq 2 ]] || { usage; exit 2; }; need adb
    adb -s "$2" get-state | grep -qx device || { echo "Device is not authorized in ADB." >&2; exit 4; }
    for prop in ro.product.manufacturer ro.product.model ro.product.device ro.build.version.release ro.build.fingerprint; do
      printf '%s=%s\n' "$prop" "$(adb -s "$2" shell getprop "$prop" | tr -d '\r')"
    done ;;
  verify) [[ $# -eq 4 ]] || { usage; exit 2; }; need jq; need openssl; need sha256sum; verify "$2" "$3" "$4" ;;
  sideload)
    [[ $# -eq 6 ]] || { usage; exit 2; }; need adb; need jq; need openssl; need sha256sum
    serial="$2"; image="$3"; profile="$4"; key="$5"; confirmation="$6"
    adb -s "$serial" get-state | grep -qx device || { echo "Connect and authorize the exact device first." >&2; exit 4; }
    product="$(adb -s "$serial" shell getprop ro.product.device | tr -d '\r')"
    model="$(adb -s "$serial" shell getprop ro.product.model | tr -d '\r')"
    jq -e --arg p "$product" --arg m "$model" '.device.product==$p and .device.model==$m' "$profile" >/dev/null || { echo "Exact device profile mismatch." >&2; exit 5; }
    verify "$image" "$profile" "$key"
    [[ "$confirmation" == "$serial:$model" ]] || { echo "Final argument must be $serial:$model" >&2; exit 6; }
    read -r -p "Type SIDeload to reboot this device into recovery: " answer
    [[ "$answer" == SIDeload ]] || { echo "Cancelled."; exit 7; }
    adb -s "$serial" reboot recovery
    adb -s "$serial" wait-for-sideload
    adb -s "$serial" sideload "$image"
    echo "Transfer completed; verify recovery result, reboot, and confirm build fingerprint." ;;
  *) usage; exit 2 ;;
esac
