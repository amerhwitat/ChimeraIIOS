#!/bin/sh

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/chimera-driver-manager.sh

Usage:
  tools/chimera-driver-manager.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -eu
CONFIG=${CHIMERA_DRIVER_REPOSITORIES:-/etc/chimera/drivers/driver-repositories.json}
DB=/var/lib/chimera/drivers
LOG=/var/log/mesgs
CACHE="$DB/repository-cache"
QUARANTINE="$DB/quarantine"
mkdir -p "$CACHE" "$DB/downloads" "$QUARANTINE" "$DB/build" "$DB/state" "$LOG"
log(){ printf '[DRIVER] %s\n' "$*" >> "$LOG/mesgs" 2>/dev/null || true; }
have(){ command -v "$1" >/dev/null 2>&1; }
fetch(){
  url="$1"; out="$2"
  if have curl; then curl -fL --retry 2 --connect-timeout 10 -A 'ChimeraIIOS-DriverManager/1.0' "$url" -o "$out"
  elif have wget; then wget -q --tries=2 --timeout=20 --user-agent='ChimeraIIOS-DriverManager/1.0' -O "$out" "$url"
  else return 127; fi
}
inventory(){
  : > "$DB/state/hardware.inventory"
  if [ -d /sys/bus/pci/devices ]; then
    for d in /sys/bus/pci/devices/*; do
      [ -d "$d" ] || continue
      driver=unbound
      [ ! -L "$d/driver" ] || driver=$(basename "$(readlink "$d/driver" 2>/dev/null)" 2>/dev/null || echo unbound)
      printf 'pci %s vendor=%s device=%s class=%s driver=%s modalias=%s\n' "$(basename "$d")" "$(cat "$d/vendor" 2>/dev/null || echo unknown)" "$(cat "$d/device" 2>/dev/null || echo unknown)" "$(cat "$d/class" 2>/dev/null || echo unknown)" "$driver" "$(cat "$d/modalias" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"
    done
  fi
  if [ -d /sys/bus/usb/devices ]; then
    for d in /sys/bus/usb/devices/*:*; do
      [ -d "$d" ] || continue
      driver=unbound
      [ ! -L "$d/driver" ] || driver=$(basename "$(readlink "$d/driver" 2>/dev/null)" 2>/dev/null || echo unbound)
      printf 'usb %s vendor=%s device=%s manufacturer=%s product=%s driver=%s\n' "$(basename "$d")" "$(cat "$d/idVendor" 2>/dev/null || echo unknown)" "$(cat "$d/idProduct" 2>/dev/null || echo unknown)" "$(cat "$d/manufacturer" 2>/dev/null || echo unknown)" "$(cat "$d/product" 2>/dev/null || echo unknown)" "$driver" >> "$DB/state/hardware.inventory"
    done
  fi
  if [ -d /sys/class/net ]; then
    for d in /sys/class/net/*; do
      [ -e "$d" ] || continue
      driver=unknown
      [ ! -L "$d/device/driver" ] || driver=$(basename "$(readlink "$d/device/driver" 2>/dev/null)" 2>/dev/null || echo unknown)
      wireless=no
      [ ! -d "$d/wireless" ] || wireless=yes
      printf 'net %s driver=%s state=%s address=%s wireless=%s\n' "$(basename "$d")" "$driver" "$(cat "$d/operstate" 2>/dev/null || echo unknown)" "$(cat "$d/address" 2>/dev/null || echo unknown)" "$wireless" >> "$DB/state/hardware.inventory"
    done
  fi
  if [ -d /sys/class/drm ]; then
    for d in /sys/class/drm/card[0-9]*; do
      [ -e "$d" ] || continue
      driver=unknown
      [ ! -L "$d/device/driver" ] || driver=$(basename "$(readlink "$d/device/driver" 2>/dev/null)" 2>/dev/null || echo unknown)
      printf 'display %s driver=%s vendor=%s device=%s\n' "$(basename "$d")" "$driver" "$(cat "$d/device/vendor" 2>/dev/null || echo unknown)" "$(cat "$d/device/device" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"
    done
  fi
  if [ -d /sys/block ]; then
    for d in /sys/block/*; do
      [ -e "$d" ] || continue
      printf 'storage %s model=%s sectors=%s transport=%s\n' "$(basename "$d")" "$(cat "$d/device/model" 2>/dev/null || echo unknown)" "$(cat "$d/size" 2>/dev/null || echo unknown)" "$(cat "$d/device/transport" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"
    done
  fi
  if [ -r /proc/asound/cards ]; then
    while IFS= read -r line; do printf 'audio %s\n' "$line" >> "$DB/state/hardware.inventory"; done < /proc/asound/cards
  fi
  if [ -d /sys/class/video4linux ]; then
    for d in /sys/class/video4linux/*; do [ -e "$d" ] && printf 'camera %s name=%s\n' "$(basename "$d")" "$(cat "$d/name" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"; done
  fi
  if [ -d /sys/class/power_supply ]; then
    for d in /sys/class/power_supply/*; do [ -e "$d" ] && printf 'power %s type=%s status=%s\n' "$(basename "$d")" "$(cat "$d/type" 2>/dev/null || echo unknown)" "$(cat "$d/status" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"; done
  fi
  if [ -d /sys/class/input ]; then
    for d in /sys/class/input/event*; do [ -e "$d" ] && printf 'input %s name=%s\n' "$(basename "$d")" "$(cat "$d/device/name" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"; done
  fi
  if [ -d /sys/class/bluetooth ]; then
    for d in /sys/class/bluetooth/hci*; do [ -e "$d" ] && printf 'bluetooth %s address=%s\n' "$(basename "$d")" "$(cat "$d/address" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"; done
  fi
  if [ -d /sys/class/thermal ]; then
    for d in /sys/class/thermal/thermal_zone*; do [ -e "$d" ] && printf 'thermal %s type=%s temp=%s\n' "$(basename "$d")" "$(cat "$d/type" 2>/dev/null || echo unknown)" "$(cat "$d/temp" 2>/dev/null || echo unknown)" >> "$DB/state/hardware.inventory"; done
  fi
  while IFS= read -r line; do log "$line"; done < "$DB/state/hardware.inventory"
}
search(){
  inventory
  log "Searching configured driver, firmware and hardware-ID sources."
  if have wget || have curl; then
    fetch 'https://pci-ids.ucw.cz/v2.2/pci.ids' "$CACHE/pci.ids" 2>/dev/null || fetch 'https://pci-ids.ucw.cz/pci.ids' "$CACHE/pci.ids" 2>/dev/null || true
    [ -s "$CACHE/pci.ids" ] && log "PCI ID database refreshed" || log "PCI ID database refresh unavailable"
  else
    log "No network downloader available; retaining offline cache."
  fi
  log "Repository registry: $CONFIG"
  log "Native candidates: Chimera-native packages, Chimera source builds, and firmware."
  log "Foreign driver formats are quarantined until a Chimera compatibility provider validates them."
}
download_candidate(){
  url="$1"; expected="${2:-}"; name="${3:-$(basename "$url")}"
  case "$url" in https://*) ;; *) log "Refusing non-HTTPS driver URL: $url"; return 2;; esac
  case "$expected" in
    *[!0-9a-fA-F]*|'') log "Refusing driver download without a valid SHA-256"; return 2;;
  esac
  [ "${#expected}" -eq 64 ] || { log "Refusing malformed SHA-256"; return 2; }
  have sha256sum || { log "sha256sum is required; refusing unverified driver download"; return 127; }
  [ "$name" = "$(basename "$name")" ] || { log "Refusing unsafe driver filename"; return 2; }
  out="$DB/downloads/$name"
  fetch "$url" "$out" || { log "Download failed: $url"; return 1; }
  bytes=$(wc -c < "$out" | tr -d ' ')
  if [ "$bytes" -gt 2147483648 ]; then
    cp -f "$out" "$QUARANTINE/"
    log "Driver candidate exceeds 2 GiB policy limit: $name"
    return 1
  fi
  actual=$(sha256sum "$out" | awk '{print $1}')
  [ "$actual" = "$(printf '%s' "$expected" | tr 'A-F' 'a-f')" ] || { log "SHA-256 mismatch for $name"; cp -f "$out" "$QUARANTINE/"; return 1; }
  printf '%s  %s\n' "$actual" "$name" > "$out.sha256.verified"
  log "Downloaded and SHA-256-verified driver candidate: $out"
  printf '%s\n' "$out"
}
install_candidate(){
  file="$1"
  [ -f "$file" ] || { log "Candidate not found: $file"; return 1; }
  case "$file" in "$DB/downloads/"*) ;; *) log "Refusing candidate outside verified download staging"; return 2;; esac
  [ -f "$file.sha256.verified" ] || { log "Missing verified SHA-256 sidecar; quarantining candidate"; cp -f "$file" "$QUARANTINE/"; return 1; }
  have sha256sum || { log "sha256sum unavailable; refusing candidate"; return 127; }
  expected=$(awk 'NR==1 {print $1}' "$file.sha256.verified")
  actual=$(sha256sum "$file" | awk '{print $1}')
  [ "$expected" = "$actual" ] || { log "Staged candidate changed after verification; quarantining"; cp -f "$file" "$QUARANTINE/"; return 1; }
  case "$file" in
    *.chm-driver|*.chmfw)
      mkdir -p /lib/chimera/drivers/staged
      cp -f "$file" /lib/chimera/drivers/staged/
      log "Staged verified Chimera driver package; native installer/signature/ABI checks still required: $file";;
    *.ko|*.sys|*.dll|*.kext|*.dext|*.inf|*.fw|*.bin)
      cp -f "$file" "$QUARANTINE/"
      log "Quarantined raw or foreign driver artifact pending signed package validation: $file";;
    *) cp -f "$file" "$QUARANTINE/"; log "Unknown driver artifact quarantined: $file";;
  esac
}
case "${1:-search}" in
  inventory) inventory;;
  search|update) search;;
  download) download_candidate "${2:-}" "${3:-}" "${4:-}";;
  install) install_candidate "${2:-}";;
  daemon) while :; do search || true; sleep "${CHIMERA_DRIVER_REFRESH_SECONDS:-21600}"; done;;
  *) echo 'usage: chimera-driver-manager {inventory|search|update|download URL [SHA256] [NAME]|install FILE|daemon}'; exit 2;;
esac
