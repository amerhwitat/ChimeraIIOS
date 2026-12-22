#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: scripts/chimera-iso-terminal-shell-hook.sh

Usage:
  scripts/chimera-iso-terminal-shell-hook.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
# ISO-build hook for build-chimera-iso.sh.
# Source this hook immediately before the rootfs is packaged into squashfs/ISO.
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# sudo -E may preserve the caller's HOME while the process runs as root.
# Rustup refuses that mismatch; use root's real home for build-host tools.
if [[ "$(id -u)" == 0 && "${HOME:-/root}" != "/root" ]]; then export HOME=/root; fi
export CHIMERA_ROOTFS_DIR="${CHIMERA_ROOTFS_DIR:?build-chimera-iso.sh must export CHIMERA_ROOTFS_DIR}"
export CHIMERA_TERMINAL_MODE="${CHIMERA_TERMINAL_MODE:-source-first}"
export CHIMERA_SHELL_MODE="${CHIMERA_SHELL_MODE:-source-first}"
export CHIMERA_TERMINAL_CACHE="${CHIMERA_TERMINAL_CACHE:-/var/tmp/chimera-terminal-cache-${UID:-$(id -u)}}"
export CHIMERA_SHELL_CACHE="${CHIMERA_SHELL_CACHE:-/var/tmp/chimera-shell-cache-${UID:-$(id -u)}}"
mkdir -p "$CHIMERA_ROOTFS_DIR"

# WezTerm's X11 backend probes x11-xcb through pkg-config. Ubuntu's base
# runner can have X11 itself but omit the x11-xcb development package,
# causing the Rust build to fail before it emits the terminal executable.
# This is a build-host dependency only; target-rootfs provider validation
# still requires the resulting ELF to match CHIMERA_TARGET_ARCH.
if command -v apt-get >/dev/null 2>&1 && ! pkg-config --exists x11-xcb 2>/dev/null; then
  if [[ "$(id -u)" != 0 ]]; then
    echo "[CHIMERA-TERMINAL] libx11-xcb-dev is missing and cannot be installed without root" >&2
    exit 2
  fi
  apt-get update -o Acquire::Retries=5
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends pkg-config libx11-xcb-dev
fi

bash "$ROOT/scripts/import-aurora-terminal-shell-suite.sh"
bash "$ROOT/aurora/terminals/install-desktop-entries.sh"
# Copy the shell launcher into the image.
install -Dm0755 "$ROOT/aurora/shells/launch-shell.sh" "$CHIMERA_ROOTFS_DIR/usr/lib/chimera/aurora/launch-shell.sh"
printf '[CHIMERA-ISO] Aurora terminal/shell suite staged: %s\n' "$CHIMERA_ROOTFS_DIR"
