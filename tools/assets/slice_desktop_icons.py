#!/usr/bin/env python3
"""Slice desktop icon tiles from the reference showcase sheets.

Labels and grid boxes come from `desktop-icon-sources.json`, which records the
source image SHA-256 and the OCR result used to find each label. This tool never
invents an icon name: the filename is derived from the label that was read, and
the manifest keeps the source hash, box and output hash.

The crop geometry is fixed by the sheet layout: a 112 px tile sits 12 px above
its label. Corners are rounded and feathered so the tile can be placed on any
wallpaper without a baked-in background rectangle.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

SCHEMA = "CHIMERA-DESKTOP-ICON-MANIFEST-1"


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
    pad = 4
    top = int(entry["label_top"]) - int(tile["top_offset"])
    left = int(entry["center_x"]) - size // 2
    box = (left - pad, top - pad, left + size + pad, top + size + pad)
    canvas = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    region = source.crop(box)
    # Pad with transparent pixels when a tile touches the sheet edge.
    if region.size != canvas.size:
        padded = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        offset = (max(0, -(box[0])), max(0, -(box[1])))
        padded.paste(region, offset)
        region = padded
    canvas.paste(region, (0, 0))
    mask = Image.new("L", canvas.size, 0)
    inner = rounded_mask(size, int(tile["corner_radius"]), float(tile["feather"]))
    mask.paste(inner, (pad, pad))
    canvas.putalpha(mask)
    return canvas


def build(sources_path: Path, source_dir: Path, out_dir: Path, map_path: Path | None) -> dict:
    data = json.loads(sources_path.read_text(encoding="utf-8"))
    tile = data["tile"]
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": SCHEMA,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "tile": tile,
        "sources": [],
        "icons": [],
        "roles": {},
        "labels": {},
    }
    for sheet in data["sources"]:
        path = source_dir / sheet["file"]
        actual = sha256_file(path)
        if actual != sheet["sha256"]:
            raise SystemExit(f"source hash mismatch for {path}: {actual} != {sheet['sha256']}")
        source = Image.open(path).convert("RGBA")
        if source.size != (sheet["width"], sheet["height"]):
            raise SystemExit(f"unexpected size for {path}: {source.size}")
        manifest["sources"].append({
            "file": sheet["file"],
            "sha256": sheet["sha256"],
            "width": sheet["width"],
            "height": sheet["height"],
            "labels": len(sheet["labels"]),
        })
        for entry in sheet["labels"]:
            icon = slice_icon(source, entry, tile)
            name = entry["id"] + ".png"
            target = out_dir / name
            icon.save(target, format="PNG", optimize=True)
            record = {
                "id": entry["id"],
                "label": entry["label"],
                "row": entry["row"],
                "column": entry["column"],
                "source_sha256": sheet["sha256"],
                "source_file": sheet["file"],
                "label_box": entry["label_box"],
                "center_x": entry["center_x"],
                "png": name,
                "png_sha256": sha256_file(target),
                "png_bytes": target.stat().st_size,
                "png_size": list(icon.size),
            }
            manifest["icons"].append(record)
            manifest["labels"][entry["label"]] = name
    if map_path:
        roles = json.loads(map_path.read_text(encoding="utf-8"))
        by_id = {icon["id"]: icon for icon in manifest["icons"]}
        resolved = {"apps": {}, "profiles": {}}
        for section in ("apps", "profiles"):
            for role, spec in roles.get(section, {}).items():
                if isinstance(spec, dict):
                    # external tile shipped outside this manifest's sheets
                    # (e.g. the VoiceConnect badge sliced by
                    # slice_voiceconnect_app_icons.py); path is relative to
                    # the output directory.
                    png = spec.get("external")
                    label = (spec.get("label") or "").strip()
                    if not png or not label:
                        raise SystemExit(f"role {role} external entry needs 'external' and 'label'")
                    if not (out_dir / png).is_file():
                        raise SystemExit(f"role {role} references missing tile {png}")
                    resolved[section][role] = {"png": png, "label": label}
                    continue
                icon_id = spec
                if icon_id not in by_id:
                    raise SystemExit(f"role {role} references unknown icon id {icon_id}")
                resolved[section][role] = {"png": by_id[icon_id]["png"], "label": by_id[icon_id]["label"]}
        manifest["roles"] = resolved
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, help="desktop-icon-sources.json")
    parser.add_argument("--source-dir", required=True, help="directory containing the reference PNGs")
    parser.add_argument("--out", required=True, help="output directory for sliced PNGs and manifest.json")
    parser.add_argument("--map", help="optional role map (apps/profiles -> icon id)")
    args = parser.parse_args()
    manifest = build(Path(args.sources), Path(args.source_dir), Path(args.out), Path(args.map) if args.map else None)
    print(f"sliced {len(manifest['icons'])} icons from {len(manifest['sources'])} sheets into {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
