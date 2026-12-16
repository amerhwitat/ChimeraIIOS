from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_aurora_desktop_restores_saved_language_and_direction_before_shell_boot():
    html = (ROOT / "desktop/aurora-shell/index.html").read_text(encoding="utf-8")
    assert 'localStorage.getItem("aurora.language")' in html
    assert 'localStorage.getItem("aurora.direction")' in html
    assert html.index('document.documentElement.dir = language === "ar" ? "rtl" : "ltr"') < html.index("assets/shell.js")


def test_aurora_settings_and_taskbar_share_one_language_choice():
    js = (ROOT / "desktop/aurora-shell/assets/apps.js").read_text(encoding="utf-8")
    shell = (ROOT / "desktop/aurora-shell/assets/shell.js").read_text(encoding="utf-8")
    html = (ROOT / "desktop/aurora-shell/index.html").read_text(encoding="utf-8")

    assert '["ar", "العربية (RTL)"]' in js
    assert 'localStorage.getItem("aurora.language")' in js
    assert "A.applyLanguage(select.value)" in js

    assert "async function applyLanguage(language, persist)" in shell
    assert "function toggleLanguage()" in shell
    assert 'document.documentElement.dir = resolved === "ar" ? "rtl" : "ltr"' in shell
    assert 'localStorage.setItem("aurora.language", resolved)' in shell
    assert 'localStorage.setItem("aurora.direction", resolved === "ar" ? "rtl" : "ltr")' in shell
    assert 'id="tbLang"' in html
    assert '$("#tbLang")' in shell


def test_aurora_rtl_rules_cover_desktop_panels_and_terminal():
    css = (ROOT / "desktop/aurora-shell/assets/shell.css").read_text(encoding="utf-8")
    assert 'html[dir="rtl"]' in css
    assert "unicode-bidi: plaintext" in css
    assert "direction: ltr" in css
