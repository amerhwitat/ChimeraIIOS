#!/usr/bin/env python3
"""Verify the sliced desktop icon manifest, PNG dimensions and content hashes."""
from __future__ import annotations
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ICON_DIR = ROOT / "desktop/aurora-shell/assets/icons/sliced"
MANIFEST = ICON_DIR / "manifest.json"

def main() -> int:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    icons = manifest.get("icons", [])
    if not icons:
        raise SystemExit("icon manifest contains no icons")
    failures = []
    for item in icons:
        name = item.get("png")
        path = ICON_DIR / str(name)
        if not name or not path.is_file():
            failures.append(f"{item.get('id')}: missing PNG {name!r}")
            continue
        raw = path.read_bytes()
        if len(raw) < 24 or raw[:8] != b"\x89PNG\r\n\x1a\n":
            failures.append(f"{name}: invalid PNG signature")
            continue
        width, height = struct.unpack(">II", raw[16:24])
        expected = item.get("png_size")
        if [width, height] != expected:
            failures.append(f"{name}: dimensions {width}x{height}, manifest={expected}")
        if expected != [120, 120]:
            failures.append(f"{name}: expected canonical 120x120 icon source, manifest={expected}")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != item.get("png_sha256"):
            failures.append(f"{name}: SHA-256 mismatch")
        if len(raw) != item.get("png_bytes"):
            failures.append(f"{name}: byte length mismatch")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"Verified {len(icons)} sliced icons: PNG signature, 120x120 dimensions, byte count and SHA-256 all match.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
