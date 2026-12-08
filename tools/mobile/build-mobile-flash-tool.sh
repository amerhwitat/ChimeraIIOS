#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
GUI="$ROOT/tools/mobile/chimera-mobile-flash-gui.py"
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || { echo "Python 3 is required" >&2; exit 2; }
"$PYTHON" -c 'import tkinter' >/dev/null 2>&1 || {
  echo "Python Tkinter is required (install the OS tkinter package)." >&2
  exit 2
}
[[ -f "$GUI" ]] || { echo "Mobile flash GUI missing: $GUI" >&2; exit 2; }
[[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]] || {
  echo "No graphical session detected; run this from a desktop session." >&2
  exit 2
}
exec "$PYTHON" "$GUI" "$@"
