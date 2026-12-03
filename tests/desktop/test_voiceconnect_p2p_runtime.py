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
                  "createDataChannel", "getUserMedia", "iceGatheringState", "video: videoEnabled", "remoteVideo.srcObject", "retrying audio-only", "Apply STUN/TURN settings", "window.CHIMERA_VOICECONNECT_ICE_SERVERS = valid"):
        assert token in source
    assert "WebSocket" in source and "type: \"join\"" in source
    assert "type: \"offer\"" in source and "type: \"answer\"" in source
    assert "WSS for remote signaling" in source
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

def test_voiceconnect_answerer_does_not_create_a_second_data_channel():
    source = (ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js").read_text(encoding="utf-8")
    assert "const peer = await ensurePeer(false);" in source
    assert "pc.ondatachannel = event => attachChannel(event.channel);" in source
    assert "pc.createDataChannel(\"voiceconnect-chat\"" in source


def test_voiceconnect_accepts_explicit_stun_or_turn_configuration():
    source = (ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js").read_text(encoding="utf-8")
    assert "window.CHIMERA_VOICECONNECT_ICE_SERVERS" in source
    assert "configuredIceServers()" in source
    assert "turns?:" in source or "turn|turns" in source


def test_call_button_starts_real_p2p_flow_and_session_closes_on_exit():
    source = (ROOT / "desktop/aurora-shell/assets/apps-voiceconnect.js").read_text(encoding="utf-8")
    assert "Start peer-to-peer call" in source
    assert 'state.tab = "p2p"' in source
    assert "state.p2pController.close()" in source

def test_voiceconnect_uses_answerer_without_duplicate_data_channel():
    source = (ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js").read_text(encoding="utf-8")
    assert "const peer = await ensurePeer(false);" in source
    assert "pc.ondatachannel = event => attachChannel(event.channel);" in source
    assert "pc.createDataChannel(\"voiceconnect-chat\"" in source


def test_voiceconnect_signaling_server_requires_token_off_loopback():
    server = (ROOT / "tools/network/signaling-server.mjs").read_text(encoding="utf-8")
    assert "CHIMERA_SIGNAL_TOKEN" in server
    assert "timingSafeEqual" in server
    assert "TOKEN is required before starting the signaling relay" in server
    assert "tokenMatches(m.token)" in server
