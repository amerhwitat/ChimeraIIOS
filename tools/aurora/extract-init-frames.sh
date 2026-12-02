#!/usr/bin/env bash
set -Eeuo pipefail
VIDEO="${1:?Usage: extract-init-frames.sh INPUT.mp4 OUTPUT_DIR [WIDTHxHEIGHT]}"
OUT="${2:?Usage: extract-init-frames.sh INPUT.mp4 OUTPUT_DIR [WIDTHxHEIGHT]}"
SIZE="${3:-800x600}"
[[ "$SIZE" =~ ^[1-9][0-9]*x[1-9][0-9]*$ ]] || { echo "Invalid frame size: $SIZE (expected WIDTHxHEIGHT)" >&2; exit 2; }
WIDTH="${SIZE%x*}"
HEIGHT="${SIZE#*x}"
command -v ffmpeg >/dev/null || { echo "ffmpeg is required to extract Init.mp4 frames" >&2; exit 2; }
mkdir -p "$OUT"
# Deterministic numbered PNG sequence, SVGA-sized by default. The boot player
# can display these sequentially when video decode is unavailable.
ffmpeg -hide_banner -loglevel error -y -i "$VIDEO" -vf "fps=12,scale=$WIDTH:$HEIGHT:force_original_aspect_ratio=decrease,pad=$WIDTH:$HEIGHT:(ow-iw)/2:(oh-ih)/2:black,format=rgb24" -vsync 0 "$OUT/frame-%05d.png"
count="$(find "$OUT" -maxdepth 1 -type f -name 'frame-*.png' | wc -l)"
(( count > 0 )) || { echo "No frames extracted from $VIDEO" >&2; exit 3; }
printf '{"schema":"CHIMERA-INIT-FRAMES-1","source":"Init.mp4","width":%s,"height":%s,"fps":12,"count":%s,"pattern":"frame-%%05d.png"}\n' "$WIDTH" "$HEIGHT" "$count" > "$OUT/manifest.json"
echo "[OK] Extracted $count SVGA frames to $OUT"
