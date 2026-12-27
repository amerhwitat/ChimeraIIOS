#!/usr/bin/env bash
# Optional, explicit host dependency bootstrap with provider fallback.
set -Eeuo pipefail
if [[ "${CHIMERA_INSTALL_BUILD_DEPS:-0}" != 1 ]]; then
  echo "Build dependency auto-install is disabled. Set CHIMERA_INSTALL_BUILD_DEPS=1 to opt in." >&2
  exit 2
fi
if (( EUID == 0 )); then SUDO=(); elif command -v sudo >/dev/null 2>&1; then SUDO=(sudo); else
  echo "Installing build dependencies requires root or sudo." >&2; exit 2
fi
have(){ command -v "$1" >/dev/null 2>&1; }
missing=()
for cmd in docker cpio grub-mkrescue xorriso mksquashfs; do have "$cmd" || missing+=("$cmd"); done
if ! printf '#include <errno.h>\\n#include <unistd.h>\\nint main(void){return 0;}\\n' | cc -std=c11 -x c -fsyntax-only - >/dev/null 2>&1; then
  missing+=("libc-development-headers")
fi
(("${#missing[@]}" == 0)) && { echo "All required host build tools are already available."; exit 0; }
printf '[chimera-build-deps] Missing tools: %s\n' "${missing[*]}"
failed=()
try_provider(){
  local manager="$1"; shift
  echo "[chimera-build-deps] Trying $manager for missing host build tools..."
  case "$manager" in
    apt)
      "${SUDO[@]}" apt-get update && "${SUDO[@]}" apt-get install -y build-essential libc6-dev docker.io cpio grub-pc-bin grub-efi-amd64-bin xorriso squashfs-tools busybox-static ;;
    dnf|yum)
      "${SUDO[@]}" "$manager" install -y gcc gcc-c++ glibc-devel docker cpio grub2-tools-extra grub2-efi-x64-modules xorriso squashfs-tools busybox ;;
    pacman)
      "${SUDO[@]}" pacman -Sy --needed --noconfirm base-devel docker cpio grub xorriso squashfs-tools busybox ;;
    zypper)
      "${SUDO[@]}" zypper --non-interactive refresh && "${SUDO[@]}" zypper --non-interactive install gcc gcc-c++ glibc-devel docker cpio grub2 xorriso squashfs ;;
    apk)
      "${SUDO[@]}" apk update && "${SUDO[@]}" apk add build-base musl-dev docker-cli cpio grub xorriso squashfs-tools busybox ;;
    xbps)
      "${SUDO[@]}" xbps-install -Sy gcc glibc-devel docker cpio grub xorriso squashfs-tools busybox ;;
    emerge)
      "${SUDO[@]}" emerge --sync && "${SUDO[@]}" emerge sys-devel/gcc sys-libs/glibc app-containers/docker app-arch/cpio sys-boot/grub app-cdr/xorriso sys-fs/squashfs-tools app-misc/busybox ;;
    *) return 2 ;;
  esac
}
attempted=0
for manager in apt dnf yum pacman zypper apk xbps-install emerge; do
  case "$manager" in
    apt) have apt-get || continue ;;
    dnf|yum|pacman|zypper|apk|emerge) have "$manager" || continue ;;
    xbps-install) have xbps-install || continue; manager=xbps ;;
  esac
  attempted=1
  if try_provider "$manager"; then
    missing=()
    for cmd in docker cpio grub-mkrescue xorriso mksquashfs; do have "$cmd" || missing+=("$cmd"); done
    if ! printf '#include <errno.h>\\n#include <unistd.h>\\nint main(void){return 0;}\\n' | cc -std=c11 -x c -fsyntax-only - >/dev/null 2>&1; then
      missing+=("libc-development-headers")
    fi
    (("${#missing[@]}" == 0)) && { echo "[chimera-build-deps] Required tools are now available."; exit 0; }
    printf '[chimera-build-deps] Provider %s returned success but tools remain missing: %s\n' "$manager" "${missing[*]}" >&2
  else
    failed+=("$manager")
    printf '[chimera-build-deps] Provider %s failed; trying another available provider.\n' "$manager" >&2
  fi
done
echo "[chimera-build-deps] Dependency bootstrap failed. Providers attempted: ${failed[*]:-none}; attempted_any=$attempted" >&2
echo "Install build-essential/libc6-dev (or the matching libc development package), Docker, cpio, GRUB rescue tools, xorriso and squashfs-tools manually, then retry." >&2
exit 1
