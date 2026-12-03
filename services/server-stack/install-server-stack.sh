#!/usr/bin/env bash
set -Eeuo pipefail
SOURCE="${CHIMERA_SERVER_STACK_SOURCE:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
DESTDIR="${DESTDIR:-}"
[[ -f "$SOURCE/server-profiles.json" && -f "$SOURCE/chimera-server-stack" ]] || { echo "server-stack source files missing" >&2; exit 2; }
install -d "$DESTDIR/usr/lib/chimera/server-stack" "$DESTDIR/usr/bin"
install -m 0644 "$SOURCE/server-profiles.json" "$DESTDIR/usr/lib/chimera/server-stack/server-profiles.json"
install -m 0755 "$SOURCE/chimera-server-stack" "$DESTDIR/usr/lib/chimera/server-stack/chimera-server-stack"
cat > "$DESTDIR/usr/bin/chimera-server-stack" <<'EOF'
#!/usr/bin/env bash
exec /usr/lib/chimera/server-stack/chimera-server-stack "$@"
EOF
chmod 0755 "$DESTDIR/usr/bin/chimera-server-stack"
