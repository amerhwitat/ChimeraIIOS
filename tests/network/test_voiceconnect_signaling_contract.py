from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_signaling_relay_is_loopback_bound_and_authenticated_off_loopback():
    source = (ROOT / "tools/network/signaling-server.mjs").read_text(encoding="utf-8")
    assert "CHIMERA_SIGNAL_HOST" in source
    assert "CHIMERA_SIGNAL_TOKEN" in source
    assert "timingSafeEqual" in source
    assert "ws.readyState === WebSocket.OPEN" in source
    assert "TOKEN is required when binding beyond loopback" in source
    assert "tokenMatches(m.token)" in source
    # The server builds the URL from validated HOST and PORT defaults rather
    # than embedding one fixed URL literal.
    assert "process.env.CHIMERA_SIGNAL_HOST || '127.0.0.1'" in source
    assert "process.env.CHIMERA_SIGNAL_PORT || 8780" in source
    assert "ws://'+HOST+':'+PORT" in source
    assert "'offer','answer','candidate'" in source


def test_voiceconnect_browser_client_supports_authenticated_signaling():
    candidates = [
        ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js",
        ROOT / "desktop/web-shell/voiceconnect-p2p.js",
    ]
    source_path = next((path for path in candidates if path.is_file()), None)
    assert source_path is not None, "VoiceConnect P2P client is missing"
    source = source_path.read_text(encoding="utf-8")
    for token in ("new WebSocket", "WSS for remote signaling", 'type: "join"',
                  'type: "offer"', 'type: "answer"', "peerMap", "handleSignal"):
        assert token in source


def test_signaling_service_is_loopback_bound_and_privilege_restricted():
    unit = (ROOT / "services/network/chimera-signaling.service").read_text(encoding="utf-8")
    assert "CHIMERA_SIGNAL_HOST=127.0.0.1" in unit
    assert "User=nobody" in unit
    assert "NoNewPrivileges=true" in unit
    assert "ProtectSystem=strict" in unit
    assert "Restart=on-failure" in unit


if __name__ == "__main__":
    test_signaling_relay_is_loopback_bound_and_authenticated_off_loopback()
    test_voiceconnect_browser_client_supports_authenticated_signaling()
    test_signaling_service_is_loopback_bound_and_privilege_restricted()
    print("PASS: authenticated VoiceConnect signaling contracts")
