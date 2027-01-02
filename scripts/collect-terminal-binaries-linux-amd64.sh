#!/usr/bin/env bash
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends ca-certificates file binutils coreutils bash \
  xterm konsole xfce4-terminal foot kitty tilix mate-terminal qterminal sakura lxterminal gnome-console terminology \
  2>/tmp/term-apt.err || true
# gnome-terminal/ptyxis/blackbox/terminator may have different package names; try separately
for p in gnome-terminal terminator ptyxis blackbox-terminal; do apt-get install -y --no-install-recommends "$p" 2>/dev/null || true; done
OUT="${1:-/work/aurora/terminals/prebuilt/linux-amd64}"
mkdir -p "$OUT/bin"
# map binary names
copy_bin(){ local name="$1"; local src; src="$(command -v "$name" 2>/dev/null || true)"; if [[ -n "$src" && -x "$src" ]]; then cp -Lf "$src" "$OUT/bin/$name"; echo "COPIED $name <- $src"; else echo "MISSING $name"; fi; }
for b in xterm gnome-terminal konsole xfce4-terminal foot kitty alacritty wezterm ghostty contour ptyxis terminator kgx tilix mate-terminal qterminal sakura terminology lxterminal blackbox; do copy_bin "$b"; done
# also copy needed libs? no, just binaries as requested
(cd "$OUT/bin" && sha256sum * > ../SHA256SUMS.txt 2>/dev/null || true)
echo '==FILES=='
ls -la "$OUT/bin" || true
echo '==SHA=='
cat "$OUT/SHA256SUMS.txt" || true
