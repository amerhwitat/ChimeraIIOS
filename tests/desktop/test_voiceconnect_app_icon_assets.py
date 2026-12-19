"""VoiceConnect app/button icon artwork contract (attached-artifact sheets).

The seven app/button tiles are sliced from two committed sheets by
`tools/assets/slice_voiceconnect_app_icons.py`. Neither sheet carries readable
text (Windows.Media.Ocr returned nothing), so tile ids are grid positions and
the operator's own sheet descriptions are recorded in the sources JSON -
no icon name is ever invented.

This test keeps the shipped files honest:

* the committed sheets still match the hashes recorded in the sources JSON;
* every manifest tile exists, is 120x120 RGBA, non-empty and matches its hash;
* every tile keeps its null label provenance (grid position, not a guess);
* re-running the slicer over the committed sheets reproduces the shipped bytes;
* where the Aurora shell exists, its icon copies are byte-identical and the
  VoiceConnect panel references every wired tile.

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
ASSETS = REPO / "voice" / "assets" / "icons" / "apps"
MANIFEST = ASSETS / "manifest-apps.json"
SOURCES = REPO / "tools" / "assets" / "voiceconnect-apps-icon-sources.json"
TOOL = REPO / "tools" / "assets" / "slice_voiceconnect_app_icons.py"
SOURCE_DIR = REPO / "tools" / "assets" / "reference-sheets"
SHELL_DIR = REPO / "desktop" / "aurora-shell" / "assets"
SHELL_ICONS = SHELL_DIR / "icons" / "voiceconnect"
PANEL_APP = SHELL_DIR / "apps-voiceconnect.js"
PANEL_SHELL = SHELL_DIR / "shell.js"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class VoiceConnectAppIconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not MANIFEST.is_file():
            raise unittest.SkipTest("run tools/assets/slice_voiceconnect_app_icons.py first")
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.sources = json.loads(SOURCES.read_text(encoding="utf-8"))

    def test_manifest_schema_and_counts(self) -> None:
        self.assertEqual(self.manifest["schema"], "CHIMERA-VOICECONNECT-APPICON-MANIFEST-1")
        self.assertEqual(len(self.manifest["icons"]), 7)
        self.assertEqual(len(self.manifest["sources"]), 2)
        self.assertEqual([s["cells"] for s in self.manifest["sources"]], [6, 1])
        self.assertEqual(self.manifest["labels"], {})
        for icon in self.manifest["icons"]:
            self.assertIsNone(icon["label"], f"{icon['png']} must keep null label provenance")
            self.assertTrue(icon["source_sha256"], icon["png"])
            self.assertTrue(icon["detection"], icon["png"])

    def test_ids_are_grid_positions(self) -> None:
        for icon in self.manifest["icons"]:
            if icon["id"] == "vc-app-videocall":
                self.assertEqual((icon["row"], icon["column"]), (1, 1))
                continue
            prefix = "vc-btn"
            self.assertTrue(icon["id"].startswith(prefix + "-r"), icon["id"])
            self.assertEqual(
                icon["id"], f"{prefix}-r{icon['row']}c{icon['column']}",
                "id must encode the measured grid position",
            )

    def test_source_sheets_match_recorded_hashes(self) -> None:
        recorded = {sheet["file"]: sheet for sheet in self.sources["sources"]}
        self.assertEqual(len(recorded), 2)
        for name, sheet in recorded.items():
            path = SOURCE_DIR / name
            self.assertTrue(path.is_file(), f"missing source sheet {name}")
            self.assertEqual(sha256(path), sheet["sha256"], f"source hash drift: {name}")
            with Image.open(path) as image:
                self.assertEqual(image.size, (sheet["width"], sheet["height"]))
            self.assertTrue(sheet["attachment_description"], f"{name} needs its description")
            self.assertIn("no readable label", sheet["ocr"])

    def test_tiles_match_recorded_hashes(self) -> None:
        sources = {sheet["sha256"] for sheet in self.sources["sources"]}
        for icon in self.manifest["icons"]:
            path = ASSETS / icon["png"]
            self.assertTrue(path.is_file(), f"missing tile {icon['png']}")
            self.assertEqual(sha256(path), icon["png_sha256"], f"hash drift for {icon['png']}")
            self.assertIn(icon["source_sha256"], sources, icon["png"])
            self.assertEqual(icon["png_size"], [120, 120], icon["png"])

    def test_tiles_are_square_transparent_120px(self) -> None:
        for icon in self.manifest["icons"]:
            with Image.open(ASSETS / icon["png"]) as image:
                image = image.convert("RGBA")
                self.assertEqual(image.size, (120, 120), icon["png"])
                alpha = image.getchannel("A")
                self.assertTrue(alpha.getextrema()[1] > 0, f"{icon['png']} is fully transparent")
                # the rounded mask must leave transparent corners
                self.assertEqual(alpha.getpixel((0, 0)), 0, f"{icon['png']} corner not feathered")
                self.assertGreater(
                    sum(1 for px in alpha.getdata() if px > 0), 1000,
                    f"{icon['png']} has no visible ink",
                )

    def test_rerunning_slicer_reproduces_tiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "apps"
            result = subprocess.run(
                [sys.executable, str(TOOL),
                 "--sources", str(SOURCES),
                 "--source-dir", str(SOURCE_DIR),
                 "--out", str(out)],
                capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=300,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for icon in self.manifest["icons"]:
                reproduced = out / icon["png"]
                self.assertTrue(reproduced.is_file(), icon["png"])
                self.assertEqual(
                    sha256(reproduced), icon["png_sha256"],
                    f"slicer is not deterministic for {icon['png']}",
                )

    def test_shell_copies_and_panel_wiring(self) -> None:
        if not SHELL_DIR.is_dir():
            self.skipTest("no aurora-shell in this repository")
        self.assertTrue(SHELL_ICONS.is_dir(), "run the slicer and copy tiles to the shell")
        for icon in self.manifest["icons"]:
            copy = SHELL_ICONS / icon["png"]
            self.assertTrue(copy.is_file(), f"missing shell copy {icon['png']}")
            self.assertEqual(sha256(copy), icon["png_sha256"], f"shell copy drift {icon['png']}")
        panel = PANEL_APP.read_text(encoding="utf-8")
        shell = PANEL_SHELL.read_text(encoding="utf-8")
        for icon in self.manifest["icons"]:
            self.assertIn(icon["png"], panel, f"panel does not reference {icon['png']}")
        self.assertIn("function iconImg(", panel)
        self.assertIn("assets/icons/voiceconnect/vc-app-videocall.png", panel)
        self.assertIn("panel.image", shell)
        self.assertIn('image: "assets/icons/voiceconnect/vc-app-videocall.png"', shell)
        css = (SHELL_DIR / "shell.css").read_text(encoding="utf-8")
        self.assertIn(".vc-icon", css)


if __name__ == "__main__":
    unittest.main()
