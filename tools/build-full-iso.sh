#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/build-full-iso.sh

Usage:
  tools/build-full-iso.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="$ROOT/build/full"
ISO_DIR="$ROOT/build/iso"
mkdir -p "$BUILD" "$ISO_DIR"
DISK_MANAGER="$ROOT/tools/disk-space-manager.sh"
# Keep the working tree bounded for low-storage hosts.
MAX_BUILD_GB="${CHIMERA_MAX_BUILD_GB:-30}"
CLEAN_FREE_GB="${CHIMERA_CLEAN_FREE_GB:-6}"
cleanup_finished() {
  local free_gb
  free_gb="$(df -Pk "$ROOT" | awk 'NR==2 {printf "%.2f", ($4*1024)/1073741824}')"
  if awk -v f="$free_gb" -v t="$CLEAN_FREE_GB" 'BEGIN {exit !(f<t)}'; then
    echo "[CLEAN] Only ${free_gb} GiB free; removing completed/intermediate build files." >&2
    rm -rf "$BUILD/cmake/CMakeFiles" "$BUILD/cmake/_deps" "$BUILD/cmake/Testing" 2>/dev/null || true
    find "$BUILD/cmake" -type f \( -name '*.o' -o -name '*.obj' -o -name '*.d' -o -name '*.gcda' -o -name '*.gcno' \) -delete 2>/dev/null || true
    rm -rf "$ROOT/build/tmp" "$ROOT/build/cache" "$ROOT/build/logs" 2>/dev/null || true
    rm -rf "$ROOT/.cache" 2>/dev/null || true
    find "$ROOT" -type d -name '__pycache__' -prune -exec rm -rf {} + 2>/dev/null || true
    find "$ROOT" -type f \( -name '*.pyc' -o -name '*.pyo' \) -delete 2>/dev/null || true
  fi
  free_gb="$(df -Pk "$ROOT" | awk 'NR==2 {printf "%.2f", ($4*1024)/1073741824}')"
  if awk -v f="$free_gb" 'BEGIN {exit !(f<1)}'; then
    echo "[CLEAN][ERROR] Less than 1 GiB free on the build filesystem." >&2
    exit 2
  fi
}
if [[ -x "$DISK_MANAGER" ]]; then
  CHIMERA_ROOT="$ROOT" CHIMERA_EXPECTED_BUILD_GB="${CHIMERA_EXPECTED_BUILD_GB:-20}" CHIMERA_MIN_FREE_GB="${CHIMERA_MIN_FREE_GB:-30}" CHIMERA_DISK_RESERVE_GB="${CHIMERA_DISK_RESERVE_GB:-0}" "$DISK_MANAGER"
fi
FOREIGN="$ROOT/build/foreign"
MOBILE="$ROOT/build/mobile"
DRIVERS="$ROOT/build/drivers"

cmake -S "$ROOT" -B "$BUILD/cmake" -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD/cmake" --target all koronos-x86_64 --parallel "${CHIMERA_JOBS:-2}"

for tool in build-desktop-binaries.sh build-koronos-targets.sh build-toolchain-bundle.sh build-network-toolkit.sh fetch-driver-payloads.sh fetch-foreign-runtimes.sh build-mobile-edition.sh build-compatibility-binaries.sh build-live-boot-binaries.sh; do
  chmod +x "$ROOT/tools/$tool"
done
"$ROOT/tools/build-network-toolkit.sh"
cleanup_finished
"$ROOT/tools/build-toolchain-bundle.sh"
cleanup_finished
"$ROOT/tools/fetch-driver-payloads.sh"
cleanup_finished
"$ROOT/tools/build-koronos-targets.sh"
cleanup_finished
"$ROOT/tools/fetch-foreign-runtimes.sh"
cleanup_finished
"$ROOT/tools/build-compatibility-binaries.sh"
cleanup_finished
"$ROOT/tools/build-mobile-edition.sh"
cleanup_finished
"$ROOT/tools/build-desktop-binaries.sh"
cleanup_finished
"$ROOT/tools/build-live-boot-binaries.sh"
cleanup_finished
# The compiler tree is finished at this point; retain only the produced kernel/binaries.
# Keep the configured CMake tree for incremental/manual builds. Remove only generated compiler intermediates.
if [[ -d "$BUILD/cmake" ]]; then
  find "$BUILD/cmake" -type f \( -name "*.o" -o -name "*.obj" -o -name "*.d" -o -name "*.gcda" -o -name "*.gcno" \) -delete 2>/dev/null || true
  rm -rf "$BUILD/cmake/CMakeFiles/CMakeScratch" "$BUILD/cmake/Testing" 2>/dev/null || true
