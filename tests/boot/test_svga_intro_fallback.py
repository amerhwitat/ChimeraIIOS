from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class SvgaIntroFallbackTests(unittest.TestCase):
    def test_video_conversion_generates_twelve_padded_svga_frames(self):
        script = (ROOT / "tools/generate-aurora-media.sh").read_text(encoding="utf-8")
        self.assertIn("tpad=stop_mode=clone:stop_duration=12", script)
        self.assertIn("fps=1,scale=800:600", script)
        self.assertIn("-frames:v 12", script)
        self.assertIn("frame-%02d.png", script)
        self.assertIn("for frame in 01 02 03 04 05 06 07 08 09 10 11 12", script)

    def test_iso_stages_every_frame_and_grub_uses_svga_first(self):
        build = (ROOT / "boot/iso/build-iso.sh").read_text(encoding="utf-8")
        grub = (ROOT / "boot/iso/grub.cfg").read_text(encoding="utf-8")
        self.assertIn('mkdir -p "$VISUAL_OUT/init-frames"', build)
        self.assertIn('"$VISUAL_OUT/init-frames/frame-$frame.png"', build)
        self.assertIn("set gfxmode=1920x1080,1600x900,1440x900,1280x1024,1024x768,800x600,auto", grub)
        self.assertIn("/boot/visual/init-frames/frame-$f.png", grub)


    def test_desktop_shell_uses_staged_svga_frames_when_video_playback_fails(self):
        shell = (ROOT / "desktop/aurora-shell/assets/shell.js").read_text(encoding="utf-8")
        self.assertIn("INIT_FRAME_BASES", shell)
        self.assertIn("playFrameFallback", shell)
        self.assertIn("init-frames/", shell)
        self.assertIn('String(i + 1).padStart(2, "0")', shell)
        self.assertIn("startFrameFallback", shell)
        self.assertIn("video.hidden = true", shell)

if __name__ == "__main__":
    unittest.main()
