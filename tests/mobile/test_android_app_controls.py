from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KOTLIN = ROOT / "kotlin/mobile/app/src/main/java/com/amerhwitat/chimera/mobile/MainActivity.kt"
JAVA = ROOT / "mobile/android/app/src/main/java/org/chimera2/mobile/MainActivity.java"
KOTLIN_MANIFEST = ROOT / "kotlin/mobile/app/src/main/AndroidManifest.xml"
JAVA_MANIFEST = ROOT / "mobile/android/app/src/main/AndroidManifest.xml"


def test_both_android_entry_points_have_live_control_handlers():
    for path in (KOTLIN, JAVA):
        source = path.read_text(encoding="utf-8")
        for label in ("Check internet", "Search the web", "Open browser",
                      "Discover", "VPN settings", "proxy settings"):
            assert label.lower() in source.lower(), (path, label)
        assert "Search the internet" in source\n        assert "Enter a search phrase first" in source\n        assert "ipinfo.io/json" in source
        assert "connectivitycheck.gstatic.com/generate_204" in source
        assert "www.cloudflare.com" in source
        assert "getAllByName" in source
        assert "ACTION_VPN_SETTINGS" in source
        assert "ACTION_WIFI_SETTINGS" in source


def test_both_apks_declare_network_permissions():
    for path in (KOTLIN_MANIFEST, JAVA_MANIFEST):
        source = path.read_text(encoding="utf-8")
        assert "android.permission.INTERNET" in source
        assert "android.permission.ACCESS_NETWORK_STATE" in source\n        assert "android.permission.CHANGE_WIFI_MULTICAST_STATE" in source


def test_discovery_is_opt_in_lan_service_discovery_not_internet_scanning():
    for path in (KOTLIN, JAVA):
        source = path.read_text(encoding="utf-8")
        assert "_chimera-node._tcp." in source
        assert "discoverServices" in source\n        assert "MulticastLock" in source
        assert "stopServiceDiscovery" in source
