#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/dist/mobile-flash-tool"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required" >&2; exit 2; }
"$PYTHON" -m py_compile \
  "$ROOT/tools/mobile/chimera-mobile-flash-gui.py" \
  "$ROOT/tools/mobile/chimera-mobile-build.py" \
  "$ROOT/tools/mobile/chimera-device-port-scan.py" \
  "$ROOT/tools/mobile/chimera-mobile-rom-discovery.py" \
  "$ROOT/tools/mobile/chimera-mobile-upgrade.py"
if [[ "${1:-}" == "--package-only" ]]; then shift; else
  command -v sha256sum >/dev/null 2>&1 || { echo "sha256sum is required" >&2; exit 2; }
fi
mkdir -p "$OUT/tools/mobile"
for f in chimera-mobile-flash-gui.py chimera-mobile-build.py chimera-device-port-scan.py chimera-mobile-rom-discovery.py chimera-mobile-upgrade.py chimera-mobile-flash.sh; do
  install -m 0644 "$ROOT/tools/mobile/$f" "$OUT/tools/mobile/$f"
done
install -m 0644 "$ROOT/tools/mobile/README.md" "$OUT/tools/mobile/README.md"
cat > "$OUT/launch-mobile-flash-tool.sh" <<'LAUNCH'
#!/usr/bin/env bash
set -Eeuo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required" >&2; exit 2; }
"$PYTHON" -c 'import tkinter' >/dev/null 2>&1 || { echo "Install Python Tkinter first" >&2; exit 2; }
[[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]] || { echo "No graphical session" >&2; exit 2; }
exec "$PYTHON" "$HERE/tools/mobile/chimera-mobile-flash-gui.py" "$@"
LAUNCH
chmod 0755 "$OUT/launch-mobile-flash-tool.sh"
if command -v sha256sum >/dev/null 2>&1; then
  (cd "$OUT" && find tools -type f -print0 | sort -z | xargs -0 sha256sum) > "$OUT/SHA256SUMS"
fi
echo "Mobile Flash Tool source package staged at: $OUT"
