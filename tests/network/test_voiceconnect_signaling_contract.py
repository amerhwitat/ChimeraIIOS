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
    assert "ws://127.0.0.1:8780" in source
    assert "'offer','answer','candidate'" in source


def test_voiceconnect_browser_client_supports_authenticated_signaling():
    source = (ROOT / "desktop/aurora-shell/assets/voiceconnect-p2p.js").read_text(encoding="utf-8")
    for token in ("new WebSocket", "WSS for remote signaling", 'type: "join"',
                  'type: "offer"', 'type: "answer"', "peerMap", "handleSignal"):
        assert token in source


def test_signaling_service_is_loopback_bound_and_privilege_restricted():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "multi-user.target.wants/chimera-signaling.service" in docker
    unit = (ROOT / "services/network/chimera-signaling.service").read_text(encoding="utf-8")
    assert "CHIMERA_SIGNAL_HOST=127.0.0.1" in unit
    assert "User=nobody" in unit
    assert "NoNewPrivileges=true" in unit
    assert "ProtectSystem=strict" in unit
    assert "Restart=on-failure" in unit


if __name__ == "__main__":
    test_signaling_relay_is_opt_in_and_authenticated_off_loopback()
    test_voiceconnect_browser_client_supports_authenticated_signaling()
    test_signaling_service_is_loopback_bound_and_privilege_restricted()
    print("PASS: authenticated VoiceConnect signaling contracts")
