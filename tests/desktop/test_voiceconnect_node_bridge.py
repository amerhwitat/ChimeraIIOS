from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_voiceconnect_opens_real_trusted_node_management_without_claiming_media_signalling():
    source = (ROOT / "desktop/aurora-shell/assets/apps-voiceconnect.js").read_text(encoding="utf-8")
    assert 'A.openApp("nodes", { title: "Trusted Node Fabric" })' in source
    assert "Voice media signalling is" in source
    assert "not configured" in source
