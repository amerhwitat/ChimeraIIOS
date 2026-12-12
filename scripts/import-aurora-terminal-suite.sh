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
target_glibc_version(){
  local libc
  libc="$(find "$DEST/lib" "$DEST/usr/lib" -maxdepth 3 -name 'libc.so.6' 2>/dev/null | head -n1)"
  [[ -n "$libc" ]] || return 1
  objdump -T "$libc" 2>/dev/null | grep -o 'GLIBC_2\.[0-9]*' | sort -V | tail -n1 | sed 's/^GLIBC_//'
}
host_glibc_version(){ getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}'; }
glibc_requirement(){
  local binary="$1" req
  req="$(objdump -T "$binary" 2>/dev/null | grep -o 'GLIBC_2\.[0-9]*' | sort -V | tail -n1 | sed 's/^GLIBC_//')"
  [[ -n "$req" ]] && printf '%s' "$req"
}
glibc_compatible(){
  local binary="$1" req have
  req="$(glibc_requirement "$binary")"
  [[ -n "$req" ]] || return 0
  have="$(target_glibc_version)" || return 0
  [[ -n "$have" ]] || return 0
  [[ "$(printf '%s\n%s\n' "$req" "$have" | sort -V | tail -n1)" == "$have" ]] || {
    log "ABI mismatch for $binary: requires GLIBC_$req but target rootfs provides GLIBC_$have"; return 1; }
}
host_can_build_for_target(){
  local h t
  h="$(host_glibc_version)"; t="$(target_glibc_version)" || return 0
  [[ -n "$h" && -n "$t" ]] || return 0
  [[ "$(printf '%s\n%s\n' "$h" "$t" | sort -V | tail -n1)" == "$t" ]] || {
    log "Skipping host-native source build: host glibc $h is newer than target rootfs glibc $t (would produce an ABI-incompatible binary)"; return 1; }
}
install_existing(){ local b="$1"; local p; for p in "$PREFIX/bin/$b" "$DEST/bin/$b" "$DEST/usr/local/bin/$b"; do if [[ -x "$p" ]] && verify_target_binary "$p" && glibc_compatible "$p"; then log "Verified target-rootfs provider: $p"; return 0; fi; done; log "$b has no verified target-rootfs provider"; return 1; }
ensure_terminal_build_dependencies() {
  local -a packages=(pkg-config libfontconfig1-dev libfreetype6-dev gettext libssl-dev)
  local -a missing=()
  local package
  if ! have apt-get; then
    log "apt-get unavailable; cannot provision Alacritty fontconfig/freetype or Ghostty gettext build dependencies"
    return 1
  fi
  for package in "${packages[@]}"; do
    case "$package" in
      pkg-config) have pkg-config || missing+=("$package") ;;
      libfontconfig1-dev) pkg-config --exists fontconfig 2>/dev/null || missing+=("$package") ;;
      libfreetype6-dev) pkg-config --exists freetype2 2>/dev/null || missing+=("$package") ;;
      gettext) have msgfmt || missing+=("$package") ;;
      libssl-dev) pkg-config --exists openssl 2>/dev/null || missing+=("$package") ;;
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
  host_can_build_for_target || return 1;
  local id="$1" url="$2"; local src="$CACHE/src-$id"
  if [[ ! -d "$src" ]]; then log "Cloning $id from $url"; git clone --depth 1 "$url" "$src"; fi
  case "$id" in
    alacritty)
      ensure_terminal_build_dependencies || return 1
      ensure_rust_toolchain || return 1
      (cd "$src" && cargo +stable build --release)
      [[ -x "$src/target/release/alacritty" ]] || { log "Alacritty build completed without producing target/release/alacritty"; return 1; }
      install -m 0755 "$src/target/release/alacritty" "$PREFIX/bin/alacritty" ;;
    wezterm) if ! have rustup; then   log "Installing official rustup stable toolchain for WezTerm (Ubuntu archive Rust may be too old)";   have curl || { log "curl is required to bootstrap rustup"; return 1; };   curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable; fi; export PATH="$HOME/.cargo/bin:$PATH"; rustup toolchain install stable --profile minimal; (cd "$src" && cargo +stable build --release --bin wezterm-gui 2>&1 | tee "$CACHE/wezterm-build.log"); [[ -x "$src/target/release/wezterm-gui" ]] || { log "WezTerm did not produce target/release/wezterm-gui; see $CACHE/wezterm-build.log"; return 1; }; install -m 0755 "$src/target/release/wezterm-gui" "$PREFIX/bin/wezterm" ;;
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
      (cd "$src" && PYTHONPATH="$zig_python${PYTHONPATH:+:$PYTHONPATH}" python3 -m ziglang build -Doptimize=ReleaseFast)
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
# Prefer distro-provided binaries for desktop terminals; source builds are enabled for projects with reliable recipes.
for b in xterm gnome-terminal konsole xfce4-terminal foot kitty; do install_existing "$b" || log "$b remains unavailable until a matching target package is staged"; done
if [[ "$MODE" != "binary-only" ]]; then
  source_build alacritty https://github.com/alacritty/alacritty.git || log "Alacritty source build unavailable; package/binary fallback required"
  source_build wezterm https://github.com/wezterm/wezterm.git || log "WezTerm source build unavailable; package/binary fallback required"
  source_build contour https://github.com/contour-terminal/contour.git || log "Contour source build unavailable; package/binary fallback required"
  source_build ghostty https://github.com/ghostty-org/ghostty.git || log "Ghostty source build unavailable; package/binary fallback required"
fi
# Only providers that resolve to a real, ABI-compatible executable for this
# target are kept. Providers that cannot be produced on this build host are
# pruned from the staged registry (and any broken binary removed) so the ISO
# ships only verified launchers instead of failing the whole build.
missing=()
for binary in xterm gnome-terminal konsole xfce4-terminal foot kitty \
              alacritty wezterm ghostty contour ptyxis terminator kgx tilix \
              mate-terminal qterminal sakura terminology lxterminal blackbox; do
  if install_existing "$binary"; then
    continue
  fi
  missing+=("$binary")
  rm -f "$PREFIX/bin/$binary" "$DEST/bin/$binary" "$DEST/usr/local/bin/$binary" 2>/dev/null || true
done
verified_count="$((20 - ${#missing[@]}))"
if (( verified_count <= 0 )); then
  log "REQUIRED TERMINAL PROVIDER MISSING: no verified terminal providers found"
  exit 2
fi
if ((${#missing[@]} > 0)); then
  python3 - "$PREFIX/share/chimera/aurora/terminals/registry.json" "${missing[@]}" <<'PY' || true
import json, sys
path, drop = sys.argv[1], set(sys.argv[2:])
with open(path) as fh:
    data = json.load(fh)
before = len(data.get("entries", []))
data["entries"] = [e for e in data.get("entries", []) if e.get("binary") not in drop]
data["unavailable"] = sorted(drop)
with open(path, "w") as fh:
    json.dump(data, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"[AURORA-TERMINAL] registry entries {before} -> {len(data['entries'])}; pruned: {', '.join(sorted(drop))}")
PY
fi
log "Aurora terminal stage complete: ${verified_count}/20 verified; pruned ${#missing[@]}: ${missing[*]:-none}"
log "Terminal registry staged at $PREFIX/share/chimera/aurora/terminals/registry.json"
