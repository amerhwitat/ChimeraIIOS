#!/bin/sh
# Poll block signatures so USB and optical media inserted after boot are mounted.
set -eu
MOUNT_TOOL=${CHIMERA_MOUNT_TOOL:-}
if [ -z "$MOUNT_TOOL" ]; then
  for candidate in /bin/chimera-live-mounts.sh /usr/local/bin/chimera-live-mounts; do
    if [ -x "$candidate" ]; then MOUNT_TOOL=$candidate; break; fi
  done
fi
[ -n "$MOUNT_TOOL" ] && [ -x "$MOUNT_TOOL" ] || exit 1
signature(){ blkid 2>/dev/null | sort || true; }
last="$(signature)"
while :; do
  sleep 5
  current="$(signature)"
  if [ "$current" != "$last" ]; then
    "$MOUNT_TOOL" auto || true
    last="$(signature)"
  fi
done
