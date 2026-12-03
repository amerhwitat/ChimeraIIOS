from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_voiceconnect_exposes_real_webrtc_peer_negotiation_and_chat():
    candidates = [
        ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js",
        ROOT / "desktop/web-shell/voiceconnect-p2p.js",
    ]
    source_path = next((p for p in candidates if p.is_file()), None)
    assert source_path is not None, "VoiceConnect P2P module is missing"
    source = source_path.read_text(encoding="utf-8")
    for token in ("RTCPeerConnection", "createOffer", "createAnswer",
                  "setRemoteDescription", "setLocalDescription",
                  "createDataChannel", "getUserMedia", "iceGatheringState"):
        assert token in source
    assert "TURN relay is not bundled" in source
    assert "Peer" in source and "channel.send" in source

def test_voiceconnect_p2p_module_is_loaded_by_the_desktop():
    if (ROOT / "desktop/aurora-shell/index.html").is_file():
        html = (ROOT / "desktop/aurora-shell/index.html").read_text(encoding="utf-8")
        app = (ROOT / "desktop/aurora-shell/assets/apps-voiceconnect.js").read_text(encoding="utf-8")
        assert "assets/voiceconnect-p2p.js" in html
        assert '["calls", "messages", "diagnostics", "p2p"]' in app
        assert "VoiceConnectP2P.mount" in app
    else:
        html = (ROOT / "desktop/web-shell/index.html").read_text(encoding="utf-8")
        shell = (ROOT / "desktop/web-shell/shell.js").read_text(encoding="utf-8")
        assert "voiceconnect-p2p.js" in html
        assert "VoiceConnectP2P.mount" in shell
        assert "voiceconnect-p2p" in shell
