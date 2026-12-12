from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_init_mp4_falls_back_to_the_twelve_svga_frames():
    shell = (ROOT / "desktop/aurora-shell/assets/shell.js").read_text(encoding="utf-8")
    styles = (ROOT / "desktop/aurora-shell/assets/shell.css").read_text(encoding="utf-8")
    generator = (ROOT / "tools/generate-aurora-media.sh").read_text(encoding="utf-8")
    iso_builder = (ROOT / "boot/iso/build-iso.sh").read_text(encoding="utf-8")

    assert 'video.canPlayType("video/mp4")' in shell
    assert 'init-frames/frame-' in shell
    assert 'padStart(2, "0")' in shell
    assert 'frame > 12' in shell
    assert '.init-sequence-frames' in styles
    assert '-frames:v 12' in generator
    assert 'mkdir -p "$VISUAL_OUT/init-frames"' in iso_builder
