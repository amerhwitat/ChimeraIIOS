from pathlib import Path
import unittest

ROOT = Path(__file__).parents[2]

class InitVideoFallbackTests(unittest.TestCase):
    def test_video_generator_extracts_twelve_svga_frames(self):
        script = (ROOT / "tools/generate-aurora-media.sh").read_text(encoding="utf-8")
        self.assertIn('scale=800:600', script)
        self.assertIn('-frames:v 12', script)
        self.assertIn('frame-%02d.png', script)

    def test_iso_stages_frames_at_grub_visible_path(self):
        script = (ROOT / "boot/iso/build-iso.sh").read_text(encoding="utf-8")
        self.assertIn('init-frames', script)
        self.assertIn('for frame in 01 02 03 04 05 06 07 08 09 10 11 12', script)
        self.assertIn('frame-$frame.png', script)

    def test_grub_references_same_sequence_and_svga_target(self):
        grub = (ROOT / "boot/iso/grub.cfg").read_text(encoding="utf-8")
        self.assertIn('set gfxmode=800x600', grub)
        self.assertIn('/boot/visual/init-frames/frame-$f.png', grub)

if __name__ == "__main__":
    unittest.main()
