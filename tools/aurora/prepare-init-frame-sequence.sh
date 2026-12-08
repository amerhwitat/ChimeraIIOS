#!/usr/bin/env bash
# Decode a short SVGA boot-animation sequence from the canonical Init.mp4.
# Requires ffmpeg; never changes the source video.
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC="${1:-$ROOT/desktop/aurora/assets/Init.mp4}"
OUT="${2:-$ROOT/build/boot-animation/init-frames}"
FPS="${BOOT_FRAME_FPS:-1}"
COUNT="${BOOT_FRAME_COUNT:-12}"
WIDTH=800
HEIGHT=600
command -v ffmpeg >/dev/null 2>&1 || { echo "ERROR: ffmpeg is required to prepare the SVGA frame fallback" >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 is required to write the frame manifest" >&2; exit 2; }
[[ -s "$SRC" ]] || { echo "ERROR: canonical Init.mp4 not found: $SRC" >&2; exit 2; }
[[ "$FPS" =~ ^[1-9][0-9]*$ && "$COUNT" =~ ^[1-9][0-9]*$ ]] || { echo "ERROR: frame FPS/count must be positive integers" >&2; exit 2; }
rm -rf -- "$OUT"
mkdir -p -- "$OUT"
ffmpeg -hide_banner -loglevel error -nostdin -y -i "$SRC" \
  -vf "tpad=stop_mode=clone:stop_duration=12,fps=$FPS,scale=$WIDTH:$HEIGHT:force_original_aspect_ratio=decrease,pad=$WIDTH:$HEIGHT:(ow-iw)/2:(oh-ih)/2:color=black,format=rgb24" \
  -frames:v "$COUNT" -start_number 1 "$OUT/frame-%02d.png"
python3 - "$OUT" "$SRC" "$FPS" "$WIDTH" "$HEIGHT" <<'PY'
import hashlib,json,os,sys
out,src,fps,w,h=sys.argv[1:]
frames=sorted(x for x in os.listdir(out) if x.endswith(".png"))
if not frames:
    raise SystemExit("ERROR: ffmpeg produced no SVGA fallback frames")
for i,name in enumerate(frames,1):
    if name != f"frame-{i:02d}.png":
        raise SystemExit(f"ERROR: non-contiguous frame sequence: {name}")
manifest={
 "schema":"KORONOS-BOOT-FRAMES-1",
 "source":os.path.basename(src),
 "source_sha256":hashlib.sha256(open(src,"rb").read()).hexdigest(),
 "width":int(w),"height":int(h),"fps":int(fps),
 "frame_count":len(frames),"frames":frames,
 "playback":"ordered image sequence; graphical boot only; serial/text boot is never delayed"
}
with open(os.path.join(out,"manifest.json"),"w",encoding="utf-8") as f:
 json.dump(manifest,f,ensure_ascii=False,indent=2); f.write("\n")
print(f"[BOOT-ART] generated {len(frames)} SVGA frames at {w}x{h}")
PY
