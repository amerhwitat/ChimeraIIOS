"""Regression contracts for the Aurora shared desktop shell.

These checks validate source-level behavior; they do not substitute for
browser interaction, native desktop, or hardware acceptance testing.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "desktop/aurora-shell/assets/shell.js").read_text(encoding="utf-8")
CSS = (ROOT / "desktop/aurora-shell/assets/shell.css").read_text(encoding="utf-8")


def test_all_desktop_profiles_are_registered():
    for profile in (
        "jasper", "gates", "aurora", "marine", "win95", "win98",
        "win2000", "vista", "win7", "win8", "win10", "win11",
        "win12", "macos", "gnome", "kde", "xfce", "cinnamon",
        "mate", "lxqt",
    ):
        assert f"{profile}:" in JS


def test_desktop_and_window_content_have_two_axis_scrollbars():
    assert "#desktopIcons {" in CSS
    assert ".window .body {" in CSS
    assert "overflow: auto;" in CSS
    assert "#desktopIcons::-webkit-scrollbar," in CSS
    assert ".window .body::-webkit-scrollbar," in CSS
    assert "width: 12px;" in CSS
    assert "height: 12px;" in CSS


def test_icon_views_and_ctrl_wheel_share_a_bounded_size():
    assert "const sizes = { large: 96, medium: 56, small: 32 };" in JS
    assert "function applyIconSize(size, persist)" in JS
    assert "Math.max(24, Math.min(112" in JS
    assert 'event.ctrlKey' in JS
    assert 'closest("#desktop")' in JS


def test_single_double_and_triple_click_actions_are_distinct():
    assert "CHIMERA_TRIPLE_CLICK" in JS
    assert "if (count === 1)" in JS
    assert "else if (count === 2)" in JS
    assert "open Properties" in JS


def test_desktop_icons_and_window_titles_support_drag_and_drop():
    assert 'node.addEventListener("dragstart"' in JS
    assert 'node.addEventListener("dragend"' in JS
    assert "application/x-chimera-icon" in JS
    assert "application/x-chimera-shortcut" in JS
    assert "moveDesktopIcon" in JS


def test_arabic_locale_and_rtl_direction_are_present():
    assert 'ar: {' in JS
    assert 'document.documentElement.dir = resolved === "ar" ? "rtl" : "ltr";' in JS
    assert 'html[dir="rtl"]' in CSS
    assert "unicode-bidi: plaintext" in CSS
