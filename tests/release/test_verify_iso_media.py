from __future__ import annotations
import importlib.util, struct, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("verify_iso_media", ROOT / "tools/verify-iso-media.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

class VerifyIsoMediaTests(unittest.TestCase):
    def test_generates_hash_manifest_for_video_and_twelve_svga_frames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "init-frames").mkdir()
            (root / "Init.mp4").write_bytes(bytes.fromhex("000000186674797069736f6d") + b"x" * 1024)
            for i in range(1, 13):
                header = bytes([137]) + b"PNG" + bytes([13, 10, 26, 10]) + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 800, 600)
                (root / "init-frames" / f"frame-{i:02d}.png").write_bytes(header + b"x" * 256)
            manifest = MODULE.verify(root, 12)
            self.assertEqual(len(manifest["frames"]), 12)
            self.assertEqual(manifest["frames"][0]["width"], 800)
            self.assertTrue((root / "media-sha256.json").is_file())

    def test_rejects_missing_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "init-frames").mkdir()
            (root / "Init.mp4").write_bytes(b"\\x00\\x00\\x00\\x18ftypisom" + b"x" * 1024)
            with self.assertRaises(ValueError):
                MODULE.verify(root, 12)

if __name__ == "__main__":
    unittest.main()
