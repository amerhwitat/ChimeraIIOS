#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: iso/chimera-live-iso.sh

Usage:
  iso/chimera-live-iso.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -euo pipefail

chimera_copy_if_distinct() {
    local src="$1"
    local dst="$2"

    mkdir -p "$(dirname "$dst")"

    local src_real dst_real
    src_real="$(realpath -m "$src")"
    dst_real="$(realpath -m "$dst")"

    if [[ "$src_real" == "$dst_real" ]]; then
        echo "[CHIMERA] SKIP self-copy: $src_real"
        return 0
    fi

    cp -f -- "$src" "$dst"
}

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$ROOT/build/chimera-live"
STAGE="$BUILD/iso-root"
OUT="${CHIMERA_OUTPUT_ISO:-$ROOT/build/iso/chimera-ii-os.iso}"
# grub-mkrescue uses mtools/mformat to create the EFI FAT image. Keep its
# temporary FAT image on a native Linux filesystem (important for WSL /mnt/c).
ISO_TMP="${CHIMERA_ISO_TMPDIR:-$(mktemp -d /tmp/chimera-iso.XXXXXX)}"
ISO_TMP_CREATED=1
cleanup() { if [[ "$ISO_TMP_CREATED" == "1" ]]; then rm -rf "$ISO_TMP"; fi; }
trap cleanup EXIT
mkdir -p "$ISO_TMP"
export TMPDIR="$ISO_TMP"
export MTOOLS_SKIP_CHECK=1
mkdir -p "$STAGE/boot/koronos" "$STAGE/boot/live" "$STAGE/boot/jasper" "$STAGE/boot/spitfire" "$STAGE/boot/installation" "$STAGE/boot/recovery" "$STAGE/boot/diagnostics" "$STAGE/install" "$STAGE/system" "$STAGE/desktop" "$STAGE/compat" "$STAGE/mobile" "$STAGE/drivers" "$STAGE/t" "$STAGE/network-tools" "$STAGE/opt/chimera/network-tools" "$(dirname "$OUT")"
copy_if_distinct() {
  local src="$1" dst="$2"
  if [[ -f "$src" && -f "$dst" ]] && [[ "$(readlink -f "$src")" == "$(readlink -f "$dst")" ]]; then
    return 0
  fi
  cp -f "$src" "$dst"
}
if [[ -n "${CHIMERA_KERNEL:-}" && -f "$CHIMERA_KERNEL" ]]; then
  copy_if_distinct "$CHIMERA_KERNEL" "$STAGE/boot/koronos/koronos.elf"
fi
cp "$ROOT/boot/livecd/live-manifest.json" "$STAGE/boot/live/live-manifest.json"
cp -a "$ROOT/installer" "$STAGE/install/installer-source"
cp -a "$ROOT/userland" "$STAGE/system/userland"
cp -a "$ROOT/desktop" "$STAGE/system/desktop"
if [[ -d "$ROOT/build/desktop" ]]; then cp -a "$ROOT/build/desktop/." "$STAGE/desktop/"; fi
if [[ -d "$ROOT/build/foreign" ]]; then cp -a "$ROOT/build/foreign/." "$STAGE/compat/"; fi
if [[ -d "$ROOT/build/mobile" ]]; then cp -a "$ROOT/build/mobile/." "$STAGE/mobile/"; fi
if [[ -d "$ROOT/build/drivers" ]]; then cp -a "$ROOT/build/drivers/." "$STAGE/drivers/"; fi
if [[ -d "$ROOT/build/network-tools" ]]; then cp -a "$ROOT/build/network-tools/." "$STAGE/opt/chimera/network-tools/"; cp -a "$ROOT/build/network-tools" "$STAGE/network-tools/"; fi
if [[ -d "$ROOT/build/toolchains" ]]; then
  # Store the large compiler/SDK payload once at /t. The canonical Linux path
  # and the legacy /toolchains path are relative Rock Ridge symlinks. This
  # avoids duplicating the payload and shortens Joliet paths for deep SDK files.
  cp -a "$ROOT/build/toolchains/." "$STAGE/t/"
  mkdir -p "$STAGE/opt/chimera"
  ln -sfn ../../t "$STAGE/opt/chimera/toolchains"
  ln -sfn t "$STAGE/toolchains"
