#!/usr/bin/env python3
"""Prepare deterministic SVGA boot media and firmware-safe PNG fallback frames."""
from __future__ import annotations
import argparse, hashlib, json, shutil, subprocess, sys
from pathlib import Path

def run(args: list[str]) -> str:
    p=subprocess.run(args,check=True,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    return p.stdout.strip()

def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",required=True,type=Path,help="User-provided Init.mp4")
    ap.add_argument("--output",required=True,type=Path,help="Boot media staging directory")
    ap.add_argument("--frames",type=int,default=12)
    ap.add_argument("--width",type=int,default=800)
    ap.add_argument("--height",type=int,default=600)
    ns=ap.parse_args()
    if ns.frames<2 or ns.frames>120: ap.error("--frames must be between 2 and 120")
    if ns.width<320 or ns.height<200: ap.error("target dimensions are too small")
    for tool in ("ffmpeg","ffprobe"):
        if not shutil.which(tool): raise SystemExit(f"required tool not found: {tool}")
    if not ns.input.is_file(): raise SystemExit(f"input video not found: {ns.input}")
    probe=json.loads(run(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_type,width,height","-of","json",str(ns.input)]))
    videos=[s for s in probe.get("streams",[]) if s.get("codec_type")=="video"]
    duration=float(probe.get("format",{}).get("duration",0))
    if not videos or duration<=0: raise SystemExit("input has no valid video stream/duration")
    ns.output.mkdir(parents=True,exist_ok=True)
    frames=ns.output/"init-frames"; frames.mkdir(parents=True,exist_ok=True)
    for old in frames.glob("frame-*.png"): old.unlink()
    # Uniformly sample the full clip; scale to fit, pad to the firmware's SVGA canvas.
    vf=f"fps={ns.frames}/{duration:.9f},scale={ns.width}:{ns.height}:force_original_aspect_ratio=decrease,pad={ns.width}:{ns.height}:(ow-iw)/2:(oh-ih)/2,format=rgb24"
    run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(ns.input),"-vf",vf,"-frames:v",str(ns.frames),"-start_number","1",str(frames/"frame-%02d.png")])
    produced=sorted(frames.glob("frame-*.png"))
    if len(produced)!=ns.frames: raise SystemExit(f"expected {ns.frames} frames, produced {len(produced)}")
    shutil.copy2(ns.input,ns.output/"Init.mp4")
    manifest={"schema":"chimera-init-media/v1","source":ns.input.name,"source_sha256":hashlib.sha256(ns.input.read_bytes()).hexdigest(),"duration_seconds":duration,"video":{"path":"Init.mp4","optional":True},"fallback":{"directory":"init-frames","format":"png","width":ns.width,"height":ns.height,"frames":[{"path":p.relative_to(ns.output).as_posix(),"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in produced],"playback":"sequential","frame_count":len(produced)}}
    (ns.output/"init-media-manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(f"Prepared Init.mp4 and {len(produced)} SVGA fallback frames ({ns.width}x{ns.height}).")
    return 0
if __name__=="__main__": raise SystemExit(main())