fi
cleanup_finished

if command -v javac >/dev/null 2>&1 && command -v jar >/dev/null 2>&1; then bash "$ROOT/sdk/java/build.sh"; fi
python3 -m compileall -q "$ROOT/sdk/python/chimera_sdk"
if [[ -x "$DISK_MANAGER" ]]; then CHIMERA_ROOT="$ROOT" "$DISK_MANAGER"; fi

KERNEL="$(find "$BUILD/cmake" "$ROOT/build" "$ROOT/kernel" -type f \( -name "koronos*.elf" -o -name "kernel.bin" -o -name "koronos.elf" \) 2>/dev/null | head -n1 || true)"
# The freshly built kernel is authoritative: the generic find above can pick a
# stale ELF or an N-bit variant from an earlier tree.
FRESH_KERNEL="$ROOT/build/koronos/x86_64/koronos.elf"
if [[ -f "$FRESH_KERNEL" ]]; then KERNEL="$FRESH_KERNEL"; fi
SPIT_IMG="${CHIMERA_SPITFIRE_IMG:-}"
if [[ -z "$SPIT_IMG" ]]; then SPIT_IMG="$(find "$ROOT" -type f \( -iname "*spit*fire*.img" -o -iname "spitfire*.img" \) 2>/dev/null | head -n1 || true)"; fi

BASE="${CHIMERA_BASE_ISO:-}"
for c in "$ROOT/chimera-ii-os.iso" "$ROOT/releases/chimera-ii-os.iso"; do
  [[ -z "$BASE" && -f "$c" ]] && BASE="$c"
done
if [[ -z "$BASE" && "${CHIMERA_FETCH_RELEASE:-0}" == "1" ]] && command -v gh >/dev/null 2>&1; then
  mkdir -p "$ROOT/releases"
  CHIMERA_RELEASE_TAG="${CHIMERA_RELEASE_TAG:-latest}" "$ROOT/tools/fetch-release-media.sh" "$ROOT/releases"
  [[ -f "$ROOT/releases/chimera-ii-os.iso" ]] && BASE="$ROOT/releases/chimera-ii-os.iso"
  [[ -z "$SPIT_IMG" ]] && SPIT_IMG="$(find "$ROOT/releases" -type f -iname "*spit*fire*.img" | head -n1 || true)"
fi
if [[ -z "$BASE" && -n "${CHIMERA_BASE_ISO_URL:-}" ]]; then
  curl -fL --retry 3 "$CHIMERA_BASE_ISO_URL" -o "$BUILD/base.iso"
  BASE="$BUILD/base.iso"
fi

# A base ISO without an El Torito catalog cannot boot, and injecting into one
# silently produces another non-bootable image. Reject such a base and fall
# through to the full grub-mkrescue builder instead of propagating the defect.
# Capture the report instead of piping into grep -q: under `set -o pipefail`,
# grep -q exits as soon as it matches, xorriso dies of SIGPIPE, and the pipeline
# reports failure even though the catalog exists.
iso_has_el_torito() {
  local image="$1" report
  report="$(xorriso -indev "$image" -report_el_torito plain 2>&1 || true)"
  grep -q 'El Torito catalog' <<<"$report"
}
if [[ -n "$BASE" && -f "$BASE" ]] && command -v xorriso >/dev/null 2>&1; then
  if ! iso_has_el_torito "$BASE"; then
    echo "[WARN] base image has no El Torito boot record; using full ISO builder: $BASE" >&2
    BASE=""
  fi
fi

STAGE="$BUILD/inject"
if [[ -x "$DISK_MANAGER" ]]; then CHIMERA_ROOT="$ROOT" CHIMERA_EXPECTED_BUILD_GB="${CHIMERA_EXPECTED_BUILD_GB:-20}" "$DISK_MANAGER"; fi
cleanup_finished
rm -rf "$STAGE"
mkdir -p "$STAGE/boot" "$STAGE/install" "$STAGE/system" "$STAGE/sdk" "$STAGE/desktop"
[[ -n "$KERNEL" && -f "$KERNEL" ]] && cp "$KERNEL" "$STAGE/boot/koronos.elf"
if [[ -d "$ROOT/build/live-boot/boot" ]]; then cp -a "$ROOT/build/live-boot/boot/." "$STAGE/boot/"; fi
# GRUB loads /boot/koronos/koronos.elf. The live-boot tree is assembled before
# the kernel rebuild in some flows, so pin the just-built kernel last to keep
# the runtime code (console input, syscalls) in lockstep with the source tree.
if [[ -f "$FRESH_KERNEL" ]]; then
  mkdir -p "$STAGE/boot/koronos"
  cp -f "$FRESH_KERNEL" "$STAGE/boot/koronos/koronos.elf"
  sha256sum "$STAGE/boot/koronos/koronos.elf" > "$STAGE/boot/koronos/koronos.elf.sha256"
