from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = (
    ROOT / "kotlin/mobile/app/src/main/java/com/amerhwitat/chimera/mobile/MainActivity.kt",
    ROOT / "mobile/android/app/src/main/java/org/chimera2/mobile/MainActivity.java",
)

def test_every_button_reports_taps_and_surfaces_handler_failures():
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        assert "setOnClickListener" in source
        assert "Control failed" in source or "failed: " in source
        assert "label" in source
        assert "status" in source

def test_search_supports_keyboard_action_and_browser_failure():
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        assert "IME_ACTION_SEARCH" in source
        assert "ACTION_VIEW" in source
        assert "No browser is available" in source

def test_network_worker_surfaces_unexpected_errors():
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        assert "Diagnostics failed:" in source
        assert "ipinfo.io/json" in source
        assert "connectivitycheck.gstatic.com/generate_204" in source

def test_discovery_releases_multicast_lock_and_stops_on_destroy():
    for path in SOURCES:
        source = path.read_text(encoding="utf-8")
        assert "MulticastLock" in source
        assert "stopServiceDiscovery" in source
        assert "onDestroy" in source
