#!/usr/bin/env python3
"""Package 12 fixed-size RGB24 Init.mp4 fallback frames for the native kernel."""
from __future__ import annotations
import argparse
import os
import struct
import tempfile
from pathlib import Path

MAGIC = b"CHMIFR1\0"
VERSION = 1
WIDTH = 800
HEIGHT = 600
BPP = 24
FRAME_COUNT = 12
FRAME_BYTES = WIDTH * HEIGHT * 3
HEADER = struct.Struct("<8sIIIIII")

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raw = args.raw.read_bytes()
    expected = FRAME_BYTES * FRAME_COUNT
    if len(raw) != expected:
        raise SystemExit(f"raw frame sequence size mismatch: expected={expected} actual={len(raw)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    header = HEADER.pack(MAGIC, VERSION, WIDTH, HEIGHT, BPP, FRAME_COUNT, FRAME_BYTES)
    fd, temp_name = tempfile.mkstemp(prefix=args.output.name + ".", suffix=".tmp", dir=args.output.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(header)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_name, args.output)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise
    with args.output.open("rb") as packaged:
        actual_header = packaged.read(HEADER.size)
    if actual_header != header or args.output.stat().st_size != HEADER.size + expected:
        raise SystemExit("packaged Init.frames header or payload length verification failed")
    print(f"INIT_FRAME_SEQUENCE_OK frames={FRAME_COUNT} size={args.output.stat().st_size}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
