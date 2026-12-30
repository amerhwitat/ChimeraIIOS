#!/usr/bin/env python3
"""Verify the actual ISO staging tree contains a complete, hash-verified Aurora intro."""
from __future__ import annotations
import argparse, hashlib, json, struct, sys
from pathlib import Path

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if len(data) != 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(f"invalid PNG header: {path}")
    return struct.unpack(">II", data[16:24])

def verify(root: Path, frames: int) -> dict:
    video = root / "Init.mp4"
    if not video.is_file() or video.stat().st_size < 1024:
        raise ValueError(f"missing or implausibly small intro video: {video}")
    with video.open("rb") as stream:
        header = stream.read(12)
    if len(header) < 12 or header[4:8] != b"ftyp":
        raise ValueError(f"invalid MP4/ISO-BMFF signature: {video}")
    entries = []
    frame_dir = root / "init-frames"
    for number in range(1, frames + 1):
        frame = frame_dir / f"frame-{number:02d}.png"
        if not frame.is_file() or frame.stat().st_size < 256:
            raise ValueError(f"missing or implausibly small fallback frame: {frame}")
        width, height = png_dimensions(frame)
        if (width, height) != (800, 600):
            raise ValueError(f"{frame} has dimensions {width}x{height}, expected 800x600")
        entries.append({"path": frame.relative_to(root).as_posix(), "sha256": sha256(frame), "width": width, "height": height})
    manifest = {"schema": "chimera-iso-media-sha256/v1", "video": {"path": "Init.mp4", "sha256": sha256(video)}, "frames": entries}
    (root / "media-sha256.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path, help="ISO boot/visual directory")
    parser.add_argument("--frames", type=int, default=12)
    args = parser.parse_args()
    try:
        result = verify(args.root, args.frames)
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"Verified Init.mp4 and {len(result['frames'])} 800x600 PNG fallback frames.")
    print(f"Video SHA-256: {result['video']['sha256']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
