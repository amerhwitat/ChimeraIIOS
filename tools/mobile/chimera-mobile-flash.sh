#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS Mobile Edition Flash Tool

Usage:
  tools/mobile/chimera-mobile-flash.sh [gui|ports|detect|power-on|rom-discover|build|flash|--dry-run]

Commands:
  gui             Launch the Tkinter mobile device GUI (default).
  ports           Scan USB, ADB/Fastboot, Apple usbmux, MTP, serial and USB4.
  detect          Inspect the connected Android device and hardware/software facts.
  power-on        Request a normal wake/reboot operation; no security bypass.
  rom-discover    Discover public firmware/ROM/security metadata for a detected target.
  build           Create a device-aware research package only for an exact device profile.
  flash           Disabled until exact vendor-authorized partition images are available.
  --dry-run       Build/verify the research package without writing a phone.

Safety:
  Generic partition flashing is disabled. No OEM authorization, bootloader,
  Verified Boot, Activation Lock, FRP or MDM bypass is implemented.
  For owner-authorized upgrades, use the GUI's plan/backup/apply workflow with
  exact-device manifests and vendor-approved images. The official OEM unlock
  flow is required before Fastboot writes.
CHIMERA_HELP
  exit 0
fi
set -Eeuo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"
GUI="$SCRIPT_DIR/chimera-mobile-flash-gui.py"
BUILDER="$SCRIPT_DIR/chimera-mobile-build.py"
DISCOVERY="$SCRIPT_DIR/chimera-mobile-rom-discovery.py"
SCANNER="$SCRIPT_DIR/chimera-device-port-scan.py"
die(){ echo "[ERROR] $*" >&2; exit 1; }
need(){ command -v "$1" >/dev/null 2>&1 || die "missing dependency: $1"; }
COMMAND="${1:-gui}"

case "$COMMAND" in
  gui|--gui)
    need python3; [[ -f "$GUI" ]] || die "GUI not found: $GUI"
    [[ -f "$BUILDER" ]] || die "mobile builder not found: $BUILDER"
    python3 -c 'import tkinter' >/dev/null 2>&1 || die "Python Tkinter is not installed."
    [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]] || die "No graphical display detected."
    exec python3 "$GUI"
    ;;
  ports|port-scan|usb|usb-scan)
    need python3; [[ -f "$SCANNER" ]] || die "universal port scanner not found: $SCANNER"
    exec python3 "$SCANNER" --json
    ;;
  detect|inspect)
    need python3; exec python3 "$BUILDER" --detect ;;
  power-on|wake)
    need adb; need python3; command -v fastboot >/dev/null 2>&1 || die "fastboot required."
    exec python3 "$BUILDER" --detect --power-on
    ;;
  rom-discover|discover-roms)
    need adb; need python3; [[ -f "$DISCOVERY" ]] || die "ROM discovery engine not found."
    exec python3 "$BUILDER" --discover-roms
    ;;
  build)
    need adb; need python3; exec python3 "$BUILDER" --build ;;
  flash)
    die "Direct ROM flashing is disabled: generated packages are research payloads, not vendor-authorized partition images. Use the data-preserving upgrade planner with an exact device manifest and official OEM-authorized firmware."
    ;;
  generic-flash)
    die "Generic partition flashing is disabled. Use a verified exact-device profile and vendor-authorized firmware workflow."
    ;;
  --dry-run)
    need python3; python3 "$BUILDER" --build
    echo "[DRY-RUN] Device-specific build and artifact verification completed; no phone partitions were written."
    ;;
  -h|--help|help)
    cat <<'EOF'
Chimera II OS Mobile Edition Flash Tool
  (no argument)       Aurora GUI
  ports               Scan USB, udev/sysfs, ADB, Fastboot, Apple usbmux, MTP, serial and Thunderbolt/USB4
  detect              Full host scan + Android hardware/software inspection
  inspect             Alias for detect
  power-on            Reboot a detected Fastboot phone into Android, then inspect it
  rom-discover        Discover exact-device public ROM/firmware/security metadata
  build               Build only for an exact matched Chimera device profile
  flash               Disabled until exact vendor-authorized partition images exist
  generic-flash       Disabled: generic partition writes are not supported
  --dry-run            Build/verify without writing a phone

Generic partition writes are intentionally disabled. Flashing requires a verified exact-device profile.
EOF
    ;;
  *) die "unknown command: $COMMAND";;
esac
