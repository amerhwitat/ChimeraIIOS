#!/bin/sh
# Install optical-media integration into a staged root (DESTDIR) or live system.
set -eu
ROOT="${DESTDIR:-}"
install -D -m 0755 "$(dirname "$0")/koronos-media-helper.sh" "$ROOT/usr/libexec/koronos-media-helper"
install -D -m 0644 "$(dirname "$0")/../../packaging/udev/80-koronos-optical-media.rules" "$ROOT/usr/lib/udev/rules.d/80-koronos-optical-media.rules"
install -D -m 0644 "$(dirname "$0")/../../packaging/systemd/koronos-optical-mount@.service" "$ROOT/etc/systemd/system/koronos-optical-mount@.service"
if [ -z "$ROOT" ]; then
  if command -v udevadm >/dev/null 2>&1; then udevadm control --reload-rules; fi
  if command -v systemctl >/dev/null 2>&1; then systemctl daemon-reload; fi
fi
printf 'Optical-media support installed under %s\n' "${ROOT:-/}"
