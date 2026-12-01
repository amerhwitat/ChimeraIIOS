#!/usr/bin/env bash
set -Eeuo pipefail
ROOTFS="${CHIMERA_ROOTFS_DIR:?CHIMERA_ROOTFS_DIR is required}"
APPS="$ROOTFS/usr/share/applications"
mkdir -p "$APPS"

find_binary() {
  local name="$1" candidate
  for candidate in "$ROOTFS/usr/bin/$name" "$ROOTFS/bin/$name" "$ROOTFS/usr/local/bin/$name"; do
    if [[ -x "$candidate" ]]; then printf '%s' "$candidate"; return 0; fi
  done
  return 1
}

desktop_for() {
  local id="$1" name="$2" bin="$3" executable
  executable="$(find_binary "$bin")" || {
    printf '[AURORA-TERMINALS] Not staging desktop entry; target binary missing: %s\n' "$bin"
    return 0
  }
  cat > "$APPS/chimera-terminal-$id.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=$name
Comment=Aurora terminal emulator backed by the native Chimera PTY/session service
Exec=$executable
Terminal=false
Icon=utilities-terminal
Categories=System;TerminalEmulator;Utility;Development;
Keywords=terminal;shell;chimera;طرفية;شيميرا;
StartupNotify=true
X-Chimera-Aurora=true
X-Chimera-Terminal-ID=$id
EOF
}

# The terminal center is advertised only when its actual application exists.
if center="$(find_binary aurora-terminal-center)"; then
  cat > "$APPS/chimera-terminal-center.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Aurora Terminal Center
Comment=Chimera II OS terminal emulator and shell launcher
Exec=$center
Terminal=false
Categories=System;TerminalEmulator;
X-Chimera-Aurora=true
X-Chimera-Panel=Terminals & Shells
EOF
fi

while IFS='|' read -r id name bin; do
  [[ -n "$id" ]] || continue
  desktop_for "$id" "$name" "$bin"
done <<'TERMINALS'
xterm|XTerm|xterm
gnome-terminal|GNOME Terminal|gnome-terminal
konsole|Konsole|konsole
xfce4-terminal|XFCE Terminal|xfce4-terminal
foot|Foot|foot
kitty|Kitty|kitty
alacritty|Alacritty|alacritty
wezterm|WezTerm|wezterm
ghostty|Ghostty|ghostty
contour|Contour|contour
ptyxis|Ptyxis|ptyxis
terminator|Terminator|terminator
kgx|GNOME Console|kgx
tilix|Tilix|tilix
mate-terminal|MATE Terminal|mate-terminal
qterminal|QTerminal|qterminal
sakura|Sakura|sakura
terminology|Terminology|terminology
lxterminal|LXTerminal|lxterminal
blackbox-terminal|Black Box|blackbox
rio|Rio Terminal|rio
tabby|Tabby Terminal|tabby
hyper|Hyper Terminal|hyper
TERMINALS