fi

# Stage the exact target init ELFs referenced by the Jasper/GRUB target entries.
# The earlier full-ISO path copied the initramfs and installer metadata but
# omitted these three modules, so Koronos correctly withheld every handoff.
TARGET_INIT_DIR="$ROOT/build/koronos/x86_64"
mkdir -p "$STAGE/boot/targets" "$STAGE/boot/grub"
for target in live installer recovery; do
  target_elf="$TARGET_INIT_DIR/target-init-$target.elf"
  test -s "$target_elf" || { echo "ERROR: missing $target native init ELF: $target_elf" >&2; exit 2; }
  readelf -h "$target_elf" | grep -Eq 'Type:[[:space:]]+EXEC' || {
    echo "ERROR: $target_elf is not an executable ELF" >&2; exit 2;
  }
  cp -f "$target_elf" "$STAGE/boot/targets/"
  python3 "$ROOT/tools/boot/generate-target-init-manifest.py" \
    --target "$target" \
    --elf "$STAGE/boot/targets/target-init-$target.elf" \
    --output "$STAGE/boot/targets/target-init-$target.manifest.json"
  test -s "$STAGE/boot/targets/target-init-$target.manifest.json" || {
    echo "ERROR: $target target-init manifest was not generated" >&2; exit 2;
  }
done
# Do not inherit a stale GRUB menu from a base ISO. The canonical menu
# attaches one target=... USER_INIT_ELF module to each selected target.
cp -f "$ROOT/boot/iso/grub.cfg" "$STAGE/boot/grub/grub.cfg"
cp -f "$ROOT/boot/loader-menu.cfg" "$STAGE/boot/loader-menu.cfg"
mkdir -p "$STAGE/boot/jasper" "$STAGE/boot/spitfire" "$STAGE/boot/installation" "$STAGE/boot/recovery" "$STAGE/boot/diagnostics"
cp -a "$ROOT/boot/jasper/." "$STAGE/boot/jasper/"
cp -a "$ROOT/boot/spitfire/spitfire-menu.cfg" "$STAGE/boot/spitfire/"
cp -a "$ROOT/boot/installation/menu.cfg" "$STAGE/boot/installation/"
cp -a "$ROOT/boot/recovery/." "$STAGE/boot/recovery/"
cp -a "$ROOT/boot/diagnostics/." "$STAGE/boot/diagnostics/"
cp -a "$ROOT/boot/boot-menu-contract.json" "$STAGE/boot/"

# Embed boot artwork and splash media in the ISO itself: no network or host
# filesystem lookup is allowed for early boot visuals.
mkdir -p "$STAGE/boot/visual" "$STAGE/boot/grub" "$STAGE/desktop/aurora/assets"
for art in aurora_boot_splash.svg; do
  [[ -s "$ROOT/boot/splash/$art" ]] && cp -f "$ROOT/boot/splash/$art" "$STAGE/boot/visual/$art"
done
for art in aurora-desktop.svg aurora-installer.svg aurora-library.svg aurora-wayland-glass.svg aurora-wayland-glass.png chimera-infinite-research-horizon.svg chimera-artwork-manifest.json; do
  [[ -s "$ROOT/desktop/aurora/assets/$art" ]] && cp -f "$ROOT/desktop/aurora/assets/$art" "$STAGE/desktop/aurora/assets/$art"
done
for art in aurora-wayland-glass.jpg.b64; do
  if [[ -s "$ROOT/boot/visual/$art" ]]; then
    base64 -d "$ROOT/boot/visual/$art" > "$STAGE/boot/visual/aurora-wayland-glass.jpg"
    cp -f "$STAGE/boot/visual/aurora-wayland-glass.jpg" "$STAGE/boot/grub/aurora-wayland-glass.jpg"
  fi
done
if [[ -s "$ROOT/desktop/aurora/assets/Init.mp4" ]]; then
  cp -f "$ROOT/desktop/aurora/assets/Init.mp4" "$STAGE/boot/grub/Init.mp4"
  cp -f "$ROOT/desktop/aurora/assets/Init.mp4" "$STAGE/desktop/aurora/assets/Init.mp4"
