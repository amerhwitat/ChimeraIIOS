from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHELL = ROOT / "desktop/aurora-shell/assets/shell.js"
STYLE = ROOT / "desktop/aurora-shell/assets/shell.css"


def test_shell_exposes_persisted_opacity_controls_for_windows_and_menus():
    source = SHELL.read_text(encoding="utf-8")
    css = STYLE.read_text(encoding="utf-8")
    assert 'save(key, bounded)' in source
    assert 'setVisualOpacity("window"' in source
    assert 'setVisualOpacity("menu"' in source
    assert '--window-opacity' in css
    assert '--menu-opacity' in css


def test_shell_visibility_controls_have_keyboard_recovery_shortcuts():
    source = SHELL.read_text(encoding="utf-8")
    css = STYLE.read_text(encoding="utf-8")
    assert 'Ctrl+Alt+M' in source
    assert 'Ctrl+Alt+W' in source
    assert 'data-menus-hidden="true"' in css
    assert 'data-windows-hidden="true"' in css
    assert 'toggleVisualVisibility("menu")' in source
    assert 'toggleVisualVisibility("window")' in source


def test_desktop_supports_icon_reordering_and_window_shortcut_drop():
    source = SHELL.read_text(encoding="utf-8")
    assert 'application/x-chimera-icon' in source
    assert 'application/x-chimera-shortcut' in source
    assert 'moveDesktopIcon(sourceId, icon.id)' in source
    assert 'addDesktopShortcut(appId' in source
    assert 'title.draggable = true' in source


def test_shared_desktop_controls_have_accessible_tactile_depth():
    css = STYLE.read_text(encoding="utf-8")
    assert "perspective(900px)" in css
    assert "translateZ(5px)" in css
    assert "button:focus-visible" in css
    assert "prefers-reduced-motion:reduce" in css
