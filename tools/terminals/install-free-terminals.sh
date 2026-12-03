#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/terminals/install-free-terminals.sh

Usage:
  tools/terminals/install-free-terminals.sh [options]

Options:
  -h, --help    Show this help and exit successfully.

Installs the terminal emulators listed in the Chimera terminal registry as
separate, unmodified distribution packages and registers a desktop entry for
each one. Third-party implementation text is never copied into Chimera II OS.

Environment:
  CHIMERA_TERMINAL_ROOT     install root (default /opt/chimera)
  CHIMERA_TERMINAL_CATALOG  registry path
  CHIMERA_TERMINAL_SKIP_APT set to 1 to only write metadata/desktop entries
CHIMERA_HELP
  exit 0
fi
set -euo pipefail
ROOT="${CHIMERA_TERMINAL_ROOT:-/opt/chimera}"
CATALOG="${CHIMERA_TERMINAL_CATALOG:-/build/repos/ChimeraIIOS/system/terminals/chimera-terminals.json}"
INVENTORY="${CHIMERA_TERMINAL_INVENTORY:-/build/repos/ChimeraIIOS/system/terminals/platform-shell-inventory.json}"
APP_DIR="/usr/share/applications"
META_DIR="$ROOT/share/chimera/terminals"
mkdir -p "$META_DIR" "$APP_DIR"

if [ -f "$CATALOG" ]; then
  install -m 0644 "$CATALOG" "$META_DIR/chimera-terminals.json"
else
  echo "[Chimera][TERMINALS][WARN] registry not found: $CATALOG" >&2
fi
if [ -f "$INVENTORY" ]; then
  install -m 0644 "$INVENTORY" "$META_DIR/platform-shell-inventory.json"
fi

# Read package names from the registry instead of hard-coding a second list.
mapfile -t PACKAGES < <(python3 - "$CATALOG" <<'PY'
import json,sys
try:
    data=json.load(open(sys.argv[1],encoding="utf-8"))
except Exception:
    raise SystemExit(0)
seen=set()
for t in data.get("terminals",[]):
    pkg=t.get("package") or t.get("binary")
    if pkg and pkg not in seen:
        seen.add(pkg)
        print(pkg)
PY
)

if [ "${CHIMERA_TERMINAL_SKIP_APT:-0}" != "1" ] && command -v apt-get >/dev/null 2>&1; then
  apt-get update -o Acquire::Retries=5
  candidates=()
  for p in "${PACKAGES[@]}"; do
    if apt-cache policy "$p" 2>/dev/null | grep -q 'Candidate:'; then
      candidates+=("$p")
    else
      echo "[Chimera][TERMINALS] package unavailable: $p"
    fi
  done
  for p in "${candidates[@]}"; do
    apt-get install -y --no-install-recommends "$p" || echo "[Chimera][TERMINALS][WARN] skipped package: $p"
  done
  rm -rf /var/lib/apt/lists/*
fi

# Desktop entries are generated from the same registry.
if [ -f "$CATALOG" ]; then
  python3 - "$CATALOG" "$APP_DIR" <<'PY'
import json,sys,shutil,pathlib
catalog,appdir=sys.argv[1],pathlib.Path(sys.argv[2])
data=json.load(open(catalog,encoding="utf-8"))
for t in data.get("terminals",[]):
    binary=t.get("binary","")
    if not binary or not shutil.which(binary):
        continue
    name=t.get("description_en") or t.get("id")
    name_ar=t.get("description_ar") or name
    entry=appdir/f"chimera-{t['id']}.desktop"
    entry.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Version=1.0\n"
        f"Name=Chimera: {name}\n"
        f"Name[ar]={name_ar}\n"
        "Comment=Chimera II OS terminal emulator\n"
        "Comment[ar]=محاكي طرفية في نظام شيميرا II\n"
        f"Exec={binary}\n"
        "Icon=utilities-terminal\n"
        "Terminal=false\n"
        "Categories=System;TerminalEmulator;Utility;Development;\n"
        "Keywords=terminal;shell;chimera;wayland;طرفية;شيميرا;\n"
        "StartupNotify=true\n",
        encoding="utf-8",
    )
PY
fi

echo "[Chimera][TERMINALS] metadata written to $META_DIR"
