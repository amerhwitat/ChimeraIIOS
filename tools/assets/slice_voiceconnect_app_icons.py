#!/usr/bin/env python3
"""Slice VoiceConnect app/button tiles from the attached-artifact sheets.

Labels and cell boxes come from `voiceconnect-apps-icon-sources.json`, which
records the source image SHA-256, the operator's description of each sheet and
the measured cell box. None of the sheets carries readable text (Windows OCR
returned nothing), so this tool never invents an icon name: ids are grid
positions, `label` stays null and the manifest keeps the source hash, cell
box and output hash for provenance.

Each tile is the cell crop resized to 112 px, rounded and feathered so it can
be placed on any wallpaper or panel without a baked-in background rectangle.
Output is a 120 x 120 RGBA PNG (112 + 4 px pad on each side) plus
`manifest-apps.json` (schema CHIMERA-VOICECONNECT-APPICON-MANIFEST-1).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SCHEMA = "CHIMERA-VOICECONNECT-APPICON-MANIFEST-1"
MANIFEST_NAME = "manifest-apps.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rounded_mask(size: int, radius: int, feather: float) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    if feather > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(feather))
    return mask


def slice_icon(source: Image.Image, entry: dict, tile: dict) -> Image.Image:
    size = int(tile["size"])
    pad = int(tile.get("pad", 4))
    left, top, right, bottom = (int(value) for value in entry["cell_box"])
    region = source.crop((left, top, right, bottom)).convert("RGBA")
    resample = getattr(Image, "Resampling", Image).LANCZOS
    region = region.resize((size, size), resample)

    canvas = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    canvas.paste(region, (pad, pad))

    mask = Image.new("L", canvas.size, 0)
    mask.paste(
        rounded_mask(size, int(tile["corner_radius"]), float(tile["feather"])),
        (pad, pad),
    )
    canvas.putalpha(mask)
    return canvas


def build(sources_path: Path, source_dir: Path, out_dir: Path) -> dict:
    data = json.loads(sources_path.read_text(encoding="utf-8"))
    if data.get("schema") != "CHIMERA-VOICECONNECT-APPICON-SOURCES-1":
        raise SystemExit(f"unexpected sources schema: {data.get('schema')}")
    tile = data["tile"]
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z"),
        "tile": tile,
        "sources": [],
        "icons": [],
        "labels": {},
        "labels_note": (
            "Source sheets carry no readable text; ids are grid positions "
            "only and `label` is null for every tile."
        ),
    }

    for sheet in data["sources"]:
        path = source_dir / sheet["file"]
        if not path.is_file():
            raise SystemExit(f"missing source sheet: {path}")
        actual = sha256_file(path)
        if actual != sheet["sha256"]:
            raise SystemExit(f"source hash mismatch for {path}: {actual} != {sheet['sha256']}")
        source = Image.open(path).convert("RGBA")
        if source.size != (sheet["width"], sheet["height"]):
            raise SystemExit(f"unexpected size for {path}: {source.size}")

        manifest["sources"].append(
            {
                "file": sheet["file"],
                "sha256": sheet["sha256"],
                "width": sheet["width"],
                "height": sheet["height"],
                "cells": len(sheet["labels"]),
                "labels": None,
                "ocr": sheet.get("ocr", ""),
                "attachment_description": sheet.get("attachment_description", ""),
            }
        )

        for entry in sheet["labels"]:
            icon = slice_icon(source, entry, tile)
            name = entry["id"] + ".png"
            target = out_dir / name
            icon.save(target, format="PNG", optimize=True)

            record = {
                "id": entry["id"],
                "label": entry.get("label"),
                "ocr_raw": entry.get("ocr_raw", ""),
                "row": entry["row"],
                "column": entry["column"],
                "source_sha256": sheet["sha256"],
                "source_file": sheet["file"],
                "cell_box": entry["cell_box"],
                "detection": entry.get("detection", ""),
                "png": name,
                "png_sha256": sha256_file(target),
                "png_bytes": target.stat().st_size,
                "png_size": list(icon.size),
            }
            manifest["icons"].append(record)

    (out_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, help="voiceconnect-apps-icon-sources.json")
    parser.add_argument("--source-dir", required=True, help="directory containing the sheets")
    parser.add_argument("--out", required=True,
                        help="output directory for tiles and manifest-apps.json")
    args = parser.parse_args()

    manifest = build(Path(args.sources), Path(args.source_dir), Path(args.out))
    print(
        f"sliced {len(manifest['icons'])} app/button icons from "
        f"{len(manifest['sources'])} sheet(s) into {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
