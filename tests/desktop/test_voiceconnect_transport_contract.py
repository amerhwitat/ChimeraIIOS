import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESKTOP = ROOT / "desktop" / "aurora-shell"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_no_bundled_relay_and_no_auto_connect():
    config = json.loads(read(ROOT / "voice" / "voiceconnect.json"))
    signaling = config["signaling"]
    assert signaling["url"] == "", "no public relay may be bundled"
    assert signaling["auto_connect"] is False
    assert signaling["requires_explicit_connect"] is True
    assert config["ice"]["ice_servers"] == [], "operators must provision their own STUN/TURN"
    assert config["ice"]["turn_only_profile"]["ice_transport_policy"] == "relay"
    assert config["model_exchange"]["requires_consent"] is True
    assert config["model_exchange"]["default_consent"] is False


def test_transport_is_explicit_and_consent_gated():
    source = read(DESKTOP / "assets" / "voiceconnect-transport.js")
    required = [
        "new WebSocket",
        "new RTCPeerConnection",
        "iceTransportPolicy",
        "ice_transport_policy",
        "getUserMedia",
        "node-fabric",
        "smart-model-request",
        "setModelConsent",
        "exportJson",
        "importJson",
        "localStorage",
        "signaling_not_configured",
        "turn_not_configured",
        "requires_explicit_connect",
    ]
    for token in required:
        assert token in source, token
    # Connected is only reported from the peer connection state, never from a socket handshake.
    assert 'pc.connectionState === "connected"' in source
    assert 'this.state = "connected"' in source
    assert connect_has_guard(source)


def connect_has_guard(source: str) -> bool:
    start = source.index("async connect(")
    end = source.index("async _onSignal(")
    block = source[start:end]
    return "signaling_not_configured" in block and "_iceConfig(" in block and "getUserMedia" in block


def test_app_requires_confirmation_and_honest_failure():
    app = read(DESKTOP / "assets" / "apps-voiceconnect.js")
    assert "window.confirm" in app
    assert "Signalling is not configured" in app
    assert "No ICE servers are configured" in app
    assert "local demo transport" not in app
    assert "not a real" not in app.lower()
    assert "Node fabric" in app or "node fabric" in app
    assert "TURN-only" in app
    assert "Export JSON" in app and "Import JSON" in app


def test_offer_audio_and_early_ice_runtime_contract():
    source = read(DESKTOP / "assets" / "voiceconnect-transport.js")
    assert "await this._sendOffer(pc);" in source
    assert 'this.isOfferer = String(this.identity.node_id) < String(target)' in source
    assert 'if (this.isOfferer) await this._sendOffer(pc);' in source
    assert "pc.addEventListener(\"track\"" in source
    assert "this.remoteAudio.play()" in source
    assert "this._flushRemoteCandidates(pc)" in source
    assert "this.pendingCandidates.push(message.candidate)" in source
    assert "this.remoteAudio.srcObject = null" in source


def test_desktop_loads_transport_before_app():
    html = read(DESKTOP / "index.html")
    assert html.index("voiceconnect-transport.js") < html.index("apps-voiceconnect.js")
    assert 'id="tbLang"' in html


def test_rtl_and_language_switch_contract():
    shell = read(DESKTOP / "assets" / "shell.js")
    assert "function applyLanguage" in shell
    assert "function toggleLanguage" in shell
    assert 'document.documentElement.dir = resolved === "ar" ? "rtl" : "ltr"' in shell
    assert "aurora.language" in shell
    assert "aurora:language" in shell
    assert "applyLanguage: applyLanguage" in shell

    locale = json.loads(read(ROOT / "desktop" / "localization" / "ar-SA.json"))
    assert locale["direction"] == "rtl"
    assert locale["strings"]["settings"]
    assert locale["strings"]["language"]

    css = read(DESKTOP / "assets" / "shell.css")
    assert 'html[dir="rtl"] #taskbar' in css
    assert 'html[dir="rtl"] .term' in css

    apps = read(DESKTOP / "assets" / "apps.js")
    assert "A.applyLanguage" in apps


def test_authenticated_room_directory_is_opt_in_and_persisted():
    source = read(DESKTOP / "assets" / "voiceconnect-transport.js")
    for token in (
        "async discoverPeers(options)",
        "async publishPeer(options)",
        "async discoverRooms(options)",
        "async publishRoom(options)",
        "directory_publish_http",
        "async fetchTurnCredentials(options)",
        "async _fetchSignalingTicket()",
        "signaling_ticket_missing",
        "signaling_endpoint_mismatch",
        "vc-ticket.",
        "turnCredentials",
        "turn_credentials_invalid",
        "directory_https_required",
        "directory_token_invalid",
        'redirect: "error"',
        'cache: "no-store"',
        "VC-ROOM-CACHE-1",
        "aurora.voiceconnect.rooms.v1",
        'this.emit("rooms"',
    ):
        assert token in source, token
    # Credentials must be passed per request; they are not written to browser storage.
    app = read(DESKTOP / "assets" / "apps-voiceconnect.js")
    assert "Discoverable internet rooms" in app
    assert "T.discoverPeers" in app
    assert "T.publishPeer" in app
    assert "Discover internet peers" in app
    assert "Pending approval; identity not verified" in app
    assert "T.discoverRooms" in app
    assert "T.publishRoom" in app
    assert "Publish room" in app
    assert "Stop publishing" in app
    assert "T.fetchTurnCredentials" in app
    assert "Fetch TURN credentials" in app
    assert 'directoryToken.type = "password"' in app
    assert "directoryToken.value = \"\"" in app
    method = source[source.index("async discoverRooms(options)"):source.index("async connect(")]
    assert "bearerToken" in method
    assert "writeJson" in method
    assert "Authorization" in method
    cache_write = method[method.index("writeJson"):method.index('this.emit("rooms"')]
    assert "bearerToken" not in cache_write
    assert "Authorization" not in cache_write

