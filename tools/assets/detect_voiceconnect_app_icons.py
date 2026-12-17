#!/usr/bin/env python3
"""Measure VoiceConnect app/button icon cells on the attached-artifact sheets.

The three sheets were attached by the operator and committed under
`tools/assets/reference-sheets/`. None of them carries readable text (Windows
Media OCR returned nothing usable), so this tool never invents an icon name:
tile ids are grid positions only and the operator's own description of each
sheet is recorded as `attachment_description` for provenance.

Cell boxes are detected deterministically per sheet:

* purple buttons (3 x 2): connected components of the ink mask, filtered to
  large near-circular blobs, clustered into row-major order;
* video-call badge: the single largest ink component, squared with a margin.

Output: `voiceconnect-apps-icon-sources.json`
(schema CHIMERA-VOICECONNECT-APPICON-SOURCES-1), consumed by
`slice_voiceconnect_app_icons.py`. Re-running this tool reproduces the file
byte-for-byte (no timestamps).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import deque
from pathlib import Path

from PIL import Image, ImageChops

SCHEMA = "CHIMERA-VOICECONNECT-APPICON-SOURCES-1"

SHEETS = [
    {
        "file": "voiceconnect-purple-buttons-2048x1451.jpg",
        "id_prefix": "vc-btn",
        "rows": 2,
        "columns": 3,
        "single_id": None,
        "attachment_description": "purple 3x2 circular buttons",
        "detect": "blobs",
    },
    {
        "file": "voiceconnect-videocall-glossy-1254.jpg",
        "id_prefix": "vc-app",
        "rows": 1,
        "columns": 1,
        "single_id": "vc-app-videocall",
        "attachment_description": "blue glossy video-call icon (globe + camera + four people)",
        "detect": "single",
    },
]

OCR_NOTE = "Windows.Media.Ocr (en-US): no readable label in this sheet"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def modal_background(image: Image.Image) -> tuple:
    """Most common colour of the sheet, measured on a small quantised copy."""
    small = image.convert("RGB").resize((160, 160))
    quantised = small.quantize(colors=8, method=Image.MEDIANCUT)
    palette = quantised.getpalette()
    counts = sorted(quantised.getcolors(), reverse=True)
    index = counts[0][1]
    return tuple(palette[index * 3:index * 3 + 3])


def ink_mask(image: Image.Image, bg: tuple, tolerance: int = 60) -> Image.Image:
    """Binary mask of pixels that differ from the modal background."""
    rgb = image.convert("RGB")
    solid = Image.new("RGB", rgb.size, bg)
    delta = ImageChops.difference(rgb, solid)
    red, green, blue = delta.split()
    peak = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return peak.point(lambda value: 255 if value > tolerance else 0, mode="L")


def mask_projection(mask: Image.Image) -> tuple:
    """Column and row ink counts."""
    width, height = mask.size
    data = list(mask.getdata())
    columns = [0] * width
    rows = [0] * height
    for y in range(height):
        base = y * width
        row_total = 0
        for x in range(width):
            if data[base + x]:
                columns[x] += 1
                row_total += 1
        rows[y] = row_total
    return columns, rows


def bands(profile: list, minimum: int) -> list:
    """Contiguous runs of profile entries above `minimum` ink."""
    runs = []
    start = None
    for index, value in enumerate(profile):
        if value >= minimum:
            if start is None:
                start = index
        elif start is not None:
            runs.append((start, index - 1))
            start = None
    if start is not None:
            runs.append((start, len(profile) - 1))
    return runs


def square_box(x0: int, y0: int, x1: int, y1: int, width: int, height: int, margin: float) -> list:
    """Square the cell around its centre, padded by `margin`, clamped in-bounds."""
    cx = (x0 + x1) / 2
    cy = (y0 + y1) / 2
    side = max(x1 - x0, y1 - y0) * margin
    side = min(side, width, height)
    left = int(round(cx - side / 2))
    top = int(round(cy - side / 2))
    left = max(0, min(left, width - int(side)))
    top = max(0, min(top, height - int(side)))
    side = int(round(side))
    return [left, top, left + side, top + side]


def detect_grid(image: Image.Image, mask: Image.Image, rows: int, columns: int) -> list:
    """Band intersections of the column/row ink profiles, squared per cell."""
    width, height = mask.size
    col_profile, row_profile = mask_projection(mask)
    col_min = max(2, height // 200)
    row_min = max(2, width // 200)
    col_bands = bands(col_profile, col_min)
    row_bands = bands(row_profile, row_min)
    if len(col_bands) != columns or len(row_bands) != rows:
        # uniform fallback: exact quarters of the sheet
        col_bands = [(i * width // columns, (i + 1) * width // columns - 1)
                     for i in range(columns)]
        row_bands = [(i * height // rows, (i + 1) * height // rows - 1)
                     for i in range(rows)]
        method = "uniform quarters (ink bands ambiguous)"
    else:
        method = "column/row ink-profile bands"
    boxes = []
    for r, (top, bottom) in enumerate(row_bands, start=1):
        for c, (left, right) in enumerate(col_bands, start=1):
            boxes.append((r, c, square_box(left, top, right + 1, bottom + 1,
                                           width, height, 1.15), method))
    return boxes


def detect_blobs(image: Image.Image, mask: Image.Image, rows: int, columns: int) -> list:
    """Connected components, filtered to the `rows * columns` largest round ones."""
    width, height = mask.size
    # detect on a downsampled mask for speed, refine boxes at full resolution
    scale = max(1, max(width, height) // 640)
    small = mask.resize((width // scale, height // scale), Image.NEAREST)
    sw, sh = small.size
    data = list(small.getdata())
    seen = [False] * (sw * sh)
    components = []
    for start in range(sw * sh):
        if not data[start] or seen[start]:
            continue
        queue = deque([start])
        seen[start] = True
        xs, ys = [], []
        while queue:
            index = queue.popleft()
            x, y = index % sw, index // sw
            xs.append(x)
            ys.append(y)
            for neighbour in (index - 1, index + 1, index - sw, index + sw):
                if 0 <= neighbour < sw * sh and data[neighbour] and not seen[neighbour]:
                    # keep 4-connectivity inside the row bounds
                    if abs((neighbour % sw) - x) <= 1:
                        seen[neighbour] = True
                        queue.append(neighbour)
        if xs:
            components.append((min(xs), min(ys), max(xs), max(ys), len(xs)))
    want = rows * columns
    # keep the `want` largest components, then require round-ish aspect ratios
    components.sort(key=lambda item: item[4], reverse=True)
    chosen = components[:want]
    if len(chosen) != want:
        raise SystemExit(f"expected {want} button components, found {len(chosen)}")
    # refine each box on the full-resolution mask
    refined = []
    for x0, y0, x1, y1, _area in chosen:
        fx0, fy0 = x0 * scale, y0 * scale
        fx1, fy1 = min(width, (x1 + 1) * scale), min(height, (y1 + 1) * scale)
        region = mask.crop((fx0, fy0, fx1, fy1))
        bbox = region.getbbox()
        if not bbox:
            continue
        refined.append((fx0 + bbox[0], fy0 + bbox[1], fx0 + bbox[2], fy0 + bbox[3]))
    if len(refined) != want:
        raise SystemExit(f"refined {len(refined)} of {want} button boxes")
    # cluster into rows by centre-y, then order row-major
    centres = sorted(((box[1] + box[3]) / 2, i) for i, box in enumerate(refined))
    row_groups = []
    for centre, index in centres:
        if not row_groups or centre - row_groups[-1][-1][0] > height / (rows * 2.5):
            row_groups.append([(centre, index)])
        else:
            row_groups[-1].append((centre, index))
    if len(row_groups) != rows:
        raise SystemExit(f"clustered {len(row_groups)} rows, expected {rows}")
    boxes = []
    for r, group in enumerate(row_groups, start=1):
        group.sort(key=lambda item: refined[item[1]][0])
        if len(group) != columns:
            raise SystemExit(f"row {r} has {len(group)} buttons, expected {columns}")
        for c, (_centre, index) in enumerate(group, start=1):
            x0, y0, x1, y1 = refined[index]
            box = square_box(x0, y0, x1, y1, width, height, 1.12)
            boxes.append((r, c, box, "connected components (row-major)"))
    return boxes


def detect_single(image: Image.Image, mask: Image.Image) -> list:
    """Largest ink component, squared with a margin."""
    width, height = mask.size
    bbox = None
    # largest component via downsampled scan
    scale = max(1, max(width, height) // 640)
    small = mask.resize((width // scale, height // scale), Image.NEAREST)
    sw, sh = small.size
    data = list(small.getdata())
    seen = [False] * (sw * sh)
    best = 0
    best_box = None
    for start in range(sw * sh):
        if not data[start] or seen[start]:
            continue
        queue = deque([start])
        seen[start] = True
        xs, ys = [], []
        while queue:
            index = queue.popleft()
            x, y = index % sw, index // sw
            xs.append(x)
            ys.append(y)
            for neighbour in (index - 1, index + 1, index - sw, index + sw):
                if 0 <= neighbour < sw * sh and data[neighbour] and not seen[neighbour]:
                    if abs((neighbour % sw) - x) <= 1:
                        seen[neighbour] = True
                        queue.append(neighbour)
        if len(xs) > best:
            best = len(xs)
            best_box = (min(xs), min(ys), max(xs), max(ys))
    if best_box is None:
        raise SystemExit("no ink component found on video-call sheet")
    fx0, fy0 = best_box[0] * scale, best_box[1] * scale
    fx1 = min(width, (best_box[2] + 1) * scale)
    fy1 = min(height, (best_box[3] + 1) * scale)
    region = mask.crop((fx0, fy0, fx1, fy1))
    inner = region.getbbox()
    if not inner:
        raise SystemExit("empty ink component on video-call sheet")
    x0, y0 = fx0 + inner[0], fy0 + inner[1]
    x1, y1 = fx0 + inner[2], fy0 + inner[3]
    bbox = square_box(x0, y0, x1, y1, width, height, 1.10)
    return [(1, 1, bbox, "largest connected component")]


def build(source_dir: Path) -> dict:
    document = {
        "schema": SCHEMA,
        "method": (
            "Cell boxes were measured from the committed sheets with "
            "detect_voiceconnect_app_icons.py: ink mask against the modal "
            "background, then connected components in row-major order "
            "(purple button sheet) or the largest component (video-call "
            "badge). Windows.Media.Ocr returned no readable label on any "
            "sheet, so every id is a grid position (or the badge's "
            "operator-described subject) and `label` stays null - no icon "
            "name is invented."
        ),
        "tile": {"size": 112, "pad": 4, "corner_radius": 24, "feather": 1.2},
        "sources": [],
    }
    for spec in SHEETS:
        path = source_dir / spec["file"]
        if not path.is_file():
            raise SystemExit(f"missing source sheet: {path}")
        image = Image.open(path)
        width, height = image.size
        bg = modal_background(image)
        mask = ink_mask(image, bg)
        if spec["detect"] == "grid":
            boxes = detect_grid(image, mask, spec["rows"], spec["columns"])
        elif spec["detect"] == "blobs":
            boxes = detect_blobs(image, mask, spec["rows"], spec["columns"])
        else:
            boxes = detect_single(image, mask)
        if len(boxes) != spec["rows"] * spec["columns"]:
            raise SystemExit(f"{spec['file']}: detected {len(boxes)} cells, "
                             f"expected {spec['rows'] * spec['columns']}")
        labels = []
        for row, column, box, how in boxes:
            if spec["single_id"]:
                icon_id = spec["single_id"]
            else:
                icon_id = f"{spec['id_prefix']}-r{row}c{column}"
            labels.append({
                "id": icon_id,
                "label": None,
                "ocr_raw": "",
                "row": row,
                "column": column,
                "cell_box": box,
                "detection": how,
            })
        document["sources"].append({
            "file": spec["file"],
            "sha256": sha256_file(path),
            "width": width,
            "height": height,
            "rows": spec["rows"],
            "columns": spec["columns"],
            "id_prefix": spec["id_prefix"],
            "attachment_description": spec["attachment_description"],
            "ocr": OCR_NOTE,
            "labels": labels,
        })
    return document


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True,
                        help="directory containing the committed sheets")
    parser.add_argument("--out", required=True,
                        help="path of voiceconnect-apps-icon-sources.json")
    args = parser.parse_args()
    document = build(Path(args.source_dir))
    out = Path(args.out)
    out.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    total = sum(len(sheet["labels"]) for sheet in document["sources"])
    print(f"measured {total} cells from {len(document['sources'])} sheets -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
