#!/bin/sh
# Poll block signatures so USB and optical media inserted after boot are mounted.
set -eu
MOUNT_TOOL=${CHIMERA_MOUNT_TOOL:-/bin/chimera-live-mounts.sh}
[ -x "$MOUNT_TOOL" ] || exit 1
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
