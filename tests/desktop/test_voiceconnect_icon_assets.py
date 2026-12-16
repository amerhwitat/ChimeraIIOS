"""VoiceConnect call-control icon artwork contract.

The 24 call-control tiles are sliced from a committed reference sheet by
`tools/assets/slice_voiceconnect_icons.py`. Labels were read with Windows OCR;
the source sheet SHA-256, each 128x128 cell box and the exact OCR string are
recorded so no icon name is ever invented.

This test keeps the shipped files honest:

* the committed source sheet still matches the hash recorded in the sources JSON;
* every manifest tile exists, is 120x120 RGBA, non-empty and matches its hash;
* every tile carries a label and the raw OCR reading it was derived from;
* re-running the slicer over the committed sheet reproduces the shipped bytes.

Runs under `python -m unittest discover -s tests/desktop`. Pillow is required.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "voice" / "assets" / "icons"
MANIFEST = ASSETS / "manifest.json"
TOOL = REPO / "tools" / "assets" / "slice_voiceconnect_icons.py"
SOURCES = REPO / "tools" / "assets" / "voiceconnect-icon-sources.json"
SOURCE_DIR = REPO / "tools" / "assets" / "reference-sheets"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VoiceConnectIconAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not MANIFEST.is_file():
            raise unittest.SkipTest("run tools/assets/slice_voiceconnect_icons.py first")
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.sources = json.loads(SOURCES.read_text(encoding="utf-8"))

    def test_manifest_schema_and_counts(self) -> None:
        self.assertEqual(self.manifest["schema"], "CHIMERA-VOICECONNECT-ICON-MANIFEST-1")
        self.assertEqual(len(self.manifest["icons"]), 24)
        self.assertEqual(len(self.manifest["sources"]), 1)
        self.assertEqual(self.manifest["sources"][0]["labels"], 24)

    def test_source_sheet_matches_recorded_hash(self) -> None:
        sheet = self.sources["sources"][0]
        path = SOURCE_DIR / sheet["file"]
        self.assertTrue(path.is_file(), f"missing reference sheet {sheet['file']}")
        self.assertEqual(sha256(path), sheet["sha256"], "reference sheet hash drift")
        with Image.open(path) as image:
            self.assertEqual(image.size, (sheet["width"], sheet["height"]))

    def test_tiles_match_recorded_hashes(self) -> None:
        for icon in self.manifest["icons"]:
            path = ASSETS / icon["png"]
            self.assertTrue(path.is_file(), f"missing tile {icon['png']}")
            self.assertEqual(sha256(path), icon["png_sha256"], f"hash drift for {icon['png']}")
            self.assertTrue(icon["label"].strip(), f"{icon['png']} has no label provenance")
            self.assertTrue(icon["ocr_raw"].strip(), f"{icon['png']} has no OCR provenance")
            self.assertTrue(icon["source_sha256"], f"{icon['png']} has no source hash")
            self.assertEqual(icon["source_sha256"], self.sources["sources"][0]["sha256"])

    def test_tiles_are_square_transparent_120px(self) -> None:
        for icon in self.manifest["icons"]:
            with Image.open(ASSETS / icon["png"]) as image:
                image = image.convert("RGBA")
                self.assertEqual(image.size, (120, 120), icon["png"])
                self.assertEqual(image.width, image.height, icon["png"])
                coverage = (
                    sum(
                        value * count
                        for value, count in enumerate(image.getchannel("A").histogram())
                    )
                    / 255
                )
                self.assertGreater(coverage, 4000, f"{icon['png']} is nearly empty")
                self.assertIsNotNone(image.getbbox(), f"{icon['png']} is fully transparent")

    def test_labels_cover_the_sheet_grid(self) -> None:
        """Each of the 6x4 cells contributes exactly one uniquely named tile."""
        cells = {(icon["row"], icon["column"]) for icon in self.manifest["icons"]}
        self.assertEqual(len(cells), 24)
        self.assertEqual(
            {icon["row"] for icon in self.manifest["icons"]}, {1, 2, 3, 4}
        )
        self.assertEqual(
            {icon["column"] for icon in self.manifest["icons"]}, {1, 2, 3, 4, 5, 6}
        )
        ids = [icon["id"] for icon in self.manifest["icons"]]
        self.assertEqual(len(ids), len(set(ids)), "duplicate tile id")

    @unittest.skipUnless(shutil.which(sys.executable), "python not runnable")
    def test_slicer_reproduces_shipped_bytes(self) -> None:
        """Re-slicing the committed sheet must yield the committed tiles."""
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [
                    sys.executable,
                    str(TOOL),
                    "--sources",
                    str(SOURCES),
                    "--source-dir",
                    str(SOURCE_DIR),
                    "--out",
                    tmp,
                ],
                check=True,
                capture_output=True,
            )
            generated = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            shipped = {icon["png"]: icon["png_sha256"] for icon in self.manifest["icons"]}
            rebuilt = {icon["png"]: icon["png_sha256"] for icon in generated["icons"]}
            self.assertEqual(shipped, rebuilt, "committed tiles are not reproducible")


if __name__ == "__main__":
    unittest.main()
