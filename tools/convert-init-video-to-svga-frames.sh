#!/usr/bin/env bash
# Convert an existing Init.mp4 into deterministic 800x600 PNG frames for
# firmware/GRUB environments that cannot decode video.
set -euo pipefail
if [[ $# -ne 2 ]]; then
  echo "Usage: $0 /path/to/Init.mp4 /path/to/init-frames" >&2
  exit 2
fi
input="$(realpath "$1")"
out="$2"
[[ -s "$input" ]] || { echo "Input video is missing or empty: $input" >&2; exit 3; }
command -v ffmpeg >/dev/null 2>&1 || { echo "ffmpeg is required" >&2; exit 4; }
mkdir -p "$out"
rm -f "$out"/frame-*.png
ffmpeg -nostdin -y -loglevel error -i "$input" \
  -vf "tpad=stop_mode=clone:stop_duration=12,fps=1,scale=800:600:force_original_aspect_ratio=decrease,pad=800:600:(ow-iw)/2:(oh-ih)/2,format=rgb24" \
  -frames:v 12 -start_number 1 "$out/frame-%02d.png"
for i in {01..12}; do
  test -s "$out/frame-$i.png" || { echo "Missing frame-$i.png" >&2; exit 5; }
done
python3 - "$out" <<'PY'
from pathlib import Path
import struct,sys
for p in sorted(Path(sys.argv[1]).glob("frame-*.png")):
    b=p.read_bytes()
    if b[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II",b[16:24]) != (800,600):
        raise SystemExit(f"invalid SVGA frame: {p}")
print("12 SVGA frames validated: 800x600 PNG")
PY
