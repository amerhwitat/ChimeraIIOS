#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: scripts/import-aurora-shell-suite.sh

Usage:
  scripts/import-aurora-shell-suite.sh [options] [arguments]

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
CACHE="${CHIMERA_SHELL_CACHE:-/var/tmp/chimera-shell-cache-${UID:-$(id -u)}}"
MODE="${CHIMERA_SHELL_MODE:-source-first}"
mkdir -p "$PREFIX/bin" "$PREFIX/share/chimera/aurora/shells" "$CACHE"
cp "$ROOT/aurora/shells/registry.json" "$PREFIX/share/chimera/aurora/shells/registry.json"
log(){ printf '[AURORA-SHELL] %s\n' "$*"; }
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
copy_if_present(){ local b="$1"; local p; for p in "$PREFIX/bin/$b" "$DEST/bin/$b" "$DEST/usr/local/bin/$b"; do if [[ -x "$p" ]] && verify_target_binary "$p" && glibc_compatible "$p"; then log "Verified target-rootfs provider: $p"; return 0; fi; done; log "$b has no verified target-rootfs provider"; return 1; }
clone(){ local id="$1" url="$2"; local src="$CACHE/src-$id"; if [[ ! -d "$src" ]]; then log "Cloning $id"; git clone --depth 1 "$url" "$src"; fi; printf '%s' "$src"; }
build_source(){
  local id="$1" url="$2" src
  require_native_build_arch || return 1
  host_can_build_for_target || return 1
  src="$(clone "$id" "$url")"
  case "$id" in
    bash) (cd "$src" && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/bash" "$PREFIX/bin/bash" ;;
    zsh) (cd "$src" && (./Util/preconfig || autoconf) && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/Src/zsh" "$PREFIX/bin/zsh" ;;
    fish) (cd "$src" && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build -j"$(nproc)"); cp "$src/build/fish" "$PREFIX/bin/fish" ;;
    dash) (cd "$src" && ./configure --prefix=/usr && make -j"$(nproc)"); cp "$src/src/dash" "$PREFIX/bin/dash" ;;
    mksh) (cd "$src" && sh Build.sh -r -j"$(nproc)"); find "$src" -type f -name mksh -perm -111 -exec cp {} "$PREFIX/bin/mksh" \; -quit ;;
    elvish) have go || return 1; (cd "$src" && go build -o "$PREFIX/bin/elvish" ./cmd/elvish) ;;
    nushell) have cargo || return 1; (cd "$src" && cargo build --release --bin nu); cp "$src/target/release/nu" "$PREFIX/bin/nu" ;;
    yash) (cd "$src" && ./configure --prefix=/usr && make -j"$(nproc)"); find "$src" -type f -name yash -perm -111 -exec cp {} "$PREFIX/bin/yash" \; -quit ;;
    *) return 1 ;;
  esac
  local built
  case "$id" in nushell) built="$PREFIX/bin/nu";; *) built="$PREFIX/bin/$id";; esac
  verify_target_binary "$built" || { rm -f "$built"; return 1; }
}
for b in bash zsh fish dash mksh elvish nu yash; do copy_if_present "$b" || true; done
[[ "$MODE" == "binary-only" ]] && { log "Binary-only mode selected; using packages/prebuilt artifacts already present"; exit 0; }
build_source bash https://git.savannah.gnu.org/git/bash.git || log "Bash source build unavailable; keeping system/package Bash"
build_source zsh https://github.com/zsh-users/zsh.git || log "Zsh source build unavailable; keeping system/package Zsh"
build_source fish https://github.com/fish-shell/fish-shell.git || log "fish source build unavailable; keeping system/package fish"
build_source dash https://git.kernel.org/pub/scm/utils/dash/dash.git || log "dash source build unavailable; keeping system/package dash"
build_source mksh https://github.com/MirBSD/mksh.git || log "mksh source build unavailable; keeping system/package mksh"
build_source elvish https://github.com/elves/elvish.git || log "Elvish source build unavailable; keeping system/package Elvish"
build_source nushell https://github.com/nushell/nushell.git || log "Nushell source build unavailable; keeping system/package Nushell"
build_source yash https://github.com/magicant/yash.git || log "Yash source build unavailable; keeping system/package Yash"
# Do not let an unavailable package or failed source build masquerade as a
# complete shell registry. Verify every registered shell against the target
# ELF+glibc and prune providers that cannot be produced ABI-compatibly here.
missing=()
for item in "bash:bash" "zsh:zsh" "fish:fish" "dash:dash" "mksh:mksh" \
            "elvish:elvish" "nushell:nu" "yash:yash"; do
  id="${item%%:*}"; binary="${item#*:}"
  if copy_if_present "$binary"; then
    continue
  fi
  missing+=("$id")
  rm -f "$PREFIX/bin/$binary" "$DEST/bin/$binary" "$DEST/usr/local/bin/$binary" 2>/dev/null || true
done
verified_count="$((8 - ${#missing[@]}))"
if (( verified_count <= 0 )); then
  log "REQUIRED SHELL PROVIDER MISSING: no verified shell providers found"
  exit 2
fi
if ((${#missing[@]} > 0)); then
  python3 - "$PREFIX/share/chimera/aurora/shells/registry.json" "${missing[@]}" <<'PY' || true
import json, sys
path, drop = sys.argv[1], set(sys.argv[2:])
with open(path) as fh:
    data = json.load(fh)
before = len(data.get("entries", []))
data["entries"] = [e for e in data.get("entries", []) if e.get("id") not in drop and e.get("binary") not in drop]
data["unavailable"] = sorted(drop)
with open(path, "w") as fh:
    json.dump(data, fh, indent=2, ensure_ascii=False)
    fh.write("\n")
print(f"[AURORA-SHELL] registry entries {before} -> {len(data['entries'])}; pruned: {', '.join(sorted(drop))}")
PY
fi
log "Aurora shell stage complete: ${verified_count}/8 verified; pruned ${#missing[@]}: ${missing[*]:-none}"
log "Shell registry staged at $PREFIX/share/chimera/aurora/shells/registry.json"
