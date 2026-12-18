#!/usr/bin/env bash
# Register an already-installed Chimera EFI loader without replacing BootOrder.
set -euo pipefail
APPLY=0; ESP=""; TARGET_ROOT=""; LABEL="Chimera II OS"; LOADER='\EFI\CHIMERA\BOOTX64.EFI'
usage() { echo "Usage: $0 --esp MOUNTPOINT [--loader EFI_PATH] [--label NAME] --target-root INSTALLED_ROOT [--apply]"; }
while (($#)); do
  case "$1" in
    --esp) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; ESP="$2"; shift 2 ;;
    --loader) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; LOADER="$2"; shift 2 ;;
    --label) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; LABEL="$2"; shift 2 ;;\n    --target-root) [[ $# -ge 2 ]] || { usage >&2; exit 2; }; TARGET_ROOT="$2"; shift 2 ;;
    --apply) APPLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ -d /sys/firmware/efi ]] || { echo "Must be booted in UEFI mode." >&2; exit 3; }
[[ -n "$ESP" && -d "$ESP" ]] || { echo "--esp must be a mounted EFI System Partition." >&2; exit 4; }
command -v efibootmgr >/dev/null || { echo "efibootmgr is required." >&2; exit 5; }
command -v findmnt >/dev/null || { echo "findmnt is required." >&2; exit 5; }
command -v lsblk >/dev/null || { echo "lsblk is required." >&2; exit 5; }
SOURCE="$(findmnt -n -o SOURCE --target "$ESP")"
[[ -b "$SOURCE" ]] || { echo "ESP source is not a block device: $SOURCE" >&2; exit 6; }
PART="$(lsblk -n -o PARTN "$SOURCE" | tr -d ' ')"
PARENT="$(lsblk -n -o PKNAME "$SOURCE" | head -n1 | tr -d ' ')"
[[ -n "$PART" && -n "$PARENT" ]] || { echo "Cannot safely resolve ESP disk/partition." >&2; exit 7; }
DISK="/dev/$PARENT"
[[ -b "$DISK" ]] || { echo "Resolved parent disk is not a block device: $DISK" >&2; exit 7; }
REL="${LOADER//\\//}"
REL="${REL#/}"
[[ -f "$ESP/$REL" ]] || { echo "EFI loader not found: $ESP/$REL" >&2; exit 8; }
BEFORE="$(efibootmgr | sed -n 's/^BootOrder: *//p' | head -n1)"
echo "ESP: $SOURCE (disk $DISK, partition $PART)"
echo "EFI loader: $LOADER"
echo "Existing BootOrder: ${BEFORE:-<empty>}"
echo "The new Chimera entry will be appended; existing entries are not intentionally reordered."
if (( ! APPLY )); then echo "DRY RUN: no EFI variables changed. Re-run with --apply --target-root INSTALLED_ROOT."; exit 0; fi\n[[ -n "$TARGET_ROOT" && -d "$TARGET_ROOT" ]] || { echo "--apply requires an existing --target-root for the installed OS." >&2; exit 10; }
efibootmgr --create --disk "$DISK" --part "$PART" --label "$LABEL" --loader "$LOADER"
AFTER="$(efibootmgr | sed -n 's/^BootOrder: *//p' | head -n1)"
if [[ -n "$BEFORE" && "$AFTER" != "$BEFORE,"* ]]; then
  echo "Firmware did not append the new entry while preserving the previous BootOrder." >&2
  efibootmgr --bootorder "$BEFORE" || true
  exit 9
fi
STATE_DIR="$TARGET_ROOT/var/lib/chimera/boot"\nmkdir -p "$STATE_DIR"\n{\n  echo "boot_order_before=${BEFORE}"\n  echo "boot_order_after=${AFTER}"\n  echo\n  efibootmgr -v\n} > "$STATE_DIR/firmware-boot-order.txt"\nsync\necho "Registered Chimera UEFI entry and saved firmware boot order to $STATE_DIR/firmware-boot-order.txt"\necho "Verified BootOrder: ${AFTER:-<empty>}"
