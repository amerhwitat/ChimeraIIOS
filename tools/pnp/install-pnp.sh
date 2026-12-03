#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DESTDIR="${DESTDIR:-}"
[[ -n "$DESTDIR" ]] || DESTDIR="/"
install -D -m 0755 "$ROOT/tools/pnp/pnp_manager.py" "$DESTDIR/usr/lib/chimera/tools/pnp/pnp_manager.py"
install -D -m 0644 "$ROOT/drivers/catalog/nic-reference-catalog.json" "$DESTDIR/usr/share/chimera/drivers/nic-reference-catalog.json"
install -D -m 0755 "$ROOT/tools/pnp/koronos-pnp" "$DESTDIR/usr/bin/koronos-pnp"
install -D -m 0644 "$ROOT/packaging/systemd/koronos-pnp-scan.service" "$DESTDIR/usr/lib/systemd/system/koronos-pnp-scan.service"
mkdir -p "$DESTDIR/etc/systemd/system/multi-user.target.wants"
ln -sfn /usr/lib/systemd/system/koronos-pnp-scan.service "$DESTDIR/etc/systemd/system/multi-user.target.wants/koronos-pnp-scan.service"
echo "[INFO] Read-only PnP scanner installed; driver activation remains approval/signature/qualification gated."
