from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_aurora_desktop_restores_saved_direction_before_shell_boot():
    html = (ROOT / "desktop/aurora-shell/index.html").read_text(encoding="utf-8")
    assert 'localStorage.getItem("aurora.direction")' in html
    assert html.index('document.documentElement.dir = direction') < html.index('assets/shell.js')

def test_aurora_settings_exposes_persistent_rtl_choice():
    js = (ROOT / "desktop/aurora-shell/assets/apps.js").read_text(encoding="utf-8")
    assert '"direction"' in js
    assert '"rtl", "Right to left (Arabic)"' in js
    assert 'localStorage.setItem("aurora.direction", select.value)' in js

def test_aurora_rtl_rules_cover_desktop_panels_and_terminal():
    css = (ROOT / "desktop/aurora-shell/assets/shell.css").read_text(encoding="utf-8")
    assert 'html[dir="rtl"]' in css
    assert 'unicode-bidi: plaintext' in css
    assert 'direction: ltr' in css