fi
for x in route-manager.desktop.json networking_panel.json wallpaper-service.json wallpaper-service.py; do [[ -f "$ROOT/desktop/aurora/$x" ]] && cp "$ROOT/desktop/aurora/$x" "$STAGE/system/desktop/"; done
[[ -d "$ROOT/network" ]] && cp -a "$ROOT/network" "$STAGE/system/network"
if [[ -f "$ROOT/desktop/aurora/network-discovery.desktop.json" ]]; then cp "$ROOT/desktop/aurora/network-discovery.desktop.json" "$STAGE/system/desktop/"; fi
cp -a "$ROOT/services" "$STAGE/system/services"
cp -a "$ROOT/boot" "$STAGE/system/boot"
if [[ -d "$ROOT/build/live-boot/boot" ]]; then cp -a "$ROOT/build/live-boot/boot/." "$STAGE/boot/"; fi
cp -a "$ROOT/boot/jasper/." "$STAGE/boot/jasper/"
cp -a "$ROOT/boot/spitfire/spitfire-menu.cfg" "$STAGE/boot/spitfire/"
cp -a "$ROOT/boot/installation/menu.cfg" "$STAGE/boot/installation/"
cp -a "$ROOT/boot/recovery/." "$STAGE/boot/recovery/"
cp -a "$ROOT/boot/diagnostics/." "$STAGE/boot/diagnostics/"
cp -a "$ROOT/boot/boot-menu-contract.json" "$STAGE/boot/"

# Keep all early-boot visuals self-contained in the ISO.
mkdir -p "$STAGE/boot/visual" "$STAGE/boot/grub" "$STAGE/desktop/aurora/assets"
for art in aurora-wayland-glass.jpg.b64; do
  if [[ -s "$ROOT/boot/visual/$art" ]]; then
    base64 -d "$ROOT/boot/visual/$art" > "$STAGE/boot/visual/aurora-wayland-glass.jpg"
    cp -f "$STAGE/boot/visual/aurora-wayland-glass.jpg" "$STAGE/boot/grub/aurora-wayland-glass.jpg"
  fi
done
for art in aurora-desktop.svg aurora-installer.svg aurora-library.svg aurora-wayland-glass.svg aurora-wayland-glass.png chimera-infinite-research-horizon.svg chimera-artwork-manifest.json Init.mp4 library-artwork-manifest.json; do
  [[ -s "$ROOT/desktop/aurora/assets/$art" ]] && cp -f "$ROOT/desktop/aurora/assets/$art" "$STAGE/desktop/aurora/assets/$art"
done
if [[ -s "$ROOT/desktop/aurora/assets/Init.mp4" ]]; then
  cp -f "$ROOT/desktop/aurora/assets/Init.mp4" "$STAGE/boot/grub/Init.mp4"
fi

