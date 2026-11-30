#!/usr/bin/env bash
set -Eeuo pipefail

usage() {
  cat <<'HELP'
Aurora native shell launcher

Usage:
  launch-shell.sh [--list] [shell] [shell-arguments...]

Shells:
  sh bash dash ash zsh ksh mksh oksh csh tcsh fish yash elvish nu xonsh pwsh cmd

The registry is a candidate inventory. A shell starts only when its native
Chimera executable/provider is installed. Windows cmd.exe and Windows
PowerShell 5.1 are not redistributed; "cmd" means the planned clean-room
Chimera CMD-compatible interpreter. PowerShell 7 requires the .NET runtime.
HELP
}

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" ]]; then usage; exit 0; fi
if [[ "${1:-}" == "--list" ]]; then
  printf '%s\n' sh bash dash ash zsh ksh mksh oksh csh tcsh fish yash elvish nu xonsh pwsh cmd
  exit 0
fi

shell="${1:-bash}"
if (($#)); then shift; fi
bin=""
args=()
case "$shell" in
  sh) bin="/bin/sh" ;;
  bash) bin="/usr/bin/bash"; args=(--noprofile --norc) ;;
  dash) bin="/usr/bin/dash" ;;
  ash) bin="/bin/busybox"; args=(ash) ;;
  zsh) bin="/usr/bin/zsh"; args=(-f) ;;
  ksh) bin="/usr/bin/ksh" ;;
  mksh) bin="/usr/bin/mksh" ;;
  oksh) bin="/usr/bin/oksh" ;;
  csh) bin="/usr/bin/csh" ;;
  tcsh) bin="/usr/bin/tcsh" ;;
  fish) bin="/usr/bin/fish"; args=(--no-config) ;;
  yash) bin="/usr/bin/yash" ;;
  elvish) bin="/usr/bin/elvish" ;;
  nu|nushell) bin="/usr/bin/nu"; args=(--no-config-file) ;;
  xonsh) bin="/usr/bin/xonsh" ;;
  pwsh|powershell) bin="/usr/bin/pwsh"; args=(-NoLogo -NoProfile) ;;
  cmd|command) bin="/usr/bin/chimera-cmd" ;;
  *) printf 'Unknown Chimera shell: %s\n' "$shell" >&2; usage >&2; exit 2 ;;
esac

if [[ "$bin" == */* ]]; then
  [[ -x "$bin" ]] || { printf 'Chimera shell unavailable: %s (%s is not installed)\n' "$shell" "$bin" >&2; exit 127; }
else
  command -v "$bin" >/dev/null 2>&1 || { printf 'Chimera shell unavailable: %s (%s provider not installed)\n' "$shell" "$bin" >&2; exit 127; }
fi
exec "$bin" "${args[@]}" "$@"
