import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_utf8_locale_profile_preserves_user_locale_and_sets_utf8_defaults():
    text = (ROOT / "rootfs/etc/profile.d/chimera-utf8-profile.sh").read_text(encoding="utf-8")
    assert "C.UTF-8" in text
    assert "CHIMERA_UI_DIRECTION" in text
    assert "export LANG LC_CTYPE" in text


def test_arabic_command_aliases_are_opt_in_and_non_destructive_by_default():
    text = (ROOT / "rootfs/etc/profile.d/chimera-arabic-commands.sh").read_text(encoding="utf-8")
    assert "CHIMERA_ARABIC_COMMANDS:-0" in text
    assert "alias 'حذف=rm -i'" in text
    assert "alias 'نسخ=cp -i'" in text


def test_free_arabic_font_catalog_has_license_and_upstream_metadata():
    data = json.loads((ROOT / "config/fonts/free-fonts.json").read_text(encoding="utf-8"))
    assert data["schema"] == "CHIMERA-FREE-FONTS-1"
    assert all(x["license"] == "SIL Open Font License 1.1" for x in data["fonts"])
    assert {"Noto Sans Arabic", "Noto Naskh Arabic", "Amiri", "Scheherazade New"} <= {x["family"] for x in data["fonts"]}
    assert all(x.get("package") for x in data["fonts"])
    packages = json.loads((ROOT / "config/aurora/font-packages.json").read_text(encoding="utf-8"))
    families = {item["id"]: item for item in packages["families"]}
    assert "fonts-hosny-amiri" in families["amiri"]["packages"]
    assert "fonts-sil-scheherazade" in families["scheherazade-new"]["packages"]


def test_arabic_alias_registry_is_utf8_and_explicitly_opt_in():
    data = json.loads((ROOT / "config/i18n/arabic-command-aliases.json").read_text(encoding="utf-8"))
    assert data["encoding"] == "UTF-8"
    assert data["opt_in"] == "CHIMERA_ARABIC_COMMANDS=1"
    assert any(x["name"] == "حذف" for x in data["aliases"])

def test_live_image_builder_keeps_noto_fonts_for_arabic_rendering():
    builder = (ROOT / "live-image/build.sh").read_text(encoding="utf-8")
    assert "fonts-noto-core" in builder
    for package in ("fonts-noto-ui-core", "fonts-noto-ui-extra", "fonts-hosny-amiri", "fonts-sil-scheherazade", "fonts-freefont-otf", "fonts-unifont", "fonts-noto-color-emoji"):
        assert package in builder
    assert "Keep Noto fonts" in builder
    assert 'rm -rf "$WORK"/usr/share/fonts/truetype/noto' not in builder

def test_chimera_live_image_stages_arabic_profiles_launchers_and_font_catalog():
    builder = (ROOT / "live-image/build.sh").read_text(encoding="utf-8")
    for required in (
        "chimera-utf8-profile.sh",
        "chimera-arabic-commands.sh",
        "config/fonts/free-fonts.json",
        "config/aurora/font-packages.json",
        "config/i18n/arabic-command-aliases.json",
        "tools/i18n/build_arabic_commands.py",
        'test -x "$WORK/usr/bin/عرض"',
        'test -d "$WORK/usr/share/fonts/truetype/noto"',
    ):
        assert required in builder



def test_full_arabic_command_map_generates_executable_utf8_launchers():
    mapping = json.loads((ROOT / "system/commands/chimera-arabic.json").read_text(encoding="utf-8"))
    assert len(mapping["aliases"]) >= 150
    generator = ROOT / "tools/i18n/build_arabic_commands.py"
    with tempfile.TemporaryDirectory() as temp:
        result = subprocess.run(
            [sys.executable, str(generator), "--destdir", temp],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )
        assert "generated" in result.stdout
        bindir = Path(temp) / "usr/bin"
        for alias in ("عرض", "حذف", "مترجم_C", "مترجم_C++", "غيّر_الصلاحيات"):
            launcher = bindir / alias
            assert launcher.is_file()
            assert launcher.stat().st_mode & 0o111
            launcher.read_text(encoding="utf-8")
        assert 'command -v' in (bindir / "مترجم_C").read_text(encoding="utf-8")


def test_live_image_stages_full_arabic_command_map():
    builder = (ROOT / "live-image/build.sh").read_text(encoding="utf-8")
    assert 'system/commands/chimera-arabic.json' in builder