install_iso_dependencies() {
  local missing=()
  command -v grub-mkrescue >/dev/null 2>&1 || missing+=(grub-mkrescue)
  command -v mformat >/dev/null 2>&1 || missing+=(mtools)
  command -v xorriso >/dev/null 2>&1 || missing+=(xorriso)
  command -v busybox >/dev/null 2>&1 || missing+=(busybox)
  command -v cpio >/dev/null 2>&1 || missing+=(cpio)
  command -v ffmpeg >/dev/null 2>&1 || missing+=(ffmpeg)
  command -v convert >/dev/null 2>&1 || missing+=(imagemagick)
  python3 -c "import cairosvg" >/dev/null 2>&1 || missing+=(python3-cairosvg)

  if ((${#missing[@]} == 0)); then
    return 0
  fi

  if [[ "${CHIMERA_AUTO_INSTALL_DEPS:-1}" != "1" ]]; then
    echo "Missing ISO build dependencies: ${missing[*]}" >&2
    echo "Install mtools (provides mformat), GRUB rescue tools, and xorriso, or set CHIMERA_AUTO_INSTALL_DEPS=1." >&2
    exit 2
  fi

  if command -v apt-get >/dev/null 2>&1; then
    local packages=(busybox cpio mtools xorriso grub-common grub-pc-bin grub-efi-amd64-bin ffmpeg imagemagick python3-cairosvg)
    if command -v sudo >/dev/null 2>&1; then
      sudo apt-get update
      sudo apt-get install -y "${packages[@]}"
    elif [[ "$(id -u)" -eq 0 ]]; then
      apt-get update
      apt-get install -y "${packages[@]}"
    else
      echo "Missing ISO build dependencies: ${missing[*]}" >&2
      echo "Run: sudo apt-get update && sudo apt-get install -y mtools xorriso grub-common grub-pc-bin grub-efi-amd64-bin" >&2
      exit 2
    fi
  else
    echo "Missing ISO build dependencies: ${missing[*]}" >&2
    echo "This host is not Debian/Ubuntu based; install mtools (mformat), xorriso, and GRUB rescue tools using the host package manager." >&2
    exit 2
  fi

  command -v grub-mkrescue >/dev/null 2>&1 || { echo "grub-mkrescue is still unavailable after dependency installation" >&2; exit 2; }
  command -v mformat >/dev/null 2>&1 || { echo "mtools/mformat is still unavailable after dependency installation" >&2; exit 2; }
  command -v xorriso >/dev/null 2>&1 || { echo "xorriso is still unavailable after dependency installation" >&2; exit 2; }
}
# Build the deterministic visual bundle before initramfs/ISO staging. Init.mp4
# is converted into a bounded RGB24 frame module consumed by the native kernel.
install_iso_dependencies
VISUAL_MEDIA="$ROOT/build/aurora-media"
bash "$ROOT/tools/aurora/build-visual-assets.sh" "$VISUAL_MEDIA"
[[ -s "$VISUAL_MEDIA/Init.frames" ]] || { echo "ERROR: native Init.frames sequence was not generated." >&2; exit 2; }
mkdir -p "$STAGE/boot/visual" "$STAGE/boot/grub" "$STAGE/boot/spitfire" "$STAGE/boot/jasper" "$STAGE/boot/koronos" "$STAGE/desktop/aurora/assets" "$STAGE/install/installer/assets"
cp -f "$VISUAL_MEDIA/Init.frames" "$STAGE/boot/visual/Init.frames"
cp -f "$VISUAL_MEDIA/Init.mp4" "$STAGE/boot/visual/Init.mp4"
cp -f "$VISUAL_MEDIA/Init.mp4" "$STAGE/boot/grub/Init.mp4"
cp -f "$VISUAL_MEDIA/Init.frames" "$STAGE/desktop/aurora/assets/Init.frames"
for stage in spitfire jasper grub koronos; do
  cp -f "$VISUAL_MEDIA/Init.frames" "$STAGE/boot/$stage/Init.frames"
done
# Build the live-boot artifacts before staging the ISO. The previous pipeline
# only copied build/live-boot when it already existed, which made the GRUB
# entries reference files that were absent from the ISO.
if [[ -f "$ROOT/tools/build-live-boot-binaries.sh" ]]; then
  echo "[INFO] Building Chimera II OS live-boot artifacts..."
  bash "$ROOT/tools/build-live-boot-binaries.sh"
else
  echo "ERROR: tools/build-live-boot-binaries.sh is missing or not executable." >&2
  exit 2
fi

LIVE_BOOT="$ROOT/build/live-boot"
for required in \
  "$LIVE_BOOT/boot/live/chimera-live-initramfs.img" \
  "$LIVE_BOOT/boot/live/chimera-live-initramfs.cpio" \
  "$LIVE_BOOT/boot/live/chimera-live-initramfs.cpio.sha256" \
  "$LIVE_BOOT/boot/live/live-manifest.json" \
  "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.cpio" \
  "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.cpio.sha256" \
  "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.img" \
  "$LIVE_BOOT/boot/recovery/recovery-manifest.json" \
  "$LIVE_BOOT/boot/koronos/koronos.elf" \
  "$STAGE/boot/visual/Init.frames"; do
  [[ -s "$required" ]] || { echo "ERROR: missing live-boot artifact: $required" >&2; exit 2; }
done

# Stage the live artifacts explicitly at the paths consumed by Jasper/GRUB.
mkdir -p "$STAGE/boot/live" "$STAGE/boot/koronos"
cp -f "$LIVE_BOOT/boot/live/chimera-live-initramfs.img" "$STAGE/boot/live/"
cp -f "$LIVE_BOOT/boot/live/chimera-live-initramfs.cpio" "$STAGE/boot/live/"
cp -f "$LIVE_BOOT/boot/live/chimera-live-initramfs.cpio.sha256" "$STAGE/boot/live/"
cp -f "$LIVE_BOOT/boot/live/live-manifest.json" "$STAGE/boot/live/"
mkdir -p "$STAGE/boot/recovery"
cp -f "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.cpio" "$STAGE/boot/recovery/"
cp -f "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.cpio.sha256" "$STAGE/boot/recovery/"
cp -f "$LIVE_BOOT/boot/recovery/chimera-recovery-initramfs.img" "$STAGE/boot/recovery/"
cp -f "$LIVE_BOOT/boot/recovery/recovery-manifest.json" "$STAGE/boot/recovery/"
    chimera_copy_if_distinct "$LIVE_BOOT/boot/koronos/koronos.elf" "$STAGE/boot/koronos/koronos.elf"

# Ensure the three ring-3 target handshake probes are built and attached as Multiboot2
# modules; stage explicit ELF manifests that mark their current probe-only scope. Staging only initramfs/installer metadata leaves the kernel with
# nothing executable to hand off to, even though the target menu appears.
TARGET_INIT_DIR="$ROOT/build/koronos/x86_64"
if [[ ! -s "$TARGET_INIT_DIR/target-init-live.elf" ||
      ! -s "$TARGET_INIT_DIR/target-init-installer.elf" ||
      ! -s "$TARGET_INIT_DIR/target-init-recovery.elf" ]]; then
  echo "[INFO] Building Koronos and target-specific native init ELFs..."
  bash "$ROOT/kernel/build-koronos.sh"
fi
mkdir -p "$STAGE/boot/targets"
for target in live installer recovery; do
  target_elf="$TARGET_INIT_DIR/target-init-$target.elf"
  [[ -s "$target_elf" ]] || { echo "ERROR: missing target init ELF: $target_elf" >&2; exit 2; }
  readelf -h "$target_elf" | grep -Eq 'Type:[[:space:]]+EXEC' || {
    echo "ERROR: target init is not an executable ELF: $target_elf" >&2; exit 2;
  }
  cp -f "$target_elf" "$STAGE/boot/targets/"
  python3 "$ROOT/tools/boot/generate-target-init-manifest.py" \
    --target "$target" --elf "$target_elf" \
    --output "$STAGE/boot/targets/target-init-$target.manifest.json"
done
cp -f "$ROOT/boot/loader-menu.cfg" "$STAGE/boot/loader-menu.cfg"

install_iso_dependencies
if [[ ! -f "$ROOT/tools/chimera-stage-installer-media.sh" ]]; then
  echo "ERROR: tools/chimera-stage-installer-media.sh is missing or not executable." >&2
  exit 2
fi
bash "$ROOT/tools/chimera-stage-installer-media.sh" "$STAGE"
cp -f "$VISUAL_MEDIA/Init.frames" "$STAGE/install/installer/assets/Init.frames"
test -s "$STAGE/install/installer/assets/Init.frames"
for required in \
  "$STAGE/install/installer/installation.img" \
  "$STAGE/install/installer/installation.cpio" \
  "$STAGE/install/installer/installation-manifest.json" \
  "$STAGE/install/installer/installer-contract.json" \
  "$STAGE/install/installer/installation_phases.json" \
  "$STAGE/install/installer/installer_profiles.json"; do
  [[ -s "$required" ]] || { echo "ERROR: missing installer media artifact: $required" >&2; exit 2; }
done

# Verify mformat can create a FAT image in the native temporary filesystem before
# invoking GRUB. This turns a vague grub-mkrescue failure into a useful error.
MFORMAT_TEST="$ISO_TMP/mformat-test.img"
if ! truncate -s 1440K "$MFORMAT_TEST" || ! mformat -i "$MFORMAT_TEST" -f 1440 :: >/dev/null 2>&1; then
  echo "mformat cannot create a FAT image in $ISO_TMP; check mtools installation and filesystem permissions." >&2
  exit 2
fi
rm -f "$MFORMAT_TEST"
mkdir -p "$STAGE/boot/grub"
cp "$ROOT/boot/iso/grub.cfg" "$STAGE/boot/grub/grub.cfg"
rm -f "$OUT"
# Pass only xorriso-native options after grub-mkrescue's "--" separator.
# "-iso-level" is a genisoimage/mkisofs compatibility option, not a native
# xorriso command; native xorriso mastering handles large files by default.
ISO_XORRISO_OPTS=(
  -joliet on
  -rockridge on
  -volid "CHIMERA_II_OS"
)
echo "[INFO] Mastering BIOS+UEFI ISO with native xorriso Rock Ridge/Joliet options..."
grub-mkrescue -o "$OUT" "$STAGE" -- "${ISO_XORRISO_OPTS[@]}"
test -s "$OUT"
# Verify the module path referenced by GRUB is actually present in the mastered ISO.
VERIFY_FRAMES="$ISO_TMP/Init.frames.verify"
xorriso -osirrox on -indev "$OUT" -extract /boot/visual/Init.frames "$VERIFY_FRAMES" >/dev/null
cmp -s "$VISUAL_MEDIA/Init.frames" "$VERIFY_FRAMES" || {
  echo "ERROR: mastered ISO Init.frames differs from the generated native module." >&2
  exit 2
}

# Fail with an actionable message rather than a late xorriso media-space error.
ISO_BYTES="$(stat -c%s "$OUT" 2>/dev/null || stat -f%z "$OUT")"
echo "[INFO] ISO size: $(numfmt --to=iec "$ISO_BYTES" 2>/dev/null || echo "$ISO_BYTES bytes")"
sha256sum "$OUT" > "$OUT.sha256"
