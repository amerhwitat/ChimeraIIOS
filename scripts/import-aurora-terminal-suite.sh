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
ensure_terminal_build_dependencies() {
  local -a packages=(pkg-config libfontconfig1-dev libfreetype6-dev gettext \
    libgtk-4-dev libadwaita-1-dev libharfbuzz-dev blueprint-compiler \
    libegl1-mesa-dev libdbus-1-dev libsystemd-dev libpulse-dev libasound2-dev \
    libwayland-dev libxkbcommon-dev libxkbcommon-x11-dev \
    libxcb-ewmh-dev xorg-dev)
  local -a missing=()
  local package
  if ! have apt-get; then
    log "apt-get unavailable; cannot provision GTK4/libadwaita/Harfbuzz, Wayland/XKB, audio, fontconfig or Ghostty build dependencies"
    return 1
  fi
  for package in "${packages[@]}"; do
    case "$package" in
      pkg-config) have pkg-config || missing+=("$package") ;;
      libfontconfig1-dev) pkg-config --exists fontconfig 2>/dev/null || missing+=("$package") ;;
      libfreetype6-dev) pkg-config --exists freetype2 2>/dev/null || missing+=("$package") ;;
      gettext) have msgfmt || missing+=("$package") ;;
      libgtk-4-dev) pkg-config --exists gtk4 2>/dev/null || missing+=("$package") ;;
      libadwaita-1-dev) pkg-config --exists libadwaita-1 2>/dev/null || missing+=("$package") ;;
      libharfbuzz-dev) pkg-config --exists harfbuzz 2>/dev/null || missing+=("$package") ;;
      blueprint-compiler) have blueprint-compiler || missing+=("$package") ;;
      libegl1-mesa-dev) pkg-config --exists egl 2>/dev/null || missing+=("$package") ;;
      libdbus-1-dev) pkg-config --exists dbus-1 2>/dev/null || missing+=("$package") ;;
      libsystemd-dev) pkg-config --exists libsystemd 2>/dev/null || missing+=("$package") ;;
      libpulse-dev) pkg-config --exists libpulse 2>/dev/null || missing+=("$package") ;;
      libasound2-dev) pkg-config --exists alsa 2>/dev/null || missing+=("$package") ;;
      libwayland-dev) pkg-config --exists wayland-client 2>/dev/null || missing+=("$package") ;;
      libxkbcommon-dev) pkg-config --exists xkbcommon 2>/dev/null || missing+=("$package") ;;
      libxkbcommon-x11-dev) pkg-config --exists xkbcommon-x11 2>/dev/null || missing+=("$package") ;;
      libxcb-ewmh-dev) pkg-config --exists xcb-ewmh 2>/dev/null || missing+=("$package") ;;
      xorg-dev) dpkg-query -W -f='${Status}' xorg-dev 2>/dev/null | grep -q 'install ok installed' || missing+=("$package") ;;
    esac
  done
  (("${#missing[@]}" == 0)) && return 0
  [[ "$(id -u)" == 0 ]] || { log "Missing terminal build dependencies require root: ${missing[*]}"; return 1; }
  log "Installing missing terminal source-build dependencies: ${missing[*]}"
  apt-get update -o Acquire::Retries=5
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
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
  local pinned_ref=""
  [[ "$id" == "ghostty" ]] && pinned_ref="v${CHIMERA_GHOSTTY_VERSION:-1.4.0}"
  if [[ ! -d "$src" ]]; then
    log "Cloning $id from $url (HTTP/1.1, retryable)"
    mkdir -p "$CACHE"
    local cloned=0 attempt repo archive
    repo="${url#https://github.com/}"
    repo="${repo%.git}"
    for attempt in 1 2 3 4 5; do
      rm -rf "$src"
      local -a clone_args=(--depth 1 --single-branch)
      [[ -n "$pinned_ref" ]] && clone_args+=(--branch "$pinned_ref")
      [[ "$id" == "wezterm" ]] && clone_args+=(--recurse-submodules)
      if git -c http.version=HTTP/1.1 -c http.lowSpeedLimit=1 -c http.lowSpeedTime=600 \
          clone "${clone_args[@]}" "$url" "$src"; then
        cloned=1
        break
      fi
      sleep "$((attempt * 5))"
    done
    if [[ "$cloned" != 1 ]]; then
      archive="$CACHE/$id-source.tar.gz"
      log "$id Git clone failed; falling back to GitHub codeload"
      local branch_name
      local -a source_refs=(main master)
      [[ -n "$pinned_ref" ]] && source_refs=("$pinned_ref")
      for branch_name in "${source_refs[@]}"; do
        for attempt in 1 2 3 4 5; do
          rm -f "$archive"
          rm -rf "$src" "$CACHE/$id-source"
          mkdir -p "$CACHE/$id-source"
          if curl --fail --location --retry 5 --retry-delay 5 --connect-timeout 30 --max-time 900 \
              -o "$archive" "https://codeload.github.com/$repo/tar.gz/refs/heads/$branch_name" || \
             curl --fail --location --retry 5 --retry-delay 5 --connect-timeout 30 --max-time 900 \
              -o "$archive" "https://codeload.github.com/$repo/tar.gz/refs/tags/$branch_name"; then
            tar -xzf "$archive" -C "$CACHE/$id-source"
            local extracted
            extracted="$(find "$CACHE/$id-source" -mindepth 1 -maxdepth 1 -type d -print -quit)"
            if [[ -n "$extracted" ]]; then
              mv "$extracted" "$src"
              cloned=1
              break 2
            fi
          fi
          sleep "$((attempt * 5))"
        done
      done
    fi
    [[ "$cloned" == 1 ]] || { log "Unable to fetch $id after Git and codeload retries"; return 1; }
  fi
  case "$id" in
    alacritty)
      ensure_terminal_build_dependencies || return 1
      ensure_rust_toolchain || return 1
      (cd "$src" && cargo +stable build --release)
      [[ -x "$src/target/release/alacritty" ]] || { log "Alacritty build completed without producing target/release/alacritty"; return 1; }
      install -m 0755 "$src/target/release/alacritty" "$PREFIX/bin/alacritty" ;;
    wezterm)
      ensure_terminal_build_dependencies || return 1
      have git || { log "git is required to initialize WezTerm submodules"; return 1; }
      log "Initializing WezTerm recursive submodules"
      (cd "$src" && git submodule update --init --recursive)
      [[ -x "$src/get-deps" ]] || { log "WezTerm get-deps script is missing from the source checkout"; return 1; }
      # WezTerm's get-deps bootstrap checks for Rust itself, so provision the
      # stable toolchain before invoking it (not afterward).
      ensure_rust_toolchain || return 1
      log "Running the upstream WezTerm dependency bootstrap"
      (cd "$src" && ./get-deps)
      (cd "$src" && cargo +stable build --release --bin wezterm-gui 2>&1 | tee "$CACHE/wezterm-build.log") || {
        log "WezTerm cargo build failed; final build log follows"
        tail -n 100 "$CACHE/wezterm-build.log" || true
        return 1
      }
      [[ -x "$src/target/release/wezterm-gui" ]] || { log "WezTerm did not produce target/release/wezterm-gui; see $CACHE/wezterm-build.log"; return 1; }
      install -m 0755 "$src/target/release/wezterm-gui" "$PREFIX/bin/wezterm" ;;
    contour)
      if ! find /usr /opt -name Qt6Config.cmake -print -quit 2>/dev/null | grep -q .; then
        if have apt-get; then
          log "Installing Qt6 development files required by Contour renderer"
          apt-get update -o Acquire::Retries=5 && apt-get install -y --no-install-recommends qt6-base-dev qt6-base-dev-tools qt6-tools-dev || { log "Unable to install Qt6 development files"; return 1; }
        else
          log "Qt6Config.cmake is missing and apt-get is unavailable; Contour cannot be built"
          return 1
        fi
      fi
      log "Building Contour without optional bundled WASI status-line extensions (native terminal remains enabled)"
      (cd "$src" && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCONTOUR_EXTENSIONS_BUNDLED=OFF && cmake --build build -j"$(nproc)")
      find "$src/build" -type f -name contour -perm -111 -exec cp {} "$PREFIX/bin/contour" \; -quit ;;
    ghostty)
      ensure_terminal_build_dependencies || return 1
      have python3 || return 1
      local zigver venv
      if [[ -f "$src/.zig-version" ]]; then
        zigver="$(tr -d '[:space:]' < "$src/.zig-version")"
      elif [[ -f "$src/build.zig.zon" ]]; then
        zigver="$(sed -nE 's/^[[:space:]]*\.minimum_zig_version[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/p' "$src/build.zig.zon" | head -n1)"
      else
        zigver=""
      fi
      [[ -n "$zigver" ]] || {
        log "Ghostty source has neither a usable .zig-version nor build.zig.zon minimum_zig_version"
        return 1
      }
      # Avoid requiring ensurepip/python3-venv on the build host. Install
      # the pinned Zig package into an isolated cache directory instead.
      local zig_python pip_cmd
      zig_python="$CACHE/zig-python-$zigver"
      if ! python3 -m pip --version >/dev/null 2>&1 && ! have pip3 && ! have pip; then
        if have apt-get; then
          log "Bootstrapping python3-pip for the pinned Ghostty Zig package"
          apt-get update -o Acquire::Retries=5 && apt-get install -y --no-install-recommends python3-pip || { log "Unable to install python3-pip"; return 1; }
        else
          log "No pip executable and apt-get is unavailable; cannot install Ghostty Zig toolchain"
          return 1
        fi
      fi
      if python3 -m pip --version >/dev/null 2>&1; then
        pip_cmd=(python3 -m pip)
      elif have pip3; then
        pip_cmd=(pip3)
      elif have pip; then
        pip_cmd=(pip)
      else
        log "Ghostty requires pip to install its pinned Zig toolchain; install python3-pip"
        return 1
      fi
      mkdir -p "$zig_python"
      "${pip_cmd[@]}" install --disable-pip-version-check --no-warn-script-location --upgrade --target "$zig_python" "ziglang==$zigver"
      # Ghostty 1.4+ requires GTK 4.18/libadwaita 1.7, newer than Ubuntu 24.04.
      # Pin the 1.3.2 line (GTK 4.14/libadwaita 1.5) and let Zig build
      # gtk4-layer-shell from source because Noble does not package it.
      (cd "$src" && PYTHONPATH="$zig_python${PYTHONPATH:+:$PYTHONPATH}" python3 -m ziglang build -Doptimize=ReleaseFast -fno-sys=gtk4-layer-shell)
      [[ -x "$src/zig-out/bin/ghostty" ]] || { log "Ghostty build completed without producing zig-out/bin/ghostty"; return 1; }
      install -m 0755 "$src/zig-out/bin/ghostty" "$PREFIX/bin/ghostty" ;;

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
# A focused CI mode compiles the two native terminal applications whose
# previous failures were caused by missing system headers/submodules. It uses
# the exact production source_build() path but does not require the other
# registry providers to be staged in the temporary CI rootfs.
if [[ -n "${CHIMERA_TERMINAL_BUILD_ONLY:-}" ]]; then
  IFS=',' read -r -a build_only <<< "$CHIMERA_TERMINAL_BUILD_ONLY"
  for terminal in "${build_only[@]}"; do
    case "$terminal" in
      wezterm) source_build wezterm https://github.com/wez/wezterm.git ;;
      ghostty) source_build ghostty https://github.com/ghostty-org/ghostty.git ;;
      *) log "Unsupported CHIMERA_TERMINAL_BUILD_ONLY entry: $terminal"; exit 2 ;;
    esac
    verify_target_binary "$PREFIX/bin/$terminal" || { log "Native build did not produce a verified $terminal target binary"; exit 2; }
  done
  log "Focused native terminal build checks passed: ${build_only[*]}"
  exit 0
fi

# Prefer distro-provided binaries for desktop terminals; source builds are enabled for projects with reliable recipes.
for b in xterm gnome-terminal konsole xfce4-terminal foot kitty; do install_existing "$b" || log "$b remains unavailable until a matching target package is staged"; done
if [[ "$MODE" != "binary-only" ]]; then
  source_build alacritty https://github.com/alacritty/alacritty.git || log "Alacritty source build unavailable; package/binary fallback required"
  source_build wezterm https://github.com/wezterm/wezterm.git || log "WezTerm source build unavailable; package/binary fallback required"
  source_build contour https://github.com/contour-terminal/contour.git || log "Contour source build unavailable; package/binary fallback required"
  source_build ghostty https://github.com/ghostty-org/ghostty.git || log "Ghostty source build unavailable; package/binary fallback required"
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
