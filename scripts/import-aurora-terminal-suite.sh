#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: scripts/import-aurora-terminal-suite.sh

Usage:
  scripts/import-aurora-terminal-suite.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${CHIMERA_ROOTFS_DIR:-${ROOT}/build/iso/rootfs}"
PREFIX="${DEST}/usr"
CACHE="${CHIMERA_TERMINAL_CACHE:-${ROOT}/build/terminal-cache}"
MODE="${CHIMERA_TERMINAL_MODE:-source-first}"
mkdir -p "$PREFIX/bin" "$PREFIX/share/chimera/aurora/terminals" "$PREFIX/share/applications" "$CACHE"
cp "$ROOT/aurora/terminals/registry.json" "$PREFIX/share/chimera/aurora/terminals/registry.json"
log(){ printf '[AURORA-TERMINAL] %s\n' "$*"; }
have(){ command -v "$1" >/dev/null 2>&1; }
TARGET_ARCH="${CHIMERA_TARGET_ARCH:-$(uname -m)}"
normalize_arch() {
  case "$1" in
    amd64|x86_64) printf x86_64 ;;
    arm64|aarch64) printf aarch64 ;;
    armhf|armv7l|armv7*) printf arm ;;
    i386|i486|i586|i686) printf i386 ;;
    riscv64) printf riscv64 ;;
    ppc64le) printf ppc64le ;;
    s390x) printf s390x ;;
    *) return 1 ;;
  esac
}
verify_target_binary() {
  local binary="$1" arch machine expected
  [[ -x "$binary" ]] || { log "Not executable: $binary"; return 1; }
  command -v readelf >/dev/null 2>&1 || { log "readelf is required to verify $binary"; return 1; }
  arch="$(normalize_arch "$TARGET_ARCH")" || { log "Unsupported target architecture: $TARGET_ARCH"; return 1; }
  machine="$(readelf -h "$binary" 2>/dev/null | sed -n 's/^[[:space:]]*Machine:[[:space:]]*//p')"
  # Some packaged terminal launchers (notably Python entry points) are
  # executable scripts. Verify their shebang interpreter's target ELF rather
  # than incorrectly treating the script text as a native binary.
  if [[ -z "$machine" ]]; then
    local shebang interpreter target_interpreter
    IFS= read -r shebang < "$binary" || shebang=""
    [[ "$shebang" == '#!'* ]] || { log "Not an ELF binary or recognized shebang script: $binary"; return 1; }
    interpreter="${shebang:2}"
    interpreter="${interpreter%% *}"
    if [[ "$interpreter" == "/usr/bin/env" ]]; then
      local env_command
      env_command="$(sed -n '1s/^#![[:space:]]*\/usr\/bin\/env[[:space:]]*//p' "$binary" | awk '{print $1}')"
      [[ -n "$env_command" ]] || { log "Unresolvable env shebang: $binary"; return 1; }
      target_interpreter="$DEST/usr/bin/$env_command"
      [[ -x "$target_interpreter" ]] || target_interpreter="$DEST/bin/$env_command"
    else
      target_interpreter="$DEST$interpreter"
    fi
    [[ -x "$target_interpreter" ]] || { log "Target shebang interpreter missing: $target_interpreter"; return 1; }
    machine="$(readelf -h "$target_interpreter" 2>/dev/null | sed -n 's/^[[:space:]]*Machine:[[:space:]]*//p')"
    [[ -n "$machine" ]] || { log "Target shebang interpreter is not a verified ELF: $target_interpreter"; return 1; }
  fi
  case "$arch" in
    x86_64) expected="Advanced Micro Devices X86-64" ;;
    aarch64) expected="AArch64" ;;
    arm) expected="ARM" ;;
    i386) expected="Intel 80386" ;;
    riscv64) expected="RISC-V" ;;
    ppc64le) expected="PowerPC64" ;;
    s390x) expected="IBM S/390" ;;
  esac
  [[ "$machine" == "$expected" ]] || { log "Architecture mismatch for $binary: target=$TARGET_ARCH ELF=$machine"; return 1; }
}
require_native_build_arch() {
  local host target
  host="$(normalize_arch "$(uname -m)")" || return 1
  target="$(normalize_arch "$TARGET_ARCH")" || return 1
  [[ "$host" == "$target" ]] || { log "Refusing host-native source build for target $TARGET_ARCH (build host $(uname -m)); use a real cross toolchain or target provider package"; return 1; }
}
install_existing(){ local b="$1"; local p; for p in "$PREFIX/bin/$b" "$DEST/bin/$b" "$DEST/usr/local/bin/$b"; do if [[ -x "$p" ]] && verify_target_binary "$p"; then log "Verified target-rootfs provider: $p"; return 0; fi; done; log "$b has no verified target-rootfs provider"; return 1; }
# Failure forensics for the pkg-header gate: report which layer actually broke
# (pkg-config binary, module metadata, -I include directories, or the header
# files on disk) plus the dpkg state of the dev packages, so a CI run log alone
# is enough to root-cause environment damage. This never substitutes metadata
# for real headers; the gate still requires readable files on disk.
diagnose_pkg_headers() {
  local module rc header
  local -a modules=(fontconfig freetype2 gtk4 libadwaita-1 harfbuzz)
  local -a headers=(/usr/include/fontconfig/fontconfig.h /usr/include/freetype2/ft2build.h
                    /usr/include/gtk-4.0/gtk/gtk.h /usr/include/libadwaita-1/adwaita.h
                    /usr/include/harfbuzz/hb.h)
  if command -v pkg-config >/dev/null 2>&1; then
    log "pkg-header diagnosis: pkg-config=$(command -v pkg-config) version=$(pkg-config --version 2>/dev/null || printf unknown)"
  else
    log "pkg-header diagnosis: pkg-config MISSING from PATH=$PATH"
  fi
  log "pkg-header diagnosis: PKG_CONFIG_PATH=${PKG_CONFIG_PATH:-<unset>} PKG_CONFIG_LIBDIR=${PKG_CONFIG_LIBDIR:-<unset>} CPATH=${CPATH:-<unset>} C_INCLUDE_PATH=${C_INCLUDE_PATH:-<unset>}"
  for module in "${modules[@]}"; do
    rc=0
    pkg-config --exists "$module" 2>/dev/null || rc=$?
    if (( rc == 0 )); then
      log "pkg-header diagnosis: $module --exists ok; cflags-only-I=$(pkg-config --cflags-only-I "$module" 2>/dev/null || printf '<cflags query failed>')"
    else
      log "pkg-header diagnosis: $module pkg-config --exists FAILED rc=$rc"
    fi
  done
  for header in "${headers[@]}"; do
    if [[ -r "$header" ]]; then
      log "pkg-header diagnosis: header present $header"
    else
      log "pkg-header diagnosis: header MISSING $header"
    fi
  done
  dpkg-query -W -f='pkg-header diagnosis: dpkg ${binary:Package} ${db:Status-Abbrev} ${Version}\n' \
    libgtk-4-dev libfreetype-dev libharfbuzz-dev libadwaita-1-dev libfontconfig1-dev 2>/dev/null \
    || log "pkg-header diagnosis: dpkg-query could not report dev package state"
}
ensure_terminal_build_dependencies() {
  # Ghostty 1.3.x is the supported line for Ubuntu 24.04's GTK 4.14 /
  # libadwaita 1.5 runtime. Check both pkg-config metadata AND real headers:
  # a stale .pc file must never make Zig translate-c proceed without headers.
  local -a packages=(pkg-config libfontconfig1-dev libfreetype6-dev gettext
                     libgtk-4-dev libadwaita-1-dev libharfbuzz-dev minisign)
  local -a missing=()
  local package
  if ! have apt-get; then
    log "apt-get unavailable; cannot provision GTK4/libadwaita/HarfBuzz and terminal build dependencies"
    return 1
  fi
  pkg_header() {
    local module="$1" header="$2" flags token dir
    have pkg-config || return 1
    pkg-config --exists "$module" || return 1
    flags="$(pkg-config --cflags-only-I "$module" 2>/dev/null)" || return 1
    for token in $flags; do
      [[ "$token" == -I* ]] || continue
      dir="${token#-I}"
      [[ -r "$dir/$header" ]] && return 0
    done
    [[ -r "/usr/include/$header" || -r "/usr/local/include/$header" ]]
  }
  for package in "${packages[@]}"; do
    case "$package" in
      pkg-config) have pkg-config || missing+=("$package") ;;
      libfontconfig1-dev) pkg_header fontconfig fontconfig/fontconfig.h || missing+=("$package") ;;
      libfreetype6-dev) pkg_header freetype2 ft2build.h || missing+=("$package") ;;
      libgtk-4-dev) pkg_header gtk4 gtk/gtk.h || missing+=("$package") ;;
      libadwaita-1-dev) pkg_header libadwaita-1 adwaita.h || missing+=("$package") ;;
      libharfbuzz-dev) pkg_header harfbuzz hb.h || missing+=("$package") ;;
      minisign) have minisign || missing+=("$package") ;;
      gettext) have msgfmt || missing+=("$package") ;;
    esac
  done
  if (( "${#missing[@]}" )); then
    [[ "$(id -u)" == 0 ]] || { log "Missing terminal source-build dependencies require root: ${missing[*]}"; return 1; }
    log "Installing missing terminal source-build dependencies: ${missing[*]}"
    apt-get update -o Acquire::Retries=5
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
  fi
  # Run 49764195415 showed all four dev-package checks failing while dpkg
  # still reported every package installed ("already the newest version"),
  # with only ghostty's zig build in between: the package database was intact
  # but the files pkg-header reads were not. Diagnose the exact layer, then
  # restore the REAL files from the pinned distro archive with --reinstall.
  # The checks below remain authoritative: readable headers on disk are still
  # required, and no metadata-only path can satisfy them.
  if ! pkg_header fontconfig fontconfig/fontconfig.h || ! pkg_header freetype2 ft2build.h || \
     ! pkg_header gtk4 gtk/gtk.h || ! pkg_header libadwaita-1 adwaita.h || ! pkg_header harfbuzz hb.h; then
    diagnose_pkg_headers
    if [[ "$(id -u)" == 0 ]]; then
      log "Repairing terminal build dependency files from the pinned distro archive"
      DEBIAN_FRONTEND=noninteractive apt-get install -y --reinstall --no-install-recommends \
        libfontconfig1-dev libfreetype-dev libgtk-4-dev libadwaita-1-dev libharfbuzz-dev \
        || log "Terminal build dependency repair install failed; see diagnosis above"
      diagnose_pkg_headers
    else
      log "Terminal build dependency repair requires root; see diagnosis above"
    fi
  fi
  pkg_header gtk4 gtk/gtk.h || { log "GTK4 pkg-config metadata/header still missing after installation"; return 1; }
  pkg_header libadwaita-1 adwaita.h || { log "libadwaita pkg-config metadata/header still missing after installation"; return 1; }
  pkg_header harfbuzz hb.h || { log "HarfBuzz pkg-config metadata/header still missing after installation"; return 1; }
  pkg-config --atleast-version=4.14 gtk4 || { log "Ghostty 1.3.x requires GTK >= 4.14"; return 1; }
  pkg-config --atleast-version=1.5 libadwaita-1 || { log "Ghostty 1.3.x requires libadwaita >= 1.5"; return 1; }
}
ensure_rust_toolchain() {
  if ! have curl; then
    log "curl is required to install the stable Rust toolchain"
    return 1
  fi
  if ! have rustup; then
    log "Installing the official stable Rust toolchain for Alacritty"
    curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable
  fi
  export PATH="$HOME/.cargo/bin:$PATH"
  rustup toolchain install stable --profile minimal
  rustup default stable
  have cargo || { log "Rustup did not provide cargo on PATH"; return 1; }
  have rustc || { log "Rustup did not provide rustc on PATH"; return 1; }
}
source_build(){
  require_native_build_arch || return 1;
  local id="$1" url="$2"; local src="$CACHE/src-$id"
  # ghostty and ptyxis fetch hash-pinned release archives instead of cloning
  # (ghostty: minisign-verified tarball; ptyxis: SHA-256-pinned GNOME tarball,
  # since gitlab.gnome.org answers some git clients with HTTP 406).
  if [[ "$id" != ghostty && "$id" != ptyxis && ! -d "$src" ]]; then
    log "Cloning $id from $url"
    if [[ "$id" == wezterm ]]; then
      git clone --depth 1 --recurse-submodules "$url" "$src"
    else
      git clone --depth 1 "$url" "$src"
    fi
  fi
  case "$id" in
    alacritty)
      ensure_terminal_build_dependencies || return 1
      ensure_rust_toolchain || return 1
      (cd "$src" && cargo +stable build --release)
      [[ -x "$src/target/release/alacritty" ]] || { log "Alacritty build completed without producing target/release/alacritty"; return 1; }
      install -m 0755 "$src/target/release/alacritty" "$PREFIX/bin/alacritty" ;;
    wezterm)
      if ! have rustup; then
        log "Installing the official stable Rust toolchain for WezTerm"
        have curl || { log "curl is required to bootstrap rustup"; return 1; }
        curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable
      fi
      export PATH="$HOME/.cargo/bin:$PATH"
      rustup toolchain install stable --profile minimal
      (cd "$src" && git submodule update --init --recursive)
      [[ -s "$src/get-deps" ]] || { log "WezTerm source checkout is missing upstream get-deps"; return 1; }
      # Match WezTerm's documented Ubuntu CI build preparation.
      (cd "$src" && PATH="$HOME/.cargo/bin:$PATH" TESTING=1 bash ./get-deps)
      (cd "$src" && PATH="$HOME/.cargo/bin:$PATH" cargo +stable build --release -p wezterm-gui -p wezterm -p wezterm-mux-server 2>&1 | tee "$CACHE/wezterm-build.log")
      for output in wezterm wezterm-gui wezterm-mux-server; do
        [[ -x "$src/target/release/$output" ]] || { log "WezTerm build did not produce target/release/$output; see $CACHE/wezterm-build.log"; return 1; }
      done
      for output in wezterm wezterm-gui wezterm-mux-server; do
        install -m 0755 "$src/target/release/$output" "$PREFIX/bin/$output"
        verify_target_binary "$PREFIX/bin/$output" || { rm -f "$PREFIX/bin/wezterm" "$PREFIX/bin/wezterm-gui" "$PREFIX/bin/wezterm-mux-server"; return 1; }
      done ;;
    contour)
      if ! find /usr /opt -name Qt6Config.cmake -print -quit 2>/dev/null | grep -q .; then
        if have apt-get; then
          log "Installing Qt6 development files required by Contour renderer"
          apt-get update -o Acquire::Retries=5 && apt-get install -y --no-install-recommends qt6-base-dev qt6-base-dev-tools qt6-tools-dev qt6-declarative-dev qt6-multimedia-dev libsystemd-dev || { log "Unable to install Qt6 development files"; return 1; }
        else
          log "Qt6Config.cmake is missing and apt-get is unavailable; Contour cannot be built"
          return 1
        fi
      fi
      log "Building Contour without optional bundled WASI status-line extensions (native terminal remains enabled)"
      (cd "$src" && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCONTOUR_EXTENSIONS_BUNDLED=OFF && cmake --build build -j"$(nproc)") || { log "Contour CMake configure/build failed (Qt6 component missing)"; return 1; }
      find "$src/build" -type f -name contour -perm -111 -exec cp {} "$PREFIX/bin/contour" \; -quit ;;
    ghostty)
      ensure_terminal_build_dependencies || return 1
      have curl || { log "curl is required to fetch the signed Ghostty source archive"; return 1; }
      local ghostty_version="1.3.1" zigver="0.15.2" zig_arch zig_root zig_archive zig_signature
      case "$(normalize_arch "$TARGET_ARCH")" in
        x86_64) zig_arch="x86_64" ;;
        aarch64) zig_arch="aarch64" ;;
        arm) zig_arch="arm" ;;
        riscv64) zig_arch="riscv64" ;;
        ppc64le) zig_arch="powerpc64le" ;;
        s390x) zig_arch="s390x" ;;
        i386) zig_arch="x86" ;;
        *) log "No official Zig 0.15.2 Linux archive for target $TARGET_ARCH"; return 1 ;;
      esac
      # Avoid the yanked, partially uploaded ziglang==0.17.0 PyPI wheel.
      # Fetch the official Zig release and verify its upstream minisign signature.
      zig_root="$CACHE/toolchains/zig-$zig_arch-linux-$zigver"
      zig_archive="$CACHE/zig-$zig_arch-linux-$zigver.tar.xz"
      zig_signature="$zig_archive.minisig"
      if [[ ! -x "$zig_root/zig" ]]; then
        mkdir -p "$CACHE/toolchains"
        curl --fail --location --retry 5 --retry-all-errors "https://ziglang.org/download/$zigver/zig-$zig_arch-linux-$zigver.tar.xz" -o "$zig_archive"
        curl --fail --location --retry 5 --retry-all-errors "https://ziglang.org/download/$zigver/zig-$zig_arch-linux-$zigver.tar.xz.minisig" -o "$zig_signature"
        grep -F "file:$(basename "$zig_archive")" "$zig_signature" >/dev/null || { log "Zig signature trusted-comment filename does not match the requested archive"; return 1; }
        minisign -Vm "$zig_archive" -x "$zig_signature" -P "RWSGOq2NVecA2UPNdBUZykf1CCb147pkmdtYxgb3Ti+JO/wCYvhbAb/U"
        local zig_tmp="$CACHE/toolchains/.zig-$zig_arch-linux-$zigver.tmp"
        rm -rf "$zig_tmp"
        mkdir -p "$zig_tmp"
        tar -xJf "$zig_archive" -C "$zig_tmp" --strip-components=1
        test -x "$zig_tmp/zig" || { log "Verified Zig archive did not contain the zig executable"; return 1; }
        rm -rf "$zig_root"
        mv "$zig_tmp" "$zig_root"
      fi
      [[ "$("$zig_root/zig" version)" == "$zigver" ]] || { log "Unexpected Zig version in $zig_root"; return 1; }
      # Ghostty 1.3.x is the latest compatible line for the Ubuntu 24.04
      # GTK 4.14/libadwaita 1.5 runtime. Its official source archive includes
      # preprocessed resources, unlike a raw Git checkout.
      local ghostty_archive="$CACHE/ghostty-$ghostty_version.tar.gz"
      local ghostty_signature="$ghostty_archive.minisig"
      if [[ ! -f "$src/.chimera-verified-source-$ghostty_version" ]]; then
        curl --fail --location --retry 5 --retry-all-errors "https://release.files.ghostty.org/$ghostty_version/ghostty-$ghostty_version.tar.gz" -o "$ghostty_archive"
        curl --fail --location --retry 5 --retry-all-errors "https://release.files.ghostty.org/$ghostty_version/ghostty-$ghostty_version.tar.gz.minisig" -o "$ghostty_signature"
        minisign -Vm "$ghostty_archive" -x "$ghostty_signature" -P "RWQlAjJC23149WL2sEpT/l0QKy7hMIFhYdQOFy0Z7z7PbneUgvlsnYcV"
        rm -rf "$src"
        mkdir -p "$src"
        tar -xzf "$ghostty_archive" -C "$src" --strip-components=1
        touch "$src/.chimera-verified-source-$ghostty_version"
      fi
      local include_flags include_dir
      include_flags="$(pkg-config --cflags-only-I gtk4 libadwaita-1 harfbuzz freetype2 fontconfig)"
      local -a ghostty_include_dirs=()
      for include_dir in $include_flags; do
        [[ "$include_dir" == -I* ]] && ghostty_include_dirs+=("${include_dir#-I}")
      done
      local include_path
      include_path="$(IFS=:; printf '%s' "${ghostty_include_dirs[*]}")"
      export CPATH="$include_path${CPATH:+:$CPATH}"
      export C_INCLUDE_PATH="$include_path${C_INCLUDE_PATH:+:$C_INCLUDE_PATH}"
      local -a ghostty_flags=(-Doptimize=ReleaseFast)
      if ! pkg-config --exists gtk4-layer-shell 2>/dev/null; then
        ghostty_flags+=(-fno-sys=gtk4-layer-shell)
        log "gtk4-layer-shell development package unavailable; using Ghostty's supported source fallback"
      fi
      # Stage the complete FHS install tree into the target rootfs. DESTDIR
      # prevents writes to the build host while -p /usr keeps desktop files,
      # shell integration and resource paths correct inside the image.
      (cd "$src" && DESTDIR="$DEST" "$zig_root/zig" build -p /usr "${ghostty_flags[@]}")
      [[ -x "$PREFIX/bin/ghostty" ]] || { log "Ghostty $ghostty_version install did not produce target-rootfs usr/bin/ghostty"; return 1; } ;;

    ptyxis)
      # noble does not package Ptyxis. Ptyxis 46.x also calls VTE container
      # APIs (vte_terminal_get_current_container_name/_runtime) that exist in
      # NO vanilla VTE release: verified by source grep of VTE 0.76.0/0.76.6/
      # 0.77.0/0.78.0/0.80.0/0.84.3 and by the dynamic symbol table of noble's
      # libvte-2.91-gtk4.so.0 (0 matches). Upstream's own
      # org.gnome.Ptyxis.Devel.json therefore builds VTE from branch vte-0-76
      # and applies ptyxis's build-aux/0001-add-notification-and-shell-precmd-
      # preexec.patch, which ADDS those APIs to VTE. Follow that documented
      # path with pinned, hash-verified sources instead of weakening the gate.
      ensure_terminal_build_dependencies || return 1
      # desktop-file-utils + libgtk-4-bin supply update-desktop-database and
      # gtk4-update-icon-cache, which gnome.post_install() requires at configure.
      # VTE additionally needs pcre2/lz4 headers; ptyxis needs json-glib and
      # libportal-gtk4. noble's libvte dev package is deliberately NOT used so
      # pkg-config can only ever resolve the pinned patched VTE staged below.
      local -a ptyxis_packages=(meson ninja-build patch gettext desktop-file-utils libgtk-4-bin
                                libglib2.0-dev libjson-glib-dev libportal-gtk4-dev
                                libpcre2-dev liblz4-dev libsystemd-dev libgnutls28-dev
                                libcairo2-dev libpango1.0-dev libfribidi-dev)
      if ! have meson || ! have ninja || ! have patch || ! have msgfmt || \
         ! have update-desktop-database || ! have gtk4-update-icon-cache || \
         ! pkg-config --exists libportal-gtk4 2>/dev/null || \
         ! pkg-config --exists json-glib-1.0 2>/dev/null || \
         ! pkg-config --exists liblz4 2>/dev/null || \
         ! pkg-config --exists libpcre2-8 2>/dev/null; then
        [[ "$(id -u)" == 0 ]] || { log "Ptyxis build dependencies require root"; return 1; }
        apt-get update -o Acquire::Retries=5
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${ptyxis_packages[@]}" || { log "Unable to install Ptyxis build dependencies"; return 1; }
      fi
      # noble's gitlab.gnome.org can answer git clients with HTTP 406; the
      # official GNOME release tarballs are pinned and hash-verified instead.
      local ptyxis_archive="$CACHE/ptyxis-46.8.tar.xz"
      local ptyxis_sha256="eab5fa29822ec79bdaddfe7b78e2b8a7305d11dbad40a5d1a342f6fe518aaa01"
      local vte_archive="$CACHE/vte-0.76.0.tar.xz"
      local vte_sha256="bbce30b8f504370b12d6439c07a82993e97d7e9afe2dd367817cd58ff029ffda"
      local vte_src="$CACHE/src-vte-0.76.0" vte_stage="$CACHE/vte-stage"
      local vte_patch="$src/build-aux/0001-add-notification-and-shell-precmd-preexec.patch"
      if [[ ! -f "$src/.chimera-verified-source" ]]; then
        have curl || { log "curl is required to fetch the pinned Ptyxis source archive"; return 1; }
        have sha256sum || { log "sha256sum is required to verify the Ptyxis source archive"; return 1; }
        curl --fail --location --retry 5 --retry-delay 2 -o "$ptyxis_archive" \
          "https://download.gnome.org/sources/ptyxis/46/ptyxis-46.8.tar.xz" || { log "Unable to fetch Ptyxis 46.8 source archive"; return 1; }
        echo "$ptyxis_sha256  $ptyxis_archive" | sha256sum -c - >/dev/null || { log "Ptyxis 46.8 source archive failed SHA-256 verification"; return 1; }
        rm -rf "$src" && mkdir -p "$src"
        tar -xJf "$ptyxis_archive" -C "$src" --strip-components=1 || { log "Unable to unpack Ptyxis 46.8 source archive"; return 1; }
        touch "$src/.chimera-verified-source"
      fi
      [[ -f "$vte_patch" ]] || { log "Ptyxis source archive is missing the VTE container-API patch"; return 1; }
      # Pinned patched VTE: the container API ptyxis 46.x needs ships inside
      # ptyxis's own patch, so VTE must be rebuilt with it applied.
      if [[ ! -f "$vte_stage/.chimera-verified-vte" ]]; then
        have curl || { log "curl is required to fetch the pinned VTE source archive"; return 1; }
        have sha256sum || { log "sha256sum is required to verify the VTE source archive"; return 1; }
        curl --fail --location --retry 5 --retry-delay 2 -o "$vte_archive" \
          "https://download.gnome.org/sources/vte/0.76/vte-0.76.0.tar.xz" || { log "Unable to fetch VTE 0.76.0 source archive"; return 1; }
        echo "$vte_sha256  $vte_archive" | sha256sum -c - >/dev/null || { log "VTE 0.76.0 source archive failed SHA-256 verification"; return 1; }
        rm -rf "$vte_src" && mkdir -p "$vte_src"
        tar -xJf "$vte_archive" -C "$vte_src" --strip-components=1 || { log "Unable to unpack VTE 0.76.0 source archive"; return 1; }
        (cd "$vte_src" && patch -p1 --forward < "$vte_patch") || { log "Unable to apply Ptyxis's VTE container-API patch to VTE 0.76.0"; return 1; }
        grep -q "vte_terminal_get_current_container_name" "$vte_src/src/vte/vteterminal.h" || { log "Patched VTE header still lacks vte_terminal_get_current_container_name"; return 1; }
        rm -rf "$vte_stage" && mkdir -p "$vte_stage"
        # Same config-opts as org.gnome.Ptyxis.Devel.json; --libdir pinned to
        # the multiarch path noble itself uses so the staged copy replaces the
        # distro libvte at runtime instead of shadowing it. meson accepts only
        # lowercase buildtype values (release, debug, ...).
        (cd "$vte_src" && meson setup build --prefix=/usr --libdir="lib/$(cc -dumpmachine)" --buildtype=release \
          -Dgtk3=false -Dgtk4=true -Dglade=false -Dgir=false -Dvapi=false -Ddocs=false \
          && DESTDIR="$vte_stage" ninja -C build install) || { log "Patched VTE 0.76.0 build failed"; return 1; }
        local staged_vte_so
        staged_vte_so="$(find "$vte_stage" -name 'libvte-2.91-gtk4.so*' -print -quit)"
        [[ -n "$staged_vte_so" ]] || { log "Patched VTE build did not produce libvte-2.91-gtk4.so"; return 1; }
        nm -D "$staged_vte_so" 2>/dev/null | grep -q "vte_terminal_get_current_container_name" || { log "Staged libvte does not export vte_terminal_get_current_container_name"; return 1; }
        mkdir -p "$PREFIX/lib" "$PREFIX/share"
        cp -a "$vte_stage/usr/lib/." "$PREFIX/lib/" || { log "Unable to stage patched VTE libraries into the ISO prefix"; return 1; }
        if [[ -d "$vte_stage/usr/share" ]]; then cp -a "$vte_stage/usr/share/." "$PREFIX/share/"; fi
        touch "$vte_stage/.chimera-verified-vte"
      fi
      # Fail closed on every run: the ISO prefix must carry the patched libvte.
      local prefix_vte_so
      prefix_vte_so="$(find "$PREFIX/lib" -name 'libvte-2.91-gtk4.so*' -print -quit 2>/dev/null)"
      [[ -n "$prefix_vte_so" ]] || { log "ISO prefix is missing libvte-2.91-gtk4 from the pinned patched VTE build"; return 1; }
      nm -D "$prefix_vte_so" 2>/dev/null | grep -q "vte_terminal_get_current_container_name" || { log "libvte in the ISO prefix lacks the Ptyxis container API"; return 1; }
      local vte_pc vte_pcdir vte_libdir
      vte_pc="$(find "$PREFIX" -name 'vte-2.91-gtk4.pc' -print -quit 2>/dev/null)"
      [[ -n "$vte_pc" ]] || { log "ISO prefix is missing vte-2.91-gtk4.pc from the patched VTE build"; return 1; }
      vte_pcdir="$(dirname "$vte_pc")"
      vte_libdir="$(dirname "$prefix_vte_so")"
      local -a ptyxis_env=(PKG_CONFIG_PATH="$vte_pcdir${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
                           LD_LIBRARY_PATH="$vte_libdir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
                           LIBRARY_PATH="$vte_libdir${LIBRARY_PATH:+:$LIBRARY_PATH}")
      [[ "$(env "${ptyxis_env[@]}" pkg-config --variable=pcfiledir vte-2.91-gtk4 2>/dev/null)" == "$vte_pcdir" ]] || { log "pkg-config did not resolve vte-2.91-gtk4 to the pinned patched VTE"; return 1; }
      env "${ptyxis_env[@]}" pkg-config --modversion vte-2.91-gtk4 >/dev/null || { log "Patched VTE pkg-config metadata is unusable"; return 1; }
      # meson accepts only lowercase buildtype values (release, debug, ...).
      (cd "$src" && env "${ptyxis_env[@]}" meson setup build --prefix=/usr --buildtype=release \
        && env "${ptyxis_env[@]}" ninja -C build) || { log "Ptyxis 46.8 build against the pinned patched VTE failed"; return 1; }
      [[ -x "$src/build/src/ptyxis" ]] || { log "Ptyxis build did not produce build/src/ptyxis"; return 1; }
      # The binary must actually depend on the container API the patched VTE
      # provides, and must have no unresolved shared libraries.
      nm -D --undefined-only "$src/build/src/ptyxis" 2>/dev/null | grep -q "vte_terminal_get_current_container_name" || { log "Ptyxis binary does not reference the patched VTE container API"; return 1; }
      if env "${ptyxis_env[@]}" ldd "$src/build/src/ptyxis" 2>/dev/null | grep -q "not found"; then log "Ptyxis has unresolved shared library dependencies"; return 1; fi
      install -m 0755 "$src/build/src/ptyxis" "$PREFIX/bin/ptyxis" ;;

    fish) (cd "$src" && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j"$(nproc)"); cp "$src/build/fish" "$PREFIX/bin/" ;;
    zsh) (cd "$src" && ./Util/preconfig || autoconf && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/Src/zsh" "$PREFIX/bin/" ;;
    bash) (cd "$src" && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/bash" "$PREFIX/bin/" ;;
    dash) (cd "$src" && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/src/dash" "$PREFIX/bin/" ;;
    mksh) (cd "$src" && sh Build.sh -r -j"$(nproc)"); find "$src" -type f -name mksh -perm -111 -exec cp {} "$PREFIX/bin/mksh" \; -quit ;;
    elvish) (cd "$src" && go build -o "$PREFIX/bin/elvish" ./cmd/elvish);;
    nushell) (cd "$src" && cargo build --release --bin nu); cp "$src/target/release/nu" "$PREFIX/bin/" ;;
    *) return 1;;
  esac
  local built
  case "$id" in kitty) built="$PREFIX/bin/kitty";; *) built="$PREFIX/bin/$id";; esac
  verify_target_binary "$built" || { rm -f "$built"; return 1; }
}
# Prefer distro-provided binaries for desktop terminals; source builds are enabled for projects with reliable recipes.
for b in xterm gnome-terminal konsole xfce4-terminal foot kitty; do install_existing "$b" || log "$b remains unavailable until a matching target package is staged"; done
if [[ "$MODE" != "binary-only" ]]; then
  source_build alacritty https://github.com/alacritty/alacritty.git || log "Alacritty source build unavailable; package/binary fallback required"
  source_build wezterm https://github.com/wezterm/wezterm.git || log "WezTerm source build unavailable; package/binary fallback required"
  source_build contour https://github.com/contour-terminal/contour.git || log "Contour source build unavailable; package/binary fallback required"
  source_build ghostty https://github.com/ghostty-org/ghostty.git || log "Ghostty source build unavailable; package/binary fallback required"
  source_build ptyxis https://gitlab.gnome.org/chergert/ptyxis.git || log "Ptyxis source build unavailable; package/binary fallback required"
fi
# blackbox-terminal ships /usr/bin/blackbox-terminal while the terminal
# registry's provider name is "blackbox". Stage a compatibility alias so the
# packaged provider resolves; the ELF behind the alias is still independently
# verified by the gate below.
if [[ -x "$PREFIX/bin/blackbox-terminal" && ! -e "$PREFIX/bin/blackbox" ]]; then
  ln -s blackbox-terminal "$PREFIX/bin/blackbox"
  log "Staged blackbox compatibility alias for packaged blackbox-terminal"
fi
# The desktop registry is only complete when every entry resolves to a real
# executable for this target architecture. Missing providers stop ISO staging.
for binary in xterm gnome-terminal konsole xfce4-terminal foot kitty \
              alacritty wezterm ghostty contour ptyxis terminator kgx tilix \
              mate-terminal qterminal sakura terminology lxterminal blackbox; do
  install_existing "$binary" || { log "REQUIRED TERMINAL PROVIDER MISSING: $binary"; exit 2; }
done
log "All 20 Aurora terminal binaries are present and target-architecture verified."
log "Terminal registry staged at $PREFIX/share/chimera/aurora/terminals/registry.json"
