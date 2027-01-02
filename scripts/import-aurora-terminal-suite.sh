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
  # Header dependencies used by Ghostty's GTK4/libadwaita UI and HarfBuzz
  # text shaping must be present before Zig translate-c runs. Alacritty also
  # consumes fontconfig/freetype. Keep these as build-host development
  # packages; runtime target providers are still independently ELF-verified.
  local -a packages=(pkg-config meson ninja-build python3-gi libxml2-utils libfontconfig1-dev libfreetype6-dev gettext
    libgtk-4-dev libadwaita-1-dev libsystemd-dev libharfbuzz-dev
    libx11-dev libx11-xcb-dev libxcb1-dev libxcb-render0-dev libxcb-shape0-dev libxcb-xfixes0-dev
    libxcb-icccm4-dev libxcb-image0-dev libxcb-keysyms1-dev libxcb-randr0-dev libxcb-util-dev libxcb-ewmh-dev
    libxkbcommon-dev libxkbcommon-x11-dev libwayland-dev libegl1-mesa-dev libssl-dev)
  # libgtk4-layer-shell-dev is not packaged in Ubuntu 24.04; Ghostty falls back
  # to its bundled copy via -fno-sys=gtk4-layer-shell when the header is absent.
  # Only request it when the active apt repositories actually offer it, so a
  # missing optional package cannot abort the whole dependency install batch.
  if apt-cache show libgtk4-layer-shell-dev >/dev/null 2>&1; then
    packages+=(libgtk4-layer-shell-dev)
  fi
  local -a missing=()
  local package
  if ! have apt-get; then
    log "apt-get unavailable; cannot provision GTK4/libadwaita/HarfBuzz/fontconfig/freetype build dependencies"
    return 1
  fi
  for package in "${packages[@]}"; do
    case "$package" in
      pkg-config) have pkg-config || missing+=("$package") ;;
      libfontconfig1-dev) pkg-config --exists fontconfig 2>/dev/null || missing+=("$package") ;;
      libfreetype6-dev) pkg-config --exists freetype2 2>/dev/null || missing+=("$package") ;;
      gettext) have msgfmt || missing+=("$package") ;;
      libxml2-utils) have xmllint || missing+=("$package") ;;
      libgtk-4-dev) pkg-config --exists gtk4 2>/dev/null || missing+=("$package") ;;
      libadwaita-1-dev) pkg-config --exists libadwaita-1 2>/dev/null || missing+=("$package") ;;
      libgtk4-layer-shell-dev) dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -q "install ok installed" || missing+=("$package") ;;
      libsystemd-dev) pkg-config --exists libsystemd 2>/dev/null || missing+=("$package") ;;
      meson) have meson || missing+=("$package") ;;
      ninja-build) have ninja || missing+=("$package") ;;
      python3-gi) python3 -c 'import gi' >/dev/null 2>&1 || missing+=("$package") ;;
      libharfbuzz-dev) pkg-config --exists harfbuzz 2>/dev/null || missing+=("$package") ;;
      libx11-dev) pkg-config --exists x11 2>/dev/null || missing+=("$package") ;;
      libx11-xcb-dev) pkg-config --exists x11-xcb 2>/dev/null || missing+=("$package") ;;
      libxcb1-dev) pkg-config --exists xcb 2>/dev/null || missing+=("$package") ;;
      libxcb-render0-dev) pkg-config --exists xcb-render 2>/dev/null || missing+=("$package") ;;
      libxcb-shape0-dev) pkg-config --exists xcb-shape 2>/dev/null || missing+=("$package") ;;
      libxcb-xfixes0-dev) pkg-config --exists xcb-xfixes 2>/dev/null || missing+=("$package") ;;
      libxcb-icccm4-dev) pkg-config --exists xcb-icccm 2>/dev/null || missing+=("$package") ;;
      libxcb-image0-dev) pkg-config --exists xcb-image 2>/dev/null || missing+=("$package") ;;
      libxcb-keysyms1-dev) pkg-config --exists xcb-keysyms 2>/dev/null || missing+=("$package") ;;
      libxcb-randr0-dev) pkg-config --exists xcb-randr 2>/dev/null || missing+=("$package") ;;
      libxcb-util-dev) pkg-config --exists xcb-util 2>/dev/null || missing+=("$package") ;;
      libxcb-ewmh-dev) pkg-config --exists xcb-ewmh 2>/dev/null || missing+=("$package") ;;
      libxkbcommon-dev) pkg-config --exists xkbcommon 2>/dev/null || missing+=("$package") ;;
      libxkbcommon-x11-dev) pkg-config --exists xkbcommon-x11 2>/dev/null || missing+=("$package") ;;
      libwayland-dev) pkg-config --exists wayland-client 2>/dev/null || missing+=("$package") ;;
      libegl1-mesa-dev) pkg-config --exists egl 2>/dev/null || missing+=("$package") ;;
      libssl-dev) pkg-config --exists openssl 2>/dev/null || missing+=("$package") ;;
    esac
  done
  (("${#missing[@]}" == 0)) && return 0
  [[ "$(id -u)" == 0 ]] || { log "Missing terminal build dependencies require root: ${missing[*]}"; return 1; }
  log "Installing missing terminal source-build dependencies: ${missing[*]}"
  apt-get update -o Acquire::Retries=5
  DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
}
ensure_blueprint_compiler() {
  local found src="$CACHE/blueprint-compiler" module_dir
  export PATH="/usr/local/bin:$PATH"
  blueprint_module_path() {
    local candidate
    for candidate in /usr/local/lib/python*/site-packages/blueprintcompiler \
                     /usr/local/lib/python*/dist-packages/blueprintcompiler \
                     /usr/lib/python*/site-packages/blueprintcompiler \
                     /usr/lib/python*/dist-packages/blueprintcompiler; do
      [[ -d "$candidate" ]] && { printf '%s\n' "$candidate"; return 0; }
    done
    return 1
  }
  blueprint_version_ok() {
    have blueprint-compiler || return 1
    found="$(blueprint-compiler --version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)"
    [[ -n "$found" ]] || return 1
    [[ "$(printf '%s\n' 0.20.0 "$found" | sort -V | head -n1)" == "0.20.0" ]]
  }
  if ! blueprint_version_ok; then
    [[ "$(id -u)" == 0 ]] || { log "Ghostty Git builds require blueprint-compiler >=0.20.0; root privileges are needed to install it"; return 1; }
    if ! have git || ! have meson || ! have ninja; then log "git, meson, and ninja are required to build blueprint-compiler"; return 1; fi
    if [[ ! -d "$src/.git" ]]; then rm -rf "$src"; git clone --depth 1 https://gitlab.gnome.org/GNOME/blueprint-compiler.git "$src"; else git -C "$src" pull --ff-only; fi
    if [[ -d "$src/build" ]]; then
      (cd "$src" && meson setup --wipe build --prefix=/usr/local --buildtype=release && meson install -C build)
    else
      (cd "$src" && meson setup build --prefix=/usr/local --buildtype=release && meson install -C build)
    fi
    hash -r
  fi
  # Debian's /usr/bin/python3 may omit the site-packages directory selected
  # by Meson. Add the installed module's parent to PYTHONPATH explicitly.
  module_dir="$(blueprint_module_path)" || {
    log "blueprint-compiler launcher exists but its blueprintcompiler Python module is missing"
    return 1
  }
  # Preserve an existing PYTHONPATH with a separator; without this, the
  # module path is concatenated to the previous entry and Python cannot find it.
  export PYTHONPATH="$(dirname "$module_dir")${PYTHONPATH:+:$PYTHONPATH}"

  # Make the module importable by ordinary "python3" invocations too (Ghostty's
  # build invokes blueprint-compiler via Meson/CMake helpers that do not inherit
  # this function's PYTHONPATH). A .pth file in the active purelib directory
  # persists the module path across shells.
  local python_site_dir
  python_site_dir="$(python3 -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')" || {
    log "Unable to determine the active Python 3 site-packages directory"
    return 1
  }
  [[ -n "$python_site_dir" ]] || { log "Python 3 returned an empty site-packages directory"; return 1; }
  install -d "$python_site_dir"
  printf '%s\n' "$(dirname "$module_dir")" > "$python_site_dir/blueprint-compiler.pth"

  # Meson may install the Python package under /usr/local while its generated
  # launcher uses /usr/bin/python3, whose sys.path can omit that directory.
  # Keep the generated entry point as .real and install a small stable wrapper
  # that discovers the module directory on every invocation (including from a
  # fresh interactive shell, where this function's exported PYTHONPATH is gone).
  local launcher real_launcher
  launcher="$(command -v blueprint-compiler)"
  real_launcher="/usr/local/libexec/blueprint-compiler.real"
  install -d /usr/local/libexec
  if [[ ! -x "$real_launcher" && "$launcher" != "$real_launcher" && -f "$launcher" ]]; then
    install -m 0755 "$launcher" "$real_launcher"
  fi
  cat > /usr/local/bin/blueprint-compiler <<'BLUEPRINT_LAUNCHER'
#!/usr/bin/env bash
set -e
for module_dir in /usr/local/lib/python*/site-packages/blueprintcompiler \
                  /usr/local/lib/python*/dist-packages/blueprintcompiler \
                  /usr/lib/python*/site-packages/blueprintcompiler \
                  /usr/lib/python*/dist-packages/blueprintcompiler; do
  if [[ -d "$module_dir" ]]; then
    export PYTHONPATH="$(dirname "$module_dir")${PYTHONPATH:+:$PYTHONPATH}"
    break
  fi
done
exec /usr/local/libexec/blueprint-compiler.real "$@"
BLUEPRINT_LAUNCHER
  chmod 0755 /usr/local/bin/blueprint-compiler
  hash -r
  blueprint_version_ok || { log "blueprint-compiler must be >=0.20.0 (detected: ${found:-unknown})"; return 1; }
  blueprint-compiler --version >/dev/null 2>&1 || { log "blueprint-compiler cannot import its Python module from $module_dir"; return 1; }
  env -u PYTHONPATH python3 -c 'from blueprintcompiler import main' >/dev/null 2>&1 || {
    log "python3 still cannot import blueprintcompiler after installing $python_site_dir/blueprint-compiler.pth"
    return 1
  }
  log "Verified blueprint-compiler $found with standalone Python import via $python_site_dir"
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
  local id="$1" url="$2" ref="${3:-}"; local src="$CACHE/src-$id"
  if [[ ! -d "$src/.git" ]]; then
    log "Cloning $id from $url${ref:+ at $ref}"
    rm -rf "$src"
    if [[ -n "$ref" ]]; then git clone --depth 1 --branch "$ref" "$url" "$src"; else git clone --depth 1 "$url" "$src"; fi
  elif [[ "$id" == contour ]]; then
    # A cached shallow checkout can otherwise keep retrying the same broken
    # revision forever after the importer itself has been updated.
    log "Refreshing cached Contour source to the current upstream revision"
    git -C "$src" fetch --depth 1 origin || { log "Unable to refresh cached Contour source"; return 1; }
    git -C "$src" reset --hard FETCH_HEAD || { log "Unable to reset cached Contour source"; return 1; }
  elif [[ -n "$ref" ]]; then
    git -C "$src" fetch --depth 1 origin "refs/tags/$ref" || { log "Unable to refresh cached $ref tag for $id"; return 1; }
    git -C "$src" checkout --detach FETCH_HEAD || { log "Unable to check out $ref for $id"; return 1; }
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
      if ! have rustup; then
        log "Installing official rustup stable toolchain for WezTerm (Ubuntu archive Rust may be too old)"
        have curl || { log "curl is required to bootstrap rustup"; return 1; }
        curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable
      fi
      export PATH="$HOME/.cargo/bin:$PATH"
      rustup toolchain install stable --profile minimal
      (cd "$src" && cargo +stable build --release --bin wezterm-gui 2>&1 | tee "$CACHE/wezterm-build.log")
      [[ -x "$src/target/release/wezterm-gui" ]] || { log "WezTerm did not produce target/release/wezterm-gui; see $CACHE/wezterm-build.log"; return 1; }
      install -m 0755 "$src/target/release/wezterm-gui" "$PREFIX/bin/wezterm" ;;
    contour)
      ensure_terminal_build_dependencies || return 1
      # Follow Contour's maintained Ubuntu dependency recipe. The project now
      # requires Qt Quick/QML, Multimedia, ShaderTools, Cairo, libunicode and
      # GSL in addition to the basic Qt6 widgets packages; the former minimal
      # package list allowed CMake to start but could not produce the GUI target.
      if ! have apt-get; then log "apt-get is required to provision Contour build dependencies"; return 1; fi
      log "Installing Contour's Ubuntu Qt6/C++23 build dependencies"
      apt-get update -o Acquire::Retries=5 || { log "apt metadata refresh failed for Contour dependencies"; return 1; }
      local -a contour_packages=(
        build-essential cmake ninja-build pkg-config extra-cmake-modules g++
        libc6-dev libcairo2-dev libfontconfig1-dev libfreetype6-dev libharfbuzz-dev
        libssh2-1-dev libpng-dev libssl-dev zlib1g-dev libsystemd-dev libutempter-dev
        libx11-xcb-dev libxkbcommon-dev libxkbcommon-x11-dev libyaml-cpp-dev
        libgl1-mesa-dev libglvnd-dev libqt6opengl6-dev qt6-base-dev qt6-base-dev-tools
        qt6-base-private-dev qt6-declarative-dev qt6-multimedia-dev qt6-qpa-plugins
        qt6-shadertools-dev qt6-svg-dev qt6-wayland-dev
        libwayland-dev wayland-protocols
        qml6-module-qt-labs-platform qml6-module-qtqml-workerscript
        qml6-module-qtquick-controls qml6-module-qtquick-layouts
        qml6-module-qtmultimedia qml6-module-qtquick-templates
        qml6-module-qtquick-window catch2 libxcb-cursor-dev
      )
      # Ubuntu shipped qt6-wayland-dev-tools only through 24.10; newer
      # releases include qtwaylandscanner in qt6-wayland-dev. Debian also
      # does not use this Ubuntu-only package split.
      local distro_id release_id
      distro_id="$(. /etc/os-release && printf '%s' "${ID:-}")"
      release_id="$(. /etc/os-release && printf '%s' "${VERSION_ID:-}")"
      if [[ "$distro_id" == ubuntu ]]; then
        case "$release_id" in
          22.04|22.10|23.04|23.10|24.04|24.10) contour_packages+=(qt6-wayland-dev-tools) ;;
        esac
      fi
      DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${contour_packages[@]}" || {
        log "Unable to install Contour's complete Qt6 build dependencies"; return 1;
      }
      # Current Contour requires CMake >= 3.25 and its Linux preset uses
      # preset schema v6. Ubuntu 22.04's archive CMake is 3.22, so provision
      # a compatible isolated CMake instead of failing before configuration.
      local cmake_version
      cmake_version="$(cmake --version | sed -n '1s/^cmake version //p')"
      if [[ "$(printf '%s\n' 3.25 "$cmake_version" | sort -V | head -n1)" != "3.25" ]]; then
        log "System CMake $cmake_version is too old for Contour; installing isolated CMake 3.x"
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-pip || {
          log "Unable to install pip for the Contour CMake toolchain"; return 1;
        }
        python3 -m pip install --disable-pip-version-check --no-warn-script-location \
          --target "$CACHE/contour-cmake" 'cmake>=3.25,<4' || {
            log "Unable to provision CMake >=3.25 for Contour"; return 1;
          }
        # pip --target installs both the cmake Python module and its launcher
        # under this cache root; expose the module so the launcher can import it.
        export PYTHONPATH="$CACHE/contour-cmake${PYTHONPATH:+:$PYTHONPATH}"
        export PATH="$CACHE/contour-cmake/bin:$PATH"
      fi
      cmake_version="$(cmake --version | sed -n '1s/^cmake version //p')"
      [[ "$(printf '%s\n' 3.25 "$cmake_version" | sort -V | head -n1)" == "3.25" ]] || {
        log "Contour requires CMake >=3.25; active version is $cmake_version"; return 1;
      }
      # Contour's own dependency preparer fetches the exact libunicode and GSL
      # versions expected by the checked-out source tree.
      (cd "$src" && PREPARE_ONLY_EMBEDS=ON QTVER=6 sh scripts/install-deps.sh) || {
        log "Contour embedded dependency preparation failed"; return 1;
      }
      log "Configuring Contour with its maintained gcc-release preset using CMake $cmake_version"
      (cd "$src" && cmake --preset gcc-release -DCONTOUR_TESTING=OFF \
        -DCONTOUR_INSTALL_TOOLS=OFF -DPEDANTIC_COMPILER=OFF \
        -DPEDANTIC_COMPILER_WERROR=OFF -DCONTOUR_EXTENSIONS=OFF \
        -DCONTOUR_EXTENSIONS_BUNDLED=OFF -DCONTOUR_WITH_SYSTEMD=OFF) || {
          log "Contour CMake preset configuration failed; inspect $src/out/gcc-release/CMakeFiles/CMakeConfigureLog.yaml"
          return 1
        }
      cmake --build "$src/out/gcc-release" --parallel "$(nproc)" --target contour || {
        log "Contour compile/link failed; inspect $src/out/gcc-release/ and $CACHE"
        return 1
      }
      local contour_bin=""
      contour_bin="$(find "$src/out/gcc-release" -type f -name contour -perm -111 -print -quit)"
      [[ -n "$contour_bin" ]] || { log "Contour build completed but its documented gcc-release output contains no executable named contour"; return 1; }
      install -m 0755 "$contour_bin" "$PREFIX/bin/contour"
      ;;
    ptyxis)
      # Ptyxis is not available in every build-host archive (notably older
      # Ubuntu releases), so build the real upstream GTK4 terminal instead
      # of allowing the registry entry to remain an unresolved placeholder.
      if ! have apt-get; then log "apt-get is required to provision Ptyxis build dependencies"; return 1; fi
      apt-get update -o Acquire::Retries=5 || { log "apt metadata refresh failed for Ptyxis dependencies"; return 1; }
      local -a ptyxis_packages=(
        build-essential pkg-config gettext appstream desktop-file-utils
        meson ninja-build libglib2.0-dev libgtk-4-dev libadwaita-1-dev
        libjson-glib-dev libportal-gtk4-dev libvte-2.91-gtk4-dev
      )
      DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${ptyxis_packages[@]}" || {
        log "Unable to install Ptyxis GTK4/libadwaita/VTE build dependencies"; return 1;
      }
      local meson_version
      meson_version="$(meson --version 2>/dev/null || printf '0.0.0')"
      if [[ "$(printf '%s\\n' 1.0.0 "$meson_version" | sort -V | head -n1)" != "1.0.0" ]]; then
        log "System Meson $meson_version is too old for Ptyxis; installing isolated Meson"
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-pip || {
          log "Unable to install pip for the Ptyxis Meson toolchain"; return 1;
        }
        python3 -m pip install --disable-pip-version-check --no-warn-script-location \
          --target "$CACHE/ptyxis-meson" 'meson>=1.0,<2' || {
            log "Unable to provision Meson >=1.0 for Ptyxis"; return 1;
          }
        export PYTHONPATH="$CACHE/ptyxis-meson${PYTHONPATH:+:$PYTHONPATH}"
        export PATH="$CACHE/ptyxis-meson/bin:$PATH"
      fi
      meson_version="$(meson --version)"
      [[ "$(printf '%s\\n' 1.0.0 "$meson_version" | sort -V | head -n1)" == "1.0.0" ]] || {
        log "Ptyxis requires Meson >=1.0; active version is $meson_version"; return 1;
      }
      log "Configuring upstream Ptyxis with Meson $meson_version"
      (cd "$src" && meson setup _build --prefix=/usr --buildtype=release) || {
        log "Ptyxis Meson configuration failed; inspect $src/_build/meson-logs/meson-log.txt"; return 1;
      }
      meson compile -C "$src/_build" --jobs "$(nproc)" || {
        log "Ptyxis compile failed; inspect $src/_build/meson-logs"; return 1;
      }
      local ptyxis_bin=""
      ptyxis_bin="$(find "$src/_build" -type f -name ptyxis -perm -111 -print -quit)"
      [[ -n "$ptyxis_bin" ]] || { log "Ptyxis build completed without producing an executable named ptyxis"; return 1; }
      install -m 0755 "$ptyxis_bin" "$PREFIX/bin/ptyxis"
      ;;
    ghostty)
      ensure_terminal_build_dependencies || return 1
      ensure_blueprint_compiler || return 1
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
      # PyPI yanked ziglang 0.17.0 because its upload was incomplete and
      # explicitly recommends 0.17.1. Use the compatible bug-fix release
      # when Ghostty's pin still names the yanked 0.17.0 version.
      local zig_install_version="$zigver"
      if [[ "$zigver" == "0.17.0" ]]; then
        zig_install_version="0.17.1"
        log "Ghostty requests yanked Zig $zigver; using PyPI's replacement $zig_install_version"
      fi
      "${pip_cmd[@]}" install --root-user-action=ignore --disable-pip-version-check --no-warn-script-location --upgrade --target "$zig_python" "ziglang==$zig_install_version"
      PYTHONPATH="$zig_python${PYTHONPATH:+:$PYTHONPATH}" python3 -m ziglang version | grep -F "$zig_install_version" >/dev/null || {
        log "Installed Zig package does not report expected version $zig_install_version"; return 1;
      }
      local -a ghostty_build_args=(-Doptimize=ReleaseFast)
      # GResource XML files use xml-stripblanks; GLib requires xmllint at build time.
      have xmllint || { log "xmllint is required (install libxml2-utils)"; return 1; }
      export XMLLINT="${XMLLINT:-$(command -v xmllint)}"
      # A .pc file alone is insufficient: Zig translate-c needs the actual
      # gtk4-layer-shell.h header. Prefer Ghostty's pinned bundled copy whenever
      # pkg-config metadata or the development header is absent/incomplete.
      local layer_shell_header=""
      if pkg-config --exists gtk4-layer-shell-0 2>/dev/null; then
        layer_shell_header="$(pkg-config --variable=includedir gtk4-layer-shell-0 2>/dev/null)/gtk4-layer-shell/gtk4-layer-shell.h"
        [[ -f "$layer_shell_header" ]] || layer_shell_header="$(pkg-config --variable=includedir gtk4-layer-shell-0 2>/dev/null)/gtk4-layer-shell.h"
      fi
      if ! pkg-config --exists gtk4-layer-shell-0 2>/dev/null || [[ ! -f "$layer_shell_header" ]]; then
        log "gtk4-layer-shell development header missing; forcing Ghostty bundled dependency"
        ghostty_build_args+=(-fno-sys=gtk4-layer-shell)
      fi
      (cd "$src" && PYTHONPATH="$zig_python${PYTHONPATH:+:$PYTHONPATH}" python3 -m ziglang build "${ghostty_build_args[@]}")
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
  # Ghostty 1.4.x requires GTK 4.18 / libadwaita 1.7, while the Ubuntu 24.04
  # builder provides GTK 4.14 / libadwaita 1.5. Pin v1.3.1: its release notes
  # keep the GTK 4.14 / libadwaita 1.5 requirement, and its build.zig.zon hosts
  # every Zig dependency on deps.files.ghostty.org. The v1.2.3 pin failed
  # deterministically on a 404 iTerm2-Color-Schemes themes release asset and an
  # unreachable Codeberg git dependency (EndOfStream).
  source_build ghostty https://github.com/ghostty-org/ghostty.git v1.3.1 || log "Ghostty source build unavailable; package/binary fallback required"
  source_build ptyxis https://gitlab.gnome.org/chergert/ptyxis.git || log "Ptyxis source build unavailable; package/binary fallback required"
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
