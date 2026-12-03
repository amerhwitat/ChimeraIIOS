#!/bin/sh
# Safe optical-media automount helper. Intended to be invoked by a systemd
# template service from a narrowly scoped udev ID_CDROM rule.
set -eu
ACTION="${1:-}"
DEVICE_NAME="${2:-}"
MEDIA_ROOT="/media"
case "$DEVICE_NAME" in
  ''|*[!A-Za-z0-9._-]*) echo "invalid block-device name" >&2; exit 2 ;;
esac
DEV="/dev/$DEVICE_NAME"
SYS="/sys/class/block/$DEVICE_NAME"
[ -b "$DEV" ] || { echo "not a block device: $DEV" >&2; exit 1; }
[ -e "$SYS" ] || { echo "missing sysfs device" >&2; exit 1; }
case "$ACTION" in
 mount)
   command -v udevadm >/dev/null 2>&1 || exit 1
   PROPS="$(udevadm info --query=property --name="$DEV" 2>/dev/null || true)"
   printf '%s\n' "$PROPS" | grep -qx 'ID_CDROM=1' || {
     echo "refusing non-optical device" >&2; exit 1;
   }
   command -v blkid >/dev/null 2>&1 || exit 1
   FSTYPE="$(blkid -o value -s TYPE "$DEV" 2>/dev/null || true)"
   [ -n "$FSTYPE" ] || { echo "no recognized filesystem" >&2; exit 1; }
   LABEL="$(blkid -o value -s LABEL "$DEV" 2>/dev/null || true)"
   [ -n "$LABEL" ] || LABEL="optical-$DEVICE_NAME"
   # Restrict labels to a safe single path component.
   SAFE_LABEL="$(printf '%s' "$LABEL" | tr -cd 'A-Za-z0-9._-')"
   [ -n "$SAFE_LABEL" ] || SAFE_LABEL="optical-$DEVICE_NAME"
   mkdir -p "$MEDIA_ROOT"
   TARGET="$MEDIA_ROOT/$SAFE_LABEL"
   if mountpoint -q "$TARGET"; then
     echo "already mounted: $TARGET"; exit 0
   fi
   mkdir -p "$TARGET"
   mount -t "$FSTYPE" -o ro,nosuid,nodev,noexec "$DEV" "$TARGET"
   printf '%s mounted at %s\n' "$DEV" "$TARGET"
   ;;
 unmount)
   TARGET="${3:-}"
   case "$TARGET" in "$MEDIA_ROOT"/*) ;; *) echo "target must be below /media" >&2; exit 2 ;; esac
   [ -d "$TARGET" ] && mountpoint -q "$TARGET" || { echo "not mounted" >&2; exit 1; }
   SOURCE="$(findmnt -n -o SOURCE --target "$TARGET" 2>/dev/null || true)"
   [ "$SOURCE" = "$DEV" ] || { echo "mount source does not match requested device" >&2; exit 1; }
   umount -- "$TARGET"
   rmdir -- "$TARGET" 2>/dev/null || true
   printf '%s unmounted\n' "$TARGET"
   ;;
 *) echo "usage: $0 {mount|unmount} DEVICE_NAME [MEDIA_PATH]" >&2; exit 2 ;;
esac
