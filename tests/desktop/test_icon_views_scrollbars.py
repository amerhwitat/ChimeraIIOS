from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHELL = ROOT / "desktop/aurora-shell/assets/shell.js"
STYLE = ROOT / "desktop/aurora-shell/assets/shell.css"


def test_icons_support_single_double_and_triple_click_actions():
    source = SHELL.read_text(encoding="utf-8")
    assert "CHIMERA_TRIPLE_CLICK" in source
    assert "clickCount += 1" in source
    assert "count === 1" in source
    assert "count === 2" in source
    assert "iconProperties(icon)" in source
    # The disambiguation window must be short enough to feel responsive.
    assert "}, 280);" in source


def test_icon_views_map_to_bounded_resolutions_and_persist():
    source = SHELL.read_text(encoding="utf-8")
    assert "function setIconView(mode)" in source
    assert "large: 96, medium: 56, small: 32" in source
    assert 'document.documentElement.dataset.iconView = mode' in source
    assert 'save("iconView", mode)' in source
    assert 'load("iconView", "medium")' in source
    # Existing clamp stays the single source of truth for icon resolution.
    assert "Math.max(24, Math.min(112" in source


def test_keyboard_shortcuts_select_large_medium_and_small_views():
    source = SHELL.read_text(encoding="utf-8")
    assert 'key === "1" ? "large"' in source
    assert 'key === "2" ? "medium"' in source
    assert 'setIconView("small")' in source
    assert "Ctrl+Shift+1" in source
    assert "Ctrl+Shift+3" in source


def test_overflowing_desktop_and_windows_have_both_scrollbars():
    css = STYLE.read_text(encoding="utf-8")
    assert "CHIMERA scrollbars (vertical + horizontal)" in css
    assert "#desktopIcons {" in css
    assert ".window .body," in css
    assert "#startMenu {" in css
    # Both axes must be sized, not just the vertical scrollbar.
    assert "width: 12px;" in css
    assert "height: 12px;" in css
    assert "scrollbar-width: thin" in css


def test_taskbar_supports_vertical_left_and_right_positions():
    css = STYLE.read_text(encoding="utf-8")
    source = SHELL.read_text(encoding="utf-8")
    assert 'html[data-taskbar="left"] #taskbar' in css
    assert 'html[data-taskbar="right"] #taskbar' in css
    assert "flex-direction:column" in css
    assert "#tbTasks" in css
    assert "toggleTaskbarPosition" in source
    assert 'load("taskbarPosition", "bottom")' in source