fi
if [[ -s "$ROOT/desktop/aurora/assets/library-artwork-manifest.json" ]]; then
  cp -f "$ROOT/desktop/aurora/assets/library-artwork-manifest.json" "$STAGE/desktop/aurora/assets/library-artwork-manifest.json"
fi
[[ -f "$ROOT/boot/livecd/live-manifest.json" ]] && cp "$ROOT/boot/livecd/live-manifest.json" "$STAGE/boot/"
[[ -n "$SPIT_IMG" && -f "$SPIT_IMG" ]] && cp "$SPIT_IMG" "$STAGE/boot/spitfire.img"
cp -a "$ROOT/installer" "$STAGE/install/"
cp -a "$ROOT/userland" "$STAGE/system/userland"
cp -a "$ROOT/desktop" "$STAGE/system/desktop"
cp -a "$ROOT/build/desktop/." "$STAGE/desktop/"
cp -a "$ROOT/services" "$STAGE/system/services"
cp -a "$ROOT/system/security" "$STAGE/system/security"
cp -a "$ROOT/tools/initialize-accounts.sh" "$STAGE/install/initialize-accounts.sh"
cp -a "$ROOT/boot" "$STAGE/system/boot"
cp -a "$ROOT/sdk" "$STAGE/install/sdk-source"
cp -a "$ROOT/sdk" "$STAGE/sdk"

for source_dir in kernel src include database cmake tools boot installer userland desktop services iso; do
  if [[ -d "$ROOT/$source_dir" ]]; then
    mkdir -p "$STAGE/source"
    cp -a "$ROOT/$source_dir" "$STAGE/source/"
  fi
done

mkdir -p "$STAGE/build-artifacts" "$STAGE/compat" "$STAGE/mobile" "$STAGE/drivers" "$STAGE/toolchains" "$STAGE/network-tools"
cp -a "$ROOT/build/desktop" "$STAGE/build-artifacts/" 2>/dev/null || true
cp -a "$ROOT/build/koronos/ports" "$STAGE/build-artifacts/" 2>/dev/null || true
cp -a "$BUILD/cmake" "$STAGE/build-artifacts/cmake" 2>/dev/null || true
cp -a "$FOREIGN" "$STAGE/compat/foreign-runtime" 2>/dev/null || true
cp -a "$MOBILE" "$STAGE/mobile/" 2>/dev/null || true
cp -a "$DRIVERS" "$STAGE/drivers/" 2>/dev/null || true
cp -a "$ROOT/build/toolchains" "$STAGE/toolchains/" 2>/dev/null || true
cp -a "$ROOT/build/network-tools" "$STAGE/network-tools/" 2>/dev/null || true
cp -a "$ROOT/network" "$STAGE/system/network" 2>/dev/null || true
# NIC definition/detection is shared by Live, Installer, Recovery and Installed.
# Stage the single-source config and probe next to the network payload so each
# target runs the same detector instead of carrying a divergent copy.
mkdir -p "$STAGE/system/network/config" "$STAGE/system/network/tools"
cp -a "$ROOT/config/network/." "$STAGE/system/network/config/" 2>/dev/null || true
cp -a "$ROOT/tools/network/." "$STAGE/system/network/tools/" 2>/dev/null || true
mkdir -p "$STAGE/install/network/config" "$STAGE/install/network/tools"
cp -a "$ROOT/config/network/." "$STAGE/install/network/config/" 2>/dev/null || true
cp -a "$ROOT/tools/network/." "$STAGE/install/network/tools/" 2>/dev/null || true
cp -a "$ROOT/desktop/aurora/route-manager.desktop.json" "$STAGE/system/desktop/" 2>/dev/null || true
cp -a "$ROOT/desktop/aurora/networking_panel.json" "$STAGE/system/desktop/" 2>/dev/null || true
cp -a "$ROOT/desktop/aurora/wallpaper-service.json" "$STAGE/system/desktop/" 2>/dev/null || true
cp -a "$ROOT/desktop/aurora/wallpaper-service.py" "$STAGE/system/desktop/" 2>/dev/null || true
cp -a "$ROOT/services/learning" "$STAGE/system/services/learning" 2>/dev/null || true
cp -a "$ROOT/services/network" "$STAGE/system/services/network" 2>/dev/null || true
cp -a "$ROOT/desktop/aurora/network-discovery.desktop.json" "$STAGE/system/desktop/" 2>/dev/null || true

