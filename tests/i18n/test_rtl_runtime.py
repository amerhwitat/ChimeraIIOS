import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def runtime_path():
    candidates = [
        ROOT / "desktop/aurora-shell/assets/i18n.js",
        ROOT / "desktop/web-shell/i18n.js",
    ]
    return next((p for p in candidates if p.is_file()), None)

def test_locale_catalogs_are_valid_and_key_aligned():
    en = json.loads((ROOT / "config/locales/en.json").read_text(encoding="utf-8"))
    ar = json.loads((ROOT / "config/locales/ar.json").read_text(encoding="utf-8"))
    assert en and ar
    assert en.keys() == ar.keys()
    assert any("\u0600" <= ch <= "\u06ff" for value in ar.values() for ch in value)

def test_desktop_runtime_sets_direction_and_isolates_technical_text():
    path = runtime_path()
    assert path is not None, "desktop localization runtime is missing"
    source = path.read_text(encoding="utf-8")
    assert "rtl" in source and "ltr" in source
    assert "unicode-bidi:isolate" in source
    assert "MutationObserver" in source
    assert "languagechange" in source or "setLanguage" in source or "function apply" in source

def test_font_catalog_is_redistributable_and_includes_arabic():
    data = json.loads((ROOT / "config/fonts/font-catalog.json").read_text(encoding="utf-8"))
    families = {item["family"]: item for item in data["families"]}
    assert "Noto Sans Arabic" in families
    assert "Noto Naskh Arabic" in families
    assert "Amiri" in families
    assert all(item.get("license") for item in data["families"])
