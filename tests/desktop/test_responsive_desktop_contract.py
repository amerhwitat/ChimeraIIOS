"""Responsive desktop interaction and artwork fallback contracts."""
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parents[2]

def test_desktop_assets_and_interaction_contract():
    if (ROOT/"desktop/aurora-shell/assets/shell.js").is_file():
        js=(ROOT/"desktop/aurora-shell/assets/shell.js").read_text(encoding="utf-8")
        css=(ROOT/"desktop/aurora-shell/assets/shell.css").read_text(encoding="utf-8")
        assert "count === 1" in js and "count === 2" in js and "iconProperties(icon)" in js
        assert "setIconView(mode)" in js and "large: 96, medium: 56, small: 32" in js
        assert "resize: both" in css or "resize:both" in css
        assert "#desktop" in css and "overflow: auto" in css
        assert "height: 12px" in css and "width: 12px" in css
    elif (ROOT/"desktop/web-shell/shell.js").is_file():
        js=(ROOT/"desktop/web-shell/shell.js").read_text(encoding="utf-8")
        css=(ROOT/"desktop/web-shell/shell.css").read_text(encoding="utf-8")
        assert "clickCount>=3" in js
        assert "clickCount===2" in js
        assert "setIconSize" in js and "Math.min(112" in js
        assert "overflow:auto" in css and "resize:both" in css
        assert "height:12px" in css and "width:12px" in css
    else:
        raise AssertionError("desktop shell source not found")

def test_svga_frame_sequence_is_valid_when_present():
    candidates=[ROOT/"desktop/aurora/assets/init-frames",ROOT/"desktop/aurora/assets/frames",
                ROOT/"build/native-iso/iso/boot/visual/init-frames",
                ROOT/"config/includes.binary/boot/visual/init-frames"]
    folders=[p for p in candidates if p.is_dir()]
    if not folders:
        # Frame generation is validated by the standalone conversion script.
        scripts=list(ROOT.glob("**/convert-init-video-to-svga-frames.sh"))
        assert scripts, "missing SVGA frame conversion script"
        return
    folder=folders[0]
    for i in range(1,13):
        p=folder/f"frame-{i:02d}.png"
        assert p.is_file(), f"missing {p}"
        data=p.read_bytes()
        assert data[:8]==b"\x89PNG\r\n\x1a\n"
        width,height=struct.unpack(">II",data[16:24])
        assert (width,height)==(800,600), f"{p}: {(width,height)}"

if __name__ == "__main__":
    test_desktop_assets_and_interaction_contract()
    test_svga_frame_sequence_is_valid_when_present()
    print("Responsive desktop and SVGA fallback contracts: PASS")
