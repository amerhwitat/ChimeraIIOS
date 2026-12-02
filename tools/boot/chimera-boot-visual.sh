#!/usr/bin/env bash

# --- Chimera II OS standard help ---
if [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  cat <<'CHIMERA_HELP'
Chimera II OS script: tools/boot/chimera-boot-visual.sh

Usage:
  tools/boot/chimera-boot-visual.sh [options] [arguments]

Options:
  -h, --help    Show this help and exit successfully.

Notes:
  This help entry is provided consistently across Chimera II OS shell tools.
  The script's existing command-line interface and environment variables remain unchanged.
CHIMERA_HELP
  exit 0
fi
set -euo pipefail

ROOT="${CHIMERA_REPO_ROOT:-/usr/share/chimera}"
ASSET_DIR="${CHIMERA_BOOT_ASSET_DIR:-/boot/visual}"
RUN_DIR="${CHIMERA_RUNTIME_DIR:-/run/chimera}"
LOG="${CHIMERA_BOOT_LOG:-$RUN_DIR/boot.log}"
BG="${CHIMERA_AURORA_BACKGROUND_JPG:-$ASSET_DIR/aurora-wayland-glass.jpg}"
VIDEO="${CHIMERA_BOOT_VIDEO:-$ASSET_DIR/Init.mp4}"
FRAMES="${CHIMERA_BOOT_FRAMES:-$ASSET_DIR/init-frames}"

mkdir -p "$RUN_DIR"
: > "$LOG"
exec 2> >(tee -a "$LOG" >&2)
[[ "${CHIMERA_VERBOSE:-0}" == "1" ]] && set -x
log(){ printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$LOG"; }
PROGRESS="${CHIMERA_PROGRESS_HELPER:-/usr/share/chimera/aurora-progress.sh}"
progress(){ [[ -x "$PROGRESS" ]] && "$PROGRESS" set "$1" "$2" "$3" >/dev/null 2>&1 || true; }
log "Chimera II visual boot runtime starting"
progress 0 "Firmware" "Starting Chimera II visual boot"
log "Aurora background: $BG"

if [[ -f "$BG" ]]; then
  if command -v swaybg >/dev/null 2>&1; then
    swaybg -i "$BG" -m fill >/tmp/chimera-aurora-background.log 2>&1 &
    echo $! > "$RUN_DIR/aurora-background.pid"
    progress 8 "Spit Fire" "Aurora boot background ready"
    log "[ OK ] Aurora background compositor"
  elif command -v feh >/dev/null 2>&1; then
    feh --bg-fill "$BG" >/tmp/chimera-aurora-background.log 2>&1 || true
    log "[ OK ] Aurora background image"
  else
    log "[ .. ] Aurora background staged (no background provider yet)"
  fi
else
  log "[WARN] Aurora background is missing"
fi

start_frame_sequence() {
  if [[ -s "$FRAMES/manifest.json" ]] && command -v feh >/dev/null 2>&1; then
    feh --fullscreen --auto-zoom --slideshow-delay 0.083333 --hide-pointer "$FRAMES"/frame-*.png >/tmp/chimera-boot-frames.log 2>&1 &
    echo $! > "$RUN_DIR/boot-frames.pid"
    progress 12 "Spit Fire" "SVGA Init frame sequence started"
    log "[ OK ] SVGA Init PNG sequence (feh)"
  elif [[ -s "$FRAMES/manifest.json" ]]; then
    log "[WARN] SVGA PNG sequence is staged, but feh is unavailable"
  else
    log "[WARN] No MP4 decoder or SVGA frame sequence available"
  fi
}
VIDEO_STARTED=0
if [[ -f "$VIDEO" && "${CHIMERA_FORCE_INIT_FRAMES:-0}" != "1" ]]; then
  # Do not assume that an installed player can decode this file. Start it,
  # wait briefly, and detect immediate decoder/renderer failure before falling
  # back to the pre-extracted SVGA PNG sequence.
  if command -v mpv >/dev/null 2>&1; then
    mpv --fs --no-terminal --loop-file=inf "$VIDEO" >/tmp/chimera-boot-video.log 2>&1 &
    VIDEO_PID=$!
    sleep 2
    VIDEO_STATE="$(ps -o stat= -p "$VIDEO_PID" 2>/dev/null | tr -d ' ' || true)"
    if [[ -n "$VIDEO_STATE" && "$VIDEO_STATE" != Z* ]]; then
      echo "$VIDEO_PID" > "$RUN_DIR/boot-video.pid"
      VIDEO_STARTED=1
      progress 12 "Spit Fire" "Init.mp4 boot animation started"
      log "[ OK ] Aurora MP4 boot video (mpv)"
    else
      wait "$VIDEO_PID" 2>/dev/null || true
      log "[WARN] mpv could not start Init.mp4; falling back to SVGA frames"
    fi
  elif command -v gst-launch-1.0 >/dev/null 2>&1; then
    gst-launch-1.0 -q filesrc location="$VIDEO" ! decodebin ! videoconvert ! autovideosink sync=false >/tmp/chimera-boot-video.log 2>&1 &
    VIDEO_PID=$!
    sleep 2
    VIDEO_STATE="$(ps -o stat= -p "$VIDEO_PID" 2>/dev/null | tr -d ' ' || true)"
    if [[ -n "$VIDEO_STATE" && "$VIDEO_STATE" != Z* ]]; then
      echo "$VIDEO_PID" > "$RUN_DIR/boot-video.pid"
      VIDEO_STARTED=1
      progress 12 "Spit Fire" "Init.mp4 boot animation started"
      log "[ OK ] Aurora MP4 boot video (GStreamer)"
    else
      wait "$VIDEO_PID" 2>/dev/null || true
      log "[WARN] GStreamer could not start Init.mp4; falling back to SVGA frames"
    fi
  else
    log "[WARN] No MP4 player installed; falling back to SVGA frames"
  fi
fi
if [[ "$VIDEO_STARTED" != "1" ]]; then
  if [[ "${CHIMERA_FORCE_INIT_FRAMES:-0}" == "1" ]]; then
    log "[INFO] Forced SVGA PNG sequence mode requested"
  elif [[ ! -f "$VIDEO" ]]; then
    log "[WARN] Chimera boot video is missing"
  fi
  start_frame_sequence
fi

progress 20 "Spit Fire" "Native bootstrap / handoff"
for svc in spitfire jasper koronos kore spotnik aegis nucleus; do
  if command -v systemctl >/dev/null 2>&1 && systemctl is-active --quiet "$svc" 2>/dev/null; then
    log "[ OK ] service/$svc"
  else
    log "[ .. ] service/$svc (waiting)"
  fi
  case "$svc" in
    spitfire) progress 25 "Spit Fire" "Native bootloader stage";;
    jasper) progress 35 "Jasper" "Boot policy manager";;
    koronos) progress 55 "Koronos" "Kernel handoff";;
    kore) progress 65 "Kore" "Core services";;
    spotnik) progress 75 "Spotnik" "Network services";;
    aegis) progress 85 "Aegis" "Security services";;
    nucleus) progress 92 "Nucleus" "Service graph";;
  esac
done
progress 96 "Aurora" "Preparing desktop compositor"
log "[ OK ] boot visual layer initialized"
progress 100 "Aurora" "Boot visual layer ready"
log "[ OK ] boot log available at $LOG"

if [[ "${CHIMERA_BOOT_LOG_OVERLAY:-1}" == "1" ]]; then
  if command -v foot >/dev/null 2>&1; then
    foot --app-id=chimera-boot-log --title="Chimera II OS Boot Log" sh -c 'tail -F /run/chimera/boot.log' >/tmp/chimera-boot-overlay.log 2>&1 &
  elif command -v alacritty >/dev/null 2>&1; then
    alacritty --title "Chimera II OS Boot Log" -e sh -c 'tail -F /run/chimera/boot.log' >/tmp/chimera-boot-overlay.log 2>&1 &
  fi
fi