mkdir -p "$STAGE/install/sdk"
for d in include python csharp objective-c java manuals examples toolchains bin; do
  [[ -e "$ROOT/sdk/$d" ]] && cp -a "$ROOT/sdk/$d" "$STAGE/install/sdk/"
done
for f in runtime-profiles.json manifest.json SDK_BUILD_MANIFEST.json; do
  [[ -f "$ROOT/sdk/$f" ]] && cp "$ROOT/sdk/$f" "$STAGE/install/sdk/"
done
[[ -f "$ROOT/sdk/manuals/TOOLCHAIN_SETUP.md" ]] && cp "$ROOT/sdk/manuals/TOOLCHAIN_SETUP.md" "$STAGE/install/sdk/manuals/"
if [[ -f "$ROOT/sdk/java/chimera-sdk.jar" ]]; then cp "$ROOT/sdk/java/chimera-sdk.jar" "$STAGE/install/sdk/"; fi
if [[ -n "${CHIMERA_AURORA_BACKGROUND:-}" && -f "$CHIMERA_AURORA_BACKGROUND" ]]; then
  mkdir -p "$STAGE/install/assets/aurora"
  cp "$CHIMERA_AURORA_BACKGROUND" "$STAGE/install/assets/aurora/Aurora-Wayland-Glass-Desktop.png"
fi

FINAL="$ISO_DIR/chimera-ii-os.iso"
if [[ -x "$DISK_MANAGER" ]]; then CHIMERA_ROOT="$ROOT" CHIMERA_EXPECTED_BUILD_GB="${CHIMERA_EXPECTED_BUILD_GB:-20}" "$DISK_MANAGER"; fi
if [[ -n "$BASE" && -f "$BASE" ]] && command -v xorriso >/dev/null 2>&1; then
  # xorriso refuses a non-empty existing outdev when indev and outdev differ.
  # Delete the previous output before opening the base image. If BASE happens
  # to point at FINAL, first preserve it under a distinct path.
  if [[ "$(readlink -f "$BASE" 2>/dev/null || true)" == "$(readlink -f "$FINAL" 2>/dev/null || true)" ]]; then
    cp --reflink=auto "$BASE" "$BUILD/base-for-inject.iso"
    BASE="$BUILD/base-for-inject.iso"
  fi
  rm -f "$FINAL"
  xorriso -indev "$BASE" -outdev "$FINAL" \
    -boot_image any keep \
    -map "$STAGE/boot" /boot \
    -map "$STAGE/install" /install \
    -map "$STAGE/system" /system \
    -map "$STAGE/desktop" /desktop \
    -map "$STAGE/mobile" /mobile \
    -map "$STAGE/drivers" /drivers \
    -map "$STAGE/toolchains" /toolchains \
    -map "$STAGE/network-tools" /network-tools \
    -map "$STAGE/compat" /compat \
    -map "$STAGE/build-artifacts" /build-artifacts \
    -commit -end
else
  CHIMERA_KERNEL="$KERNEL" CHIMERA_OUTPUT_ISO="$FINAL" "$ROOT/iso/chimera-live-iso.sh"
fi

[[ -s "$FINAL" ]] || { echo "ERROR: ISO was not produced: $FINAL" >&2; exit 1; }
# A non-bootable image must never be published as a release candidate. This
# gate is what the earlier xorriso injection path silently violated.
if command -v xorriso >/dev/null 2>&1; then
  if ! iso_has_el_torito "$FINAL"; then
    echo "ERROR: produced ISO has no El Torito boot catalog: $FINAL" >&2
    exit 1
  fi
fi
rm -rf "$STAGE" "$BUILD/inject" "$BUILD/base-for-inject.iso" "$BUILD/base.iso" 2>/dev/null || true
# Preserve build/full/cmake for incremental/manual CMake builds.
if [[ -d "$BUILD/cmake" ]]; then
  find "$BUILD/cmake" -type f \( -name "*.o" -o -name "*.obj" -o -name "*.d" -o -name "*.gcda" -o -name "*.gcno" \) -delete 2>/dev/null || true
  rm -rf "$BUILD/cmake/CMakeFiles/CMakeScratch" "$BUILD/cmake/Testing" 2>/dev/null || true
fi
cp "$FINAL" "$ROOT/chimera-ii-os.iso"
sha256sum "$FINAL" | tee "$FINAL.sha256"
echo "Built $FINAL"
