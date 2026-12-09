from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SvgaIntroFallbackTests(unittest.TestCase):
    def test_video_conversion_generates_twelve_padded_svga_frames(self):
        script = (ROOT / "tools/generate-aurora-media.sh").read_text(encoding="utf-8")
        self.assertIn("tpad=stop_mode=clone:stop_duration=12", script)
        self.assertIn("fps=1,scale=800:600", script)
        self.assertIn("-frames:v 12", script)
        self.assertIn('frame-%02d.png', script)
        for frame in range(1, 13):
            self.assertIn(f'frame="{frame:02d}"', script)

    def test_iso_stages_every_frame_and_grub_uses_svga_first(self):
        build = (ROOT / "boot/iso/build-iso.sh").read_text(encoding="utf-8")
        grub = (ROOT / "boot/iso/grub.cfg").read_text(encoding="utf-8")
        self.assertIn('mkdir -p "$VISUAL_OUT/init-frames"', build)
        self.assertIn('"$VISUAL_OUT/init-frames/frame-$frame.png"', build)
        self.assertIn("set gfxmode=800x600,", grub)
        self.assertIn("/boot/visual/init-frames/frame-$f.png", grub)


if __name__ == "__main__":
    unittest.main()
