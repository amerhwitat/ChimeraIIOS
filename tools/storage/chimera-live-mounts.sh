#!/bin/sh
# Read-only-first live/recovery media manager. Never formats or repairs media.
set -eu
say(){ printf '%s\n' "$*"; }
die(){ say "[MOUNT] ERROR: $*" >&2; exit 2; }
need_root(){ [ "$(id -u 2>/dev/null || echo 1)" = 0 ] || die "root privileges required"; }
safe_name(){ printf '%s' "${1##*/}" | tr -c 'A-Za-z0-9._-' '_'; }
mounted(){ grep -Fq " $1 " /proc/mounts 2>/dev/null; }
safe_target(){
  t=$1
  case "$t" in /mnt/*|/media/*) ;; *) die "mountpoint must be below /mnt or /media";; esac
  case "$t" in *"/../"*|*/..|*"/./"*|*/.) die "unsafe mountpoint";; esac
  [ "$t" != /mnt ] && [ "$t" != /media ] || die "cannot mount over the mount root"
  case "$t" in /mnt/*/*|/media/*/*) die "mountpoint must be a direct child of /mnt or /media";; esac
  [ ! -L "$t" ] || die "refusing symlink mountpoint: $t"
  printf '%s' "$t"
}
fs_type(){ blkid -o value -s TYPE "$1" 2>/dev/null || true; }
mount_device(){
  dev=$1; target=$(safe_target "$2"); mode=${3:-ro}
  [ -b "$dev" ] || die "not a block device: $dev"
  case "$mode" in ro|rw) ;; *) die "mode must be ro or rw";; esac
  fs=$(fs_type "$dev")
  case "$fs" in
    ext2|ext3|ext4|btrfs|xfs|vfat|msdos|exfat|ntfs|ntfs3|f2fs|iso9660|udf) ;;
    *) die "unsupported or unknown filesystem on $dev: ${fs:-unknown}";;
  esac
  mkdir -p "$target"
  mounted "$target" && die "already mounted: $target"
  opts="nodev,nosuid,noexec,$mode"
  mount -t "$fs" -o "$opts" "$dev" "$target" || die "mount failed: $dev ($fs)"
  say "[MOUNT] $dev ($fs) -> $target ($mode)"
}
mount_iso(){
  image=$1; target=$(safe_target "$2")
  [ -f "$image" ] && [ -r "$image" ] || die "ISO image is not readable: $image"
  mkdir -p "$target"
  mounted "$target" && die "already mounted: $target"
  mount -o loop,ro,nodev,nosuid,noexec "$image" "$target" || die "ISO mount failed: $image"
  say "[MOUNT] ISO $image -> $target (read-only)"
}
discover(){
  need_root
  mkdir -p /mnt /media
  count=0
  for dev in /dev/sd[a-z] /dev/sd[a-z][0-9]* /dev/vd[a-z] /dev/vd[a-z][0-9]* /dev/xvd[a-z] /dev/xvd[a-z][0-9]* /dev/nvme*n* /dev/mmcblk*p* /dev/mapper/* /dev/sr*; do
    [ -b "$dev" ] || continue
    fs=$(fs_type "$dev")
    [ -n "$fs" ] || continue
    case "$fs" in swap|crypto_LUKS|LVM2_member|linux_raid_member) say "[MOUNT] Detected $dev ($fs); activation is not automatic."; continue;; esac
    name=$(safe_name "$dev")
    case "$fs" in iso9660|udf) target="/media/$name";; *) target="/mnt/$name";; esac
    if mounted "$target"; then continue; fi
    if mount_device "$dev" "$target" ro; then count=$((count+1)); fi
  done
  # Mount ISO/UDF image files found on already mounted data partitions.
  find /mnt -type f \( -iname '*.iso' -o -iname '*.udf' \) -print 2>/dev/null | while IFS= read -r image; do
    [ -n "$image" ] || continue
    name=$(safe_name "$image"); name=${name%.*}; target="/media/$name"
    if ! mounted "$target"; then mount_iso "$image" "$target" || true; fi
  done
  say "[MOUNT] Discovery complete; newly mounted volumes: $count"
}
list_mounts(){
  say "== Block devices =="
  blkid 2>/dev/null || true
  say "== /mnt and /media mounts =="
  awk '$2 ~ /^\/(mnt|media)\// {print}' /proc/mounts 2>/dev/null || true
}
case "${1:-help}" in
  auto|discover) discover;;
  list|status) list_mounts;;
  mount-device)
    [ "$#" -ge 3 ] && [ "$#" -le 4 ] || die "mount-device DEVICE /mnt/NAME|/media/NAME [ro|rw]"
    need_root; mount_device "$2" "$3" "${4:-ro}";;
  mount-iso)
    [ "$#" -ge 3 ] && [ "$#" -le 3 ] || die "mount-iso IMAGE /media/NAME"
    need_root; mount_iso "$2" "$3";;
  umount)
    [ "$#" -eq 2 ] || die "umount /mnt/NAME|/media/NAME"
    need_root; target=$(safe_target "$2"); mounted "$target" || die "not mounted: $target"; umount "$target";;
  help|-h|--help)
    say "Usage: chimera-live-mounts.sh auto|list|mount-device DEVICE TARGET [ro|rw]|mount-iso IMAGE TARGET|umount TARGET"
    say "Automatic discovery mounts supported filesystems read-only under /mnt and optical/ISO media under /media."
    ;;
  *) die "unknown command: $1";;
esac
